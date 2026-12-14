from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.billing.models import Payment
from apps.consultations.models import Consultation
from apps.patients.models import Patient

from .permissions import doctor_required


@login_required
def home(request):
    """Point d'entrée après connexion : le médecin arrive sur son tableau de bord,
    l'assistant(e) sur la liste des patients."""
    if request.user.is_doctor:
        return redirect("dashboard:index")
    return redirect("patients:list")


@doctor_required
def dashboard(request):
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())

    payments = Payment.objects.all()
    takings = payments.aggregate(
        today=Sum("amount", filter=Q(paid_on=today)),
        month=Sum("amount", filter=Q(paid_on__year=today.year, paid_on__month=today.month)),
        year=Sum("amount", filter=Q(paid_on__year=today.year)),
    )

    consultations = Consultation.objects.exclude(status=Consultation.Status.VOID)
    local_now = timezone.localtime()
    day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    consult_counts = consultations.aggregate(
        today=Count("pk", filter=Q(consulted_at__gte=day_start)),
        month=Count(
            "pk", filter=Q(consulted_at__gte=day_start.replace(day=1))
        ),
        year=Count(
            "pk", filter=Q(consulted_at__gte=day_start.replace(month=1, day=1))
        ),
    )

    patients = Patient.objects.filter(archived_at__isnull=True)
    context = {
        "today": today,
        "takings": {k: v or 0 for k, v in takings.items()},
        "patient_count": patients.count(),
        "patients_this_week": patients.filter(created_at__date__gte=week_start).count(),
        "consult_counts": consult_counts,
        "recent_consultations": consultations.select_related("patient")[:5],
        "recent_patients": Patient.objects.select_related("created_by").order_by(
            "-created_at"
        )[:5],
    }
    return render(request, "core/dashboard.html", context)


def permission_denied(request, exception=None):
    """Neutral French 403 page. Never pass the exception or patient data."""
    return render(request, "errors/403.html", status=403)
