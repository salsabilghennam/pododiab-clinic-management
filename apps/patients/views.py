
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.consultations.models import Consultation
from apps.core.permissions import doctor_required
from apps.documents.models import Attachment
from apps.medical.models import MedicalEntry

from .models import Patient

Category = MedicalEntry.Category


def hub_context(patient, active_tab):
    """What the hub header needs on EVERY tab: counters + allergy alert."""
    active_entries = patient.medical_entries.filter(is_active=True)
    return {
        "patient": patient,
        "active_tab": active_tab,
        "allergies": active_entries.filter(category=Category.ALLERGY),
        "consultations_count": patient.consultations.exclude(
            status=Consultation.Status.VOID
        ).count(),
        "documents_count": Attachment.objects.filter(
            consultation__patient=patient, removed_at__isnull=True
        ).count(),
    }


# --------------------------------------------------------------------------- #
# S2-09a - Record view (one URL, two pages)
# --------------------------------------------------------------------------- #
@require_GET
@login_required
def patient_detail(request, pk):
    # 1. Load the patient row ONLY (identity + contact). No clinical query yet.
    patient = get_object_or_404(Patient, pk=pk)

    # 2. Branch BEFORE any clinical queryset.
    #    The assistant gets the minimal page and we stop here.
    if not request.user.is_doctor:
        return render(request, "patients/detail.html", {"patient": patient})

    # 3. Doctor: the full hub, "Overview" tab.
    context = hub_context(patient, "overview")
    active_entries = patient.medical_entries.filter(is_active=True)
    context["history"] = active_entries.exclude(category__in=[Category.ALLERGY, Category.TREATMENT])
    context["medications"] = active_entries.filter(category=Category.TREATMENT)
    return render(request, "patients/hub_overview.html", context)


# --------------------------------------------------------------------------- #
# V1-10 - Hub tabs and archive (doctor only)
# --------------------------------------------------------------------------- #
@require_GET
@doctor_required
def patient_consultations(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    context = hub_context(patient, "consultations")
    context["consultations"] = patient.consultations.exclude(status=Consultation.Status.VOID)
    return render(request, "patients/hub_consultations.html", context)


@require_GET
@doctor_required
def patient_documents(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    context = hub_context(patient, "documents")
    context["attachments"] = Attachment.objects.filter(
        consultation__patient=patient, removed_at__isnull=True
    ).select_related("consultation")
    return render(request, "patients/hub_documents.html", context)


@require_POST
@doctor_required
def patient_archive(request, pk):
    """Archive or restore. Nothing is ever deleted."""
    patient = get_object_or_404(Patient, pk=pk)
    if request.POST.get("action") == "restore":
        patient.archived_at = None
        patient.archived_by = None
        messages.success(request, "Dossier restauré.")
    else:
        patient.archived_at = timezone.now()
        patient.archived_by = request.user
        messages.success(request, "Dossier archivé.")
    patient.save()
    return redirect("patients:detail", pk=patient.pk)


# --------------------------------------------------------------------------- #
# PLACEHOLDERS (owned by other stories)
# --------------------------------------------------------------------------- #
@require_GET
@login_required
def patient_list(request):
    """PLACEHOLDER for PB-08 (search + list). Plain list of every patient."""
    return render(request, "patients/list.html", {"patients": Patient.objects.all()})


@login_required
def patient_edit(request, pk):
    """PLACEHOLDER for the edit-identity story."""
    patient = get_object_or_404(Patient, pk=pk)
    return render(
        request,
        "patients/placeholder.html",
        {"patient": patient, "title": "Modifier l'identité", "message": "Écran à venir."},
    )
