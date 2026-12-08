import re
from decimal import Decimal

from django.db.models import CharField, F, Func, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from apps.billing.models import Payment
from apps.consultations.models import Consultation


def matching_patients(patients, query):
    matches = Q()
    for term in query.split():
        matches &= (
            Q(last_name__unaccent__icontains=term)
            | Q(first_name__unaccent__icontains=term)
            | Q(reference__unaccent__icontains=term)
        )

    # Match the same sequence of digits with or without phone separators.
    if re.fullmatch(r"[0-9\s()+.-]+", query) and (digits := re.sub(r"[^0-9]", "", query)):
        patients = patients.alias(
            phone_digits=Func(
                F("phone"),
                Value("[^0-9]"),
                Value(""),
                Value("g"),
                function="REGEXP_REPLACE",
                output_field=CharField(),
            )
        )
        matches |= Q(phone_digits__contains=digits)

    return patients.filter(matches)


def with_consultation_and_balance(patients):
    visits = Consultation.objects.filter(patient_id=OuterRef("pk"))
    last_visit = visits.exclude(status=Consultation.Status.VOID).order_by("-consulted_at")
    # Aggregate fees and payments separately so multiple payments don't duplicate a fee.
    fees = (
        visits.filter(status=Consultation.Status.FINAL)
        .order_by()
        .values("patient_id")
        .annotate(total=Sum("fee_amount"))
        .values("total")
    )
    payments = (
        Payment.objects.filter(
            consultation__patient_id=OuterRef("pk"),
            consultation__status=Consultation.Status.FINAL,
        )
        .order_by()
        .values("consultation__patient_id")
        .annotate(total=Sum("amount"))
        .values("total")
    )
    zero = Decimal("0.00")
    return patients.annotate(
        last_consultation=Subquery(last_visit.values("consulted_at")[:1]),
        balance=Coalesce(Subquery(fees), zero) - Coalesce(Subquery(payments), zero),
    )
