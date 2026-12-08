from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Subquery
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.accounts.models import User

from .models import Patient
from .search import matching_patients, with_consultation_and_balance

PAGE_SIZE = 20


@never_cache
@login_required
@require_safe
def patient_search(request):
    user = request.user
    if user.role not in User.Role.values or user.deactivated_at is not None:
        raise PermissionDenied

    query = " ".join(request.GET.get("q", "").split())
    patients = Patient.objects.filter(archived_at__isnull=True).only(
        "id", "last_name", "first_name", "date_of_birth", "phone", "reference"
    )
    ordering = ("last_name", "first_name", "pk") if query else ("-updated_at", "-pk")
    matches = matching_patients(patients, query) if query else patients
    page = Paginator(matches.order_by(*ordering), PAGE_SIZE).get_page(request.GET.get("page"))

    show_doctor_columns = user.role == User.Role.DOCTOR
    if show_doctor_columns:
        # Select the visible IDs before computing the doctor-only columns.
        page_ids = Subquery(page.object_list.values("pk"))
        visible_patients = patients.filter(pk__in=page_ids).order_by(*ordering)
        page.object_list = with_consultation_and_balance(visible_patients)

    return render(
        request,
        "patients/patient_search.html",
        {"query": query, "page": page, "show_doctor_columns": show_doctor_columns},
    )
