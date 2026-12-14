import copy
import logging
import re
import unicodedata
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import DatabaseError, transaction
from django.db.models import DecimalField, F, Max, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce, Replace
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.audit.log import record
from apps.audit.models import AuditLog
from apps.billing.models import Payment
from apps.consultations.models import Consultation
from apps.medical.views import view_record

from .forms import PatientForm, find_phone_duplicate
from .models import Patient

logger = logging.getLogger(__name__)

PAGE_SIZE = 20


def _strip_accents(text):
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    )


STATUS_FILTERS = {"actifs": "Actifs", "archives": "Archivés", "tous": "Tous"}


def search_patients(query, status="actifs"):
    """Patients actifs filtrés par nom, prénom, référence ou téléphone.

    Chaque mot de la recherche doit correspondre à au moins un champ, ce qui
    permet de taper « amine bensalem » comme « bensalem amine ». Les accents et
    la casse sont ignorés des deux côtés.
    """
    qs = Patient.objects.annotate(phone_digits=Replace(F("phone"), Value(" "), Value("")))
    if status == "actifs":
        qs = qs.filter(archived_at__isnull=True)
    elif status == "archives":
        qs = qs.filter(archived_at__isnull=False)
    for term in _strip_accents(query).split():
        condition = (
            Q(last_name__unaccent__icontains=term)
            | Q(first_name__unaccent__icontains=term)
            | Q(reference__icontains=term)
        )
        digits = re.sub(r"\D", "", term)
        if len(digits) >= 2:
            condition |= Q(phone_digits__contains=digits)
        qs = qs.filter(condition)
    return qs


def with_clinical_columns(qs):
    """Colonnes de la vue médecin : dernière consultation et solde restant dû.

    Le solde porte sur les consultations finalisées : honoraires moins
    paiements. Sans consultation finalisée, il reste vide (affiché « — »).
    """
    fees = (
        Consultation.objects.filter(patient=OuterRef("pk"), status=Consultation.Status.FINAL)
        .values("patient")
        .annotate(total=Sum("fee_amount"))
        .values("total")
    )
    paid = (
        Payment.objects.filter(
            consultation__patient=OuterRef("pk"),
            consultation__status=Consultation.Status.FINAL,
        )
        .values("consultation__patient")
        .annotate(total=Sum("amount"))
        .values("total")
    )
    zero = Value(Decimal("0"), output_field=DecimalField(max_digits=12, decimal_places=2))
    return qs.annotate(
        last_consultation=Max(
            "consultations__consulted_at",
            filter=~Q(consultations__status=Consultation.Status.VOID),
        ),
        fees_total=Subquery(fees, output_field=DecimalField(max_digits=12, decimal_places=2)),
        balance=Coalesce(Subquery(fees), zero) - Coalesce(Subquery(paid), zero),
    )


@login_required
def patient_list(request):
    query = " ".join(request.GET.get("q", "").split())
    is_doctor = request.user.is_doctor
    # L'assistant(e) ne voit que les dossiers actifs ; le filtre est réservé au médecin.
    status = request.GET.get("statut", "actifs") if is_doctor else "actifs"
    if status not in STATUS_FILTERS:
        status = "actifs"

    patients = search_patients(query, status).select_related("updated_by")
    if is_doctor:
        patients = with_clinical_columns(patients)
        # Les agrégats font tomber l'ordre par défaut du modèle : on le redonne.
        patients = patients.order_by(
            *(["last_name", "first_name", "pk"] if query else ["-updated_at", "pk"])
        )
    page = Paginator(patients, PAGE_SIZE).get_page(request.GET.get("page"))

    archived_matches = 0
    if is_doctor and query and status == "actifs" and page.paginator.count == 0:
        archived_matches = search_patients(query, "archives").count()

    context = {
        "query": query,
        "page": page,
        "total": page.paginator.count,
        "status": status,
        "status_label": STATUS_FILTERS[status],
        "status_filters": STATUS_FILTERS,
        "archived_matches": archived_matches,
    }
    template = "patients/patient_list_doctor.html" if is_doctor else "patients/patient_list.html"
    return render(request, template, context)


