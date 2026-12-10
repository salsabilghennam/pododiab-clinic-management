from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.billing.models import Payment
from apps.consultations.models import Consultation
from apps.patients.models import Patient

PASSWORD = "Test-Password-2026"
User = get_user_model()


def _make_user(username, first_name, last_name, role):
    return User.objects.create_user(
        username=username,
        password=PASSWORD,
        first_name=first_name,
        last_name=last_name,
        role=role,
    )


@pytest.fixture
def doctor(db):
    return _make_user("doctor", "Samir", "Mechri", User.Role.DOCTOR)


@pytest.fixture
def assistant(db):
    return _make_user("assistant", "Lynda", "Hamdi", User.Role.ASSISTANT)


@pytest.fixture
def doctor_client(doctor):
    client = Client()  # a fresh client, so doctor and assistant can be used in one test
    client.force_login(doctor)
    return client


@pytest.fixture
def assistant_client(assistant):
    client = Client()
    client.force_login(assistant)
    return client


@pytest.fixture
def patient(doctor):
    return Patient.objects.create(
        last_name="Bensalem",
        first_name="Amine",
        sex="M",
        date_of_birth=date(1992, 3, 14),
        phone="0550123456",
        address="12 rue Didouche Mourad, Alger",
        created_by=doctor,
    )


@pytest.fixture
def consultation(patient, doctor):
    """Clinical data that the assistant must never see."""
    return Consultation.objects.create(
        patient=patient,
        doctor=doctor,
        chief_complaint="Douleur talon",
        diagnosis="Talalgie",
        fee_amount=2500,
        status=Consultation.Status.FINAL,
    )


@pytest.fixture
def payment(consultation, doctor):
    return Payment.objects.create(
        consultation=consultation,
        amount=1000,
        method=Payment.Method.CASH,
        recorded_by=doctor,
    )
