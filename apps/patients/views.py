from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Subquery
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.accounts.models import User

from .forms import PatientForm
from .models import Patient
from .search import matching_patients, with_consultation_and_balance

PAGE_SIZE = 20


def patient_access_required(view):
    @never_cache
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        user = request.user
        if user.role not in User.Role.values or user.deactivated_at is not None:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapped


@patient_access_required
@require_safe
def patient_list(request):
    query = " ".join(request.GET.get("q", "").split())
    patients = Patient.objects.filter(archived_at__isnull=True).only(
        "id", "last_name", "first_name", "date_of_birth", "phone", "reference"
    )
    ordering = ("last_name", "first_name", "pk") if query else ("-updated_at", "-pk")
    matches = matching_patients(patients, query) if query else patients
    page = Paginator(matches.order_by(*ordering), PAGE_SIZE).get_page(request.GET.get("page"))

    show_doctor_columns = request.user.role == User.Role.DOCTOR
    if show_doctor_columns:
        # Select the visible IDs before computing the doctor-only columns.
        page_ids = Subquery(page.object_list.values("pk"))
        visible_patients = patients.filter(pk__in=page_ids).order_by(*ordering)
        page.object_list = with_consultation_and_balance(visible_patients)

    return render(
        request,
        "patients/patient_list.html",
        {"query": query, "page": page, "show_doctor_columns": show_doctor_columns},
    )


@patient_access_required
@require_safe
def patient_detail(request, pk):
    patient = get_object_or_404(Patient, pk=pk, archived_at__isnull=True)
    return render(request, "patients/patient_detail.html", {"patient": patient})


@patient_access_required
@require_http_methods(["GET", "HEAD", "POST"])
def patient_create(request):
    form = PatientForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        patient = form.save(commit=False)
        patient.created_by = request.user
        patient.save()
        return redirect("patients:patient_detail", pk=patient.pk)
    return render(request, "patients/patient_form.html", {"form": form})