def _save_form(request, form, template, context, *, created):
    """Enregistre le formulaire ; en cas d'erreur base de données, on réaffiche
    le formulaire avec les saisies au lieu d'une page 500."""
    patient = form.save(commit=False)
    if created:
        patient.created_by = request.user
    patient.updated_by = request.user

    changes = {}
    if not created:
        original = Patient.objects.filter(pk=patient.pk).first()
        if original is not None:
            for name in form.changed_data:
                field = form.fields.get(name)
                label = field.label if field is not None else name
                old = getattr(original, name, None)
                new = getattr(patient, name, None)
                changes[label] = {
                    "avant": "" if old is None else str(old),
                    "après": "" if new is None else str(new),
                }

    try:
        # Point de sauvegarde : ATOMIC_REQUESTS est actif, il faut pouvoir
        # annuler l'écriture sans casser la transaction de la requête.
        # L'audit est écrit dans la même transaction : s'il échoue, le patient
        # n'est pas enregistré.
        with transaction.atomic():
            patient.save()
            record(
                request,
                AuditLog.Action.CREATE if created else AuditLog.Action.UPDATE,
                (
                    f"Patient créé : {patient.reference}"
                    if created
                    else f"Patient modifié : {patient.reference}"
                ),
                patient=patient,
                entity=patient,
                changes=changes or None,
            )
    except DatabaseError:
        logger.exception("Échec de l'enregistrement du patient")
        if created:
            # save() a pu attribuer une clé avant l'échec.
            form.instance.pk = None
            form.instance.reference = None
        context.update(form=form, server_error=True)
        return render(request, template, context, status=503)

    if created:
        messages.success(request, "Patient enregistré.", extra_tags="created")
    else:
        messages.success(request, "Modifications enregistrées.", extra_tags="updated")
    return redirect(patient)


@login_required
def patient_create(request):
    template = "patients/patient_form.html"
    form = PatientForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        return _save_form(request, form, template, {}, created=True)
    return render(request, template, {"form": form})


@login_required
def patient_detail(request, pk):
    patient = get_object_or_404(
        Patient.objects.select_related("created_by", "updated_by"), pk=pk
    )
    if request.user.is_doctor:
        return view_record(request, patient)
    return render(request, "patients/patient_detail.html", {"patient": patient})


@login_required
def patient_update(request, pk):
    patient = get_object_or_404(Patient.objects.select_related("updated_by"), pk=pk)
    if patient.is_archived:
        messages.error(request, "Ce dossier est archivé et ne peut plus être modifié.")
        return redirect(patient)

    template = "patients/patient_form.html"
    context = {"patient": patient}
    # Copie : la validation modifie l'instance du formulaire, alors que l'en-tête
    # de la page doit continuer d'afficher les valeurs enregistrées.
    form = PatientForm(request.POST or None, instance=copy.copy(patient))
    if request.method == "POST" and form.is_valid():
        return _save_form(request, form, template, context, created=False)
    context["form"] = form
    return render(request, template, context)


@login_required
@require_GET
def phone_check(request):
    """Utilisé par le formulaire pour avertir d'un doublon pendant la saisie."""
    exclude = request.GET.get("exclude")
    duplicate = find_phone_duplicate(
        request.GET.get("phone", ""),
        exclude_pk=int(exclude) if exclude and exclude.isdigit() else None,
    )
    if duplicate is None:
        return JsonResponse({"duplicate": None})
    return JsonResponse(
        {
            "duplicate": {
                "name": f"{duplicate.first_name} {duplicate.last_name}",
                "reference": duplicate.reference,
                "url": reverse("patients:detail", args=[duplicate.pk]),
            }
        }
    )
