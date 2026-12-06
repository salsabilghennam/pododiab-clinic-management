"""Schema rules that must keep holding (S1-11)."""

from datetime import timedelta

import pytest
from django.db.models import ProtectedError
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.consultations.models import Consultation
from apps.patients.models import Patient


@pytest.fixture
def doctor(db):
    return User.objects.create_user(
        username="doctor.tests",
        password="test-only",
        role=User.Role.DOCTOR,
    )


def make_patient(doctor, phone="0550000001"):
    return Patient.objects.create(
        last_name="Test",
        first_name="Patient",
        phone=phone,
        created_by=doctor,
    )


def make_audit_log(doctor):
    return AuditLog.objects.create(
        actor=doctor,
        actor_role=User.Role.DOCTOR,
        action=AuditLog.Action.CREATE,
        entity_type="patient",
        summary="Test audit entry",
    )


def test_patient_reference_uses_pat_format(doctor):
    patient = make_patient(doctor)

    assert patient.reference == f"PAT-{patient.pk:06d}"
    assert patient.reference.startswith("PAT-")
    assert len(patient.reference) == 10


def test_audit_log_cannot_be_updated(doctor):
    log = make_audit_log(doctor)
    log.summary = "Changed"

    with pytest.raises(ValueError):
        log.save()


def test_audit_log_cannot_be_deleted(doctor):
    log = make_audit_log(doctor)

    with pytest.raises(ValueError):
        log.delete()


def test_user_with_patients_cannot_be_deleted(doctor):
    make_patient(doctor)

    with pytest.raises(ProtectedError):
        doctor.delete()


def test_consultations_are_ordered_newest_first(doctor):
    patient = make_patient(doctor)
    now = timezone.now()
    older = Consultation.objects.create(
        patient=patient,
        doctor=doctor,
        consulted_at=now - timedelta(days=1),
    )
    newer = Consultation.objects.create(
        patient=patient,
        doctor=doctor,
        consulted_at=now,
    )

    assert list(Consultation.objects.all()) == [newer, older]
