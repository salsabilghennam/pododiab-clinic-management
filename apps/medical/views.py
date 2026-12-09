"""Dossier patient côté médecin : résumé médical, traitements, onglets."""

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.audit.log import record
from apps.audit.models import AuditLog
from apps.core.permissions import doctor_required
from apps.documents.models import Attachment
from apps.patients.models import Patient

from .forms import MedicalSummaryForm, MedicationForm
from .models import MedicalEntry, MedicalSummary, Medication

TABS = ("apercu", "consultations", "documents")


def render_record(request, patient, *, med_form=None, editing_id=None, status=200):
    """Construit la page « dossier complet » vue par le médecin."""
    tab = request.GET.get("onglet", "apercu")
    if tab not in TABS:
        tab = "apercu"

    consultations = patient.consultations.exclude(status="void")
    documents = Attachment.objects.filter(
        consultation__patient=patient, removed_at__isnull=True
    ).select_related("consultation")
    medications = patient.medications.filter(removed_at__isnull=True)
    summary = MedicalSummary.objects.filter(patient=patient).select_related("updated_by").first()

    if med_form is None and not patient.is_archived:
        if request.GET.get("ajouter") == "medicament":
            med_form = MedicationForm()
        elif request.GET.get("modifier", "").isdigit():
            med = medications.filter(pk=request.GET["modifier"]).first()
            if med:
                med_form = MedicationForm(instance=med)
                editing_id = med.pk

    context = {
        "patient": patient,
        "tab": tab,
        "allergies": patient.medical_entries.filter(
            category=MedicalEntry.Category.ALLERGY, is_active=True
        ),
        "summary": summary,
        "summary_form": MedicalSummaryForm(initial={"text": summary.text if summary else ""}),
        "medications": medications,
        "med_form": med_form,
        "editing_id": editing_id,
        "counts": {
            "consultations": consultations.count(),
            "documents": documents.count(),
        },
    }
    if tab == "consultations":
        context["consultations"] = consultations.select_related("doctor").annotate(
            documents=Count("attachments", filter=Q(attachments__removed_at__isnull=True))
        )
    elif tab == "documents":
        context["documents"] = documents
    return render(request, "patients/patient_record.html", context, status=status)


def view_record(request, patient):
    """Appelée par la fiche patient quand l'utilisateur est médecin."""
    record(
        request,
        AuditLog.Action.RECORD_VIEW,
        f"Consultation du dossier {patient.reference}",
        patient=patient,
    )
    return render_record(request, patient)


def _active_patient(pk):
    return get_object_or_404(Patient, pk=pk, archived_at__isnull=True)


@doctor_required
@require_POST
def summary_update(request, pk):
    patient = _active_patient(pk)
    form = MedicalSummaryForm(request.POST)
    form.is_valid()  # champ facultatif, toujours valide
    summary, _ = MedicalSummary.objects.get_or_create(
        patient=patient, defaults={"updated_by": request.user}
    )
    summary.text = form.cleaned_data.get("text", "")
    summary.updated_by = request.user
    summary.save()
    record(request, AuditLog.Action.UPDATE, "Résumé médical modifié", patient=patient,
           entity=summary)
    local = timezone.localtime(summary.updated_at)
    messages.success(
        request,
        f"Résumé médical enregistré.|Modifié par {request.user.full_name} à {local:%H:%M}.",
    )
    return redirect(patient)


@doctor_required
@require_POST
def medication_create(request, pk):
    patient = _active_patient(pk)
    form = MedicationForm(request.POST)
    if not form.is_valid():
        return render_record(request, patient, med_form=form, status=400)
    med = form.save(commit=False)
    med.patient = patient
    med.recorded_by = request.user
    med.started_on = timezone.localdate()
    med.save()
    record(request, AuditLog.Action.CREATE, f"Médicament ajouté : {med.name}", patient=patient,
           entity=med)
    messages.success(request, f"{med.name} ajouté aux traitements.")
    return redirect(patient)


@doctor_required
@require_POST
def medication_update(request, pk, med_pk):
    patient = _active_patient(pk)
    med = get_object_or_404(Medication, pk=med_pk, patient=patient, removed_at__isnull=True)
    form = MedicationForm(request.POST, instance=med)
    if not form.is_valid():
        return render_record(request, patient, med_form=form, editing_id=med.pk, status=400)
    form.save()
    record(request, AuditLog.Action.UPDATE, f"Médicament modifié : {med.name}", patient=patient,
           entity=med)
    messages.success(request, "Traitement modifié.")
    return redirect(patient)


@doctor_required
@require_POST
def medication_remove(request, pk, med_pk):
    patient = _active_patient(pk)
    med = get_object_or_404(Medication, pk=med_pk, patient=patient, removed_at__isnull=True)
    med.removed_at = timezone.now()
    med.removed_by = request.user
    med.save(update_fields=["removed_at", "removed_by", "updated_at"])
    record(request, AuditLog.Action.UPDATE, f"Médicament retiré : {med.name}", patient=patient,
           entity=med)
    messages.success(request, f"{med.name} retiré des traitements.")
    return redirect(reverse("patients:detail", args=[patient.pk]))
