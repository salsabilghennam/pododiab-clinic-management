from datetime import date, datetime, timedelta
from decimal import Decimal
from time import perf_counter

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from pytest_django.asserts import assertContains, assertNotContains, assertRedirects

from apps.accounts.models import User
from apps.billing.models import Payment
from apps.consultations.models import Consultation
from apps.patients.models import Patient


@pytest.fixture
def doctor(db):
    return User.objects.create_user(username="doctor-search", role=User.Role.DOCTOR)


@pytest.fixture
def assistant(db):
    return User.objects.create_user(username="assistant-search", role=User.Role.ASSISTANT)


@pytest.fixture
def patient(doctor):
    return Patient.objects.create(
        last_name="Chérif",
        first_name="Éloïse",
        phone="05 55 44-33 22",
        reference="PAT-020015",
        date_of_birth=date(1992, 3, 14),
        created_by=doctor,
    )


@pytest.mark.parametrize(
    "query",
    ["cHER", "CHÉR", "Che\u0301r", "LOIS", "loise CHER", "5443", "05 55 44 33 22", "áT-0200"],
)
def test_search_matches_partial_name_phone_and_reference(client, assistant, patient, query):
    client.force_login(assistant)
    response = client.get(reverse("patients:patient_list"), {"q": query})

    assert list(response.context["page"]) == [patient]
    assertContains(response, patient.full_name)
    assertContains(response, patient.phone)
    assertContains(response, patient.reference)
    assertContains(response, f"{patient.age} ans")


def test_search_paginates_20_with_a_stable_order(client, assistant):
    patients = Patient.objects.bulk_create(
        [
            Patient(
                last_name="Exemple", first_name="Éloïse", phone="0555000000", created_by=assistant
            )
            for _ in range(25)
        ]
    )
    client.force_login(assistant)
    url = reverse("patients:patient_list")

    first = client.get(url, {"q": "eloise"})
    second = client.get(url, {"q": "eloise", "page": 2})

    assert list(first.context["page"]) == patients[:20]
    assert list(second.context["page"]) == patients[20:]
    assertContains(first, 'href="?q=eloise&amp;page=2"')


def test_empty_search_lists_active_patients_by_most_recent_update(client, assistant, patient):
    other = Patient.objects.create(
        last_name="Un", first_name="Exemple", phone="0555000001", created_by=assistant
    )
    archived = Patient.objects.create(
        last_name="Archive",
        first_name="Exemple",
        phone="0555000002",
        created_by=assistant,
        archived_at=timezone.now(),
    )
    Patient.objects.filter(pk=patient.pk).update(updated_at=timezone.now() + timedelta(seconds=1))
    client.force_login(assistant)
    url = reverse("patients:patient_list")

    response = client.get(url, {"q": "   "})
    assert list(response.context["page"]) == [patient, other]
    assertContains(response, "Patients récents")
    assertNotContains(response, archived.full_name)

    search = client.get(url, {"q": archived.reference})
    assert not search.context["page"]
    assert client.get(reverse("patients:patient_detail", args=[archived.pk])).status_code == 404


def test_no_matches_offers_a_working_creation_action_for_a_regular_assistant(client, assistant):
    password = "Fictional-search-password-2026"
    assistant.set_password(password)
    assistant.save(update_fields=["password"])
    url = reverse("patients:patient_list")
    login = client.post(
        reverse("accounts:login"), {"username": assistant.username, "password": password}
    )
    assertRedirects(login, url)

    creation_url = reverse("patients:patient_create")
    response = client.get(url, {"q": "Introuvable"})
    assertContains(response, "Aucun patient ne correspond à « Introuvable ».")
    assertContains(response, f'href="{creation_url}">Créer un patient</a>')
    assert client.get(creation_url).status_code == 200

    response = client.post(
        creation_url,
        {
            "last_name": "Fictif",
            "first_name": "Camille",
            "phone": "0555 001 002",
            "date_of_birth": "1991-02-03",
        },
    )
    created = Patient.objects.get()
    assert created.created_by == assistant
    assert created.reference.startswith("PAT-")
    detail_url = reverse("patients:patient_detail", args=[created.pk])
    assertRedirects(response, detail_url)
    assertContains(client.get(detail_url), created.full_name)
    assert list(client.get(url, {"q": "camille"}).context["page"]) == [created]


