import copy
import logging
import re
import unicodedata

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import DatabaseError, transaction
from django.db.models import F, Q, Value
from django.db.models.functions import Replace
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET

from .forms import PatientForm, find_phone_duplicate
from .models import Patient

logger = logging.getLogger(__name__)

PAGE_SIZE = 25


def _strip_accents(text):
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    )


def search_patients(query):
    """Patients actifs filtrés par nom, prénom, référence ou téléphone.

    Chaque mot de la recherche doit correspondre à au moins un champ, ce qui
    permet de taper « amine bensalem » comme « bensalem amine ». Les accents et
    la casse sont ignorés des deux côtés.
    """
    qs = Patient.objects.filter(archived_at__isnull=True).annotate(
        phone_digits=Replace(F("phone"), Value(" "), Value(""))
    )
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


@login_required
def patient_list(request):
    query = " ".join(request.GET.get("q", "").split())
    patients = search_patients(query).select_related("updated_by")
    page = Paginator(patients, PAGE_SIZE).get_page(request.GET.get("page"))
    context = {
        "query": query,
        "page": page,
        "total": page.paginator.count,
    }
    return render(request, "patients/patient_list.html", context)


def _save_form(request, form, template, context, *, created):
    """Enregistre le formulaire ; en cas d'erreur base de données, on réaffiche
    le formulaire avec les saisies au lieu d'une page 500."""
    patient = form.save(commit=False)
    if created:
        patient.created_by = request.user
    patient.updated_by = request.user
    try:
        # Point de sauvegarde : ATOMIC_REQUESTS est actif, il faut pouvoir
        # annuler l'écriture sans casser la transaction de la requête.
        with transaction.atomic():
            patient.save()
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
