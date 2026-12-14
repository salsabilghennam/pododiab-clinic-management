import datetime
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.billing.models import Payment
from apps.consultations.models import Consultation
from apps.core.templatetags.ui import dzd, thousands
from apps.patients.models import Patient

pytestmark = pytest.mark.django_db
User = get_user_model()


@pytest.fixture
def doctor():
    return User.objects.create_user(
        username="mechri", password="x", first_name="Samir", last_name="Mechri", role="doctor"
    )


@pytest.fixture
def assistant():
    return User.objects.create_user(
        username="lynda", password="x", first_name="Lynda", last_name="Hamdi", role="assistant"
    )


def test_money_formatting():
    assert dzd(Decimal("2145000")) == "2 145 000,00"
    assert dzd(0) == "0,00"
    assert thousands(1284) == "1 284"


def test_home_sends_each_role_to_its_page(client, doctor, assistant):
    client.force_login(doctor)
    assert client.get("/").url == reverse("dashboard:index")
    client.force_login(assistant)
    assert client.get("/").url == reverse("patients:list")


def test_dashboard_is_doctor_only(client, assistant):
    assert client.get(reverse("dashboard:index")).status_code == 302  # connexion
    client.force_login(assistant)
    assert client.get(reverse("dashboard:index")).status_code == 403


def test_dashboard_empty_state(client, doctor):
    client.force_login(doctor)
    content = client.get(reverse("dashboard:index")).content.decode()
    assert "Bonjour, Dr. Mechri" in content
    assert "Aucune consultation enregistrée." in content
    assert "Aucun patient pour le moment." in content


def test_dashboard_figures(client, doctor, assistant):
    patient = Patient.objects.create(
        last_name="Bensalem", first_name="Amine", phone="0550 12 34 56", created_by=assistant
    )
    consult = Consultation.objects.create(
        patient=patient, doctor=doctor, chief_complaint="Douleur au talon droit",
        status="final", fee_amount=Decimal("3000"),
    )
    Consultation.objects.create(patient=patient, doctor=doctor, status="void")
    Payment.objects.create(consultation=consult, amount=Decimal("9500"), method="cash",
                           recorded_by=doctor)
    Payment.objects.create(
        consultation=consult, amount=Decimal("1000"), method="cash", recorded_by=doctor,
        paid_on=timezone.localdate() - datetime.timedelta(days=400),
    )

    client.force_login(doctor)
    response = client.get(reverse("dashboard:index"))
    ctx = response.context
    assert ctx["takings"]["today"] == Decimal("9500")
    assert ctx["takings"]["year"] == Decimal("9500")
    assert ctx["consult_counts"]["today"] == 1  # l'annulée ne compte pas
    assert ctx["patient_count"] == 1
    content = response.content.decode()
    assert "Douleur au talon droit" in content
    assert "Lynda Hamdi" in content  # patient ajouté par l'assistante