def test_doctor_gets_last_consultation_and_the_total_balance(client, doctor, patient):
    start = timezone.make_aware(datetime(2026, 4, 12, 10))
    visits = Consultation.objects.bulk_create(
        [
            Consultation(
                patient=patient,
                doctor=doctor,
                consulted_at=start + timedelta(days=days),
                status=status,
                fee_amount=fee,
            )
            for days, status, fee in (
                (0, Consultation.Status.FINAL, 120),
                (1, Consultation.Status.FINAL, 80),
                (2, Consultation.Status.DRAFT, 300),
                (3, Consultation.Status.VOID, 400),
            )
        ]
    )
    Payment.objects.bulk_create(
        [
            Payment(consultation=visits[index], amount=amount, method="cash", recorded_by=doctor)
            for index, amount in ((0, 40), (0, 25), (1, 20), (2, 10), (3, 15))
        ]
    )
    client.force_login(doctor)

    response = client.get(reverse("patients:patient_list"), {"q": "cherif"})

    row = response.context["page"][0]
    assert row.last_consultation == start + timedelta(days=2)
    assert row.balance == Decimal("115.00")
    assertContains(response, "Dernière consultation")
    assertContains(response, "Solde")
    assertContains(response, "14/04/2026")
    assertContains(response, "115,00 DZD")


def test_assistant_receives_no_consultation_or_billing_data(client, assistant, patient, doctor):
    Consultation.objects.create(patient=patient, doctor=doctor, status="final", fee_amount=1234)
    client.force_login(assistant)

    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("patients:patient_list"), {"q": "cherif", "role": "doctor"})

    assert list(response.context["page"]) == [patient]
    assertNotContains(response, "Dernière consultation")
    assertNotContains(response, "Solde")
    assertNotContains(response, "DZD")
    assert not any(
        "consultations_consultation" in query["sql"] or "billing_payment" in query["sql"]
        for query in queries
    )


def test_search_creation_and_details_require_an_authorized_role(client, patient):
    urls = (
        reverse("patients:patient_list"),
        reverse("patients:patient_create"),
        reverse("patients:patient_detail", args=[patient.pk]),
    )
    for url in urls:
        assertRedirects(client.get(url), f"{reverse('accounts:login')}?next={url}")

    outsider = User.objects.create_user(username="other-role", role="other", is_staff=True)
    client.force_login(outsider)
    for url in urls:
        assert client.get(url).status_code == 403

    patient.created_by.deactivated_at = timezone.now()
    patient.created_by.save(update_fields=["deactivated_at"])
    client.force_login(patient.created_by)
    assert client.get(urls[0]).status_code == 403


def test_patient_search_performance_at_10000_patients(client, doctor, assistant):
    patients = Patient.objects.bulk_create(
        [
            Patient(
                last_name=f"Démonstration {index:05d}",
                first_name="Éloïse",
                phone=f"055{index:07d}",
                reference=f"PAT-{index:06d}",
                created_by=assistant,
            )
            for index in range(1, 10_001)
        ],
        batch_size=1000,
    )
    visits = Consultation.objects.bulk_create(
        [
            Consultation(patient=patient, doctor=doctor, status="final", fee_amount=500)
            for patient in patients
        ],
        batch_size=1000,
    )
    Payment.objects.bulk_create(
        [
            Payment(consultation=visit, amount=250, method="cash", recorded_by=doctor)
            for visit in visits
        ],
        batch_size=1000,
    )
    url = reverse("patients:patient_list")

    cases = (
        ("recent", {"q": ""}, 20),
        ("common name, last page", {"q": "DEMON", "page": 500}, 20),
        ("partial phone", {"q": "55 00 10 000"}, 1),
        ("partial reference", {"q": "at-010000"}, 1),
        ("no result", {"q": "introuvable"}, 0),
    )
    for user in (doctor, assistant):
        client.force_login(user)
        for case, parameters, rows in cases:
            start = perf_counter()
            response = client.get(url, parameters)
            duration = perf_counter() - start

            assert response.status_code == 200
            assert len(response.context["page"]) == rows
            print(f"{user.role} / {case}: {duration * 1000:.0f} ms")
            assert duration < 1, f"{user.role} / {case} took {duration:.3f} s"
