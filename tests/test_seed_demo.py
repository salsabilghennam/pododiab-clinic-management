import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.core.management.commands.seed_demo import (
    ARCHIVED_PATIENT_COUNT,
    ASSISTANT_USERNAME,
    DEFAULT_DEMO_PASSWORD,
    DEMO_PASSWORD_ENV,
    DOCTOR_USERNAME,
    FICTIONAL_PATIENTS,
)
from apps.patients.models import Patient


@pytest.fixture
def seeded(db, monkeypatch):
    """Run the seed command with the default password, even in CI."""
    monkeypatch.delenv(DEMO_PASSWORD_ENV, raising=False)
    call_command("seed_demo")


def test_seed_creates_the_two_demo_users(seeded):
    assert User.objects.count() == 2

    doctor = User.objects.get(username=DOCTOR_USERNAME)
    assistant = User.objects.get(username=ASSISTANT_USERNAME)

    assert doctor.role == User.Role.DOCTOR
    assert doctor.full_name == "Dr Mecheri"
    assert doctor.is_staff is True
    assert doctor.is_superuser is True
    assert doctor.must_change_password is False
    assert doctor.check_password(DEFAULT_DEMO_PASSWORD)

    assert assistant.role == User.Role.ASSISTANT
    assert assistant.is_staff is False
    assert assistant.is_superuser is False
    assert assistant.must_change_password is False
    assert assistant.created_by == doctor


def test_seed_creates_fifty_patients_and_ten_archived(seeded):
    assert len(FICTIONAL_PATIENTS) == 50
    assert Patient.objects.count() == 50
    assert (
        Patient.objects.filter(archived_at__isnull=False).count()
        == ARCHIVED_PATIENT_COUNT
    )

    doctor = User.objects.get(username=DOCTOR_USERNAME)
    assert Patient.objects.filter(created_by=doctor).count() == 50
    assert all(patient.reference.startswith("PAT-") for patient in Patient.objects.all())


def test_seed_uses_stable_unique_phone_numbers(seeded):
    phones = list(Patient.objects.values_list("phone", flat=True))
    assert len(phones) == len(set(phones)) == 50
    assert all(phone.startswith("055") for phone in phones)


def test_archived_patients_record_who_archived_them(seeded):
    doctor = User.objects.get(username=DOCTOR_USERNAME)
    archived = Patient.objects.filter(archived_at__isnull=False)

    assert archived.count() == ARCHIVED_PATIENT_COUNT
    assert all(patient.archived_by_id == doctor.id for patient in archived)


def test_second_run_does_not_duplicate_data(seeded):
    call_command("seed_demo")

    assert User.objects.count() == 2
    assert Patient.objects.count() == 50
    assert (
        Patient.objects.filter(archived_at__isnull=False).count()
        == ARCHIVED_PATIENT_COUNT
    )


def test_second_run_does_not_reset_a_changed_password(seeded):
    doctor = User.objects.get(username=DOCTOR_USERNAME)
    doctor.set_password("a-new-local-password")
    doctor.save(update_fields=["password"])

    call_command("seed_demo")

    doctor.refresh_from_db()
    assert doctor.check_password("a-new-local-password")
    assert not doctor.check_password(DEFAULT_DEMO_PASSWORD)
