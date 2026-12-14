import time
from unittest import mock

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.patients.models import Patient

User = get_user_model()
PASSWORD = "Test-Password-2026"


@pytest.fixture
def doctor(db):
    return User.objects.create_user(
        username="doctor.auth",
        password=PASSWORD,
        first_name="Samir",
        last_name="Mechri",
        role=User.Role.DOCTOR,
    )


@pytest.fixture
def assistant(db):
    return User.objects.create_user(
        username="assistant.auth",
        password=PASSWORD,
        first_name="Lynda",
        last_name="Hamdi",
        role=User.Role.ASSISTANT,
    )


def patient_payload(**overrides):
    data = {
        "last_name": "Bensalem",
        "first_name": "Amine",
        "date_of_birth": "12/04/1992",
        "sex": "M",
        "phone": "0550123456",
        "address": "12, rue Didouche Mourad, Alger",
    }
    data.update(overrides)
    return data


# ---------- Login / role landing ----------


def test_login_page_renders(client, db):
    response = client.get(reverse("login"))

    assert response.status_code == 200
    content = response.content.decode()
    assert 'id="id_username"' in content
    assert 'id="id_password"' in content
    assert "Se connecter" in content


def test_doctor_lands_on_dashboard(client, doctor):
    response = client.post(
        reverse("login"), {"username": doctor.username, "password": PASSWORD}
    )

    assert response.status_code == 302
    assert response.url == reverse("dashboard:index")


def test_assistant_lands_on_patient_list(client, assistant):
    response = client.post(
        reverse("login"), {"username": assistant.username, "password": PASSWORD}
    )

    assert response.status_code == 302
    assert response.url == reverse("patients:list")


def test_bad_credentials_show_one_generic_french_error(client, doctor):
    response = client.post(
        reverse("login"), {"username": doctor.username, "password": "wrong"}
    )

    assert response.status_code == 200
    content = response.content.decode()
    assert "Identifiant ou mot de passe incorrect." in content


def test_external_next_is_ignored(client, doctor):
    response = client.post(
        reverse("login"),
        {
            "username": doctor.username,
            "password": PASSWORD,
            "next": "https://evil.example/patient/1/",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("dashboard:index")


def test_idle_session_is_expelled_with_french_banner(client, doctor):
    client.force_login(doctor)
    session = client.session
    session["_pd_last_activity"] = int(time.time()) - settings.SESSION_IDLE_TIMEOUT - 1
    session.save()

    response = client.get(reverse("patients:list"))

    assert response.status_code == 302
    assert response.url.startswith(f"{reverse('login')}?expire=1")


def test_logout_is_post_only_and_flushes_the_session(client, doctor):
    client.force_login(doctor)

    assert client.get(reverse("logout")).status_code == 405

    response = client.post(reverse("logout"))
    assert response.status_code == 302
    assert response.url == reverse("login")
    assert client.get(reverse("patients:list")).status_code == 302


# ---------- Neutral 403 ----------


def test_assistant_gets_a_neutral_french_403(client, assistant):
    client.force_login(assistant)

    response = client.get(reverse("dashboard:index"))
    content = response.content.decode()

    assert response.status_code == 403
    assert "Accès refusé" in content
    assert "Bensalem" not in content
    assert "PAT-" not in content
    assert "Traceback" not in content


# ---------- Audit create / update ----------


def test_patient_create_is_audited(client, assistant):
    client.force_login(assistant)

    response = client.post(reverse("patients:create"), patient_payload())

    assert response.status_code == 302
    patient = Patient.objects.get()
    log = AuditLog.objects.get(action=AuditLog.Action.CREATE)
    assert log.actor == assistant
    assert log.patient == patient
    assert log.entity_type == "patient"
    assert log.entity_id == patient.pk
    assert log.ip_masked == "127.0.0.0"


def test_patient_update_audits_changed_fields(client, assistant):
    patient = Patient.objects.create(
        last_name="Bensalem",
        first_name="Amine",
        phone="0550 12 34 56",
        created_by=assistant,
        updated_by=assistant,
    )
    client.force_login(assistant)

    response = client.post(
        reverse("patients:update", args=[patient.pk]),
        patient_payload(phone="0661987654", address="Oran"),
    )

    assert response.status_code == 302
    log = AuditLog.objects.get(action=AuditLog.Action.UPDATE)
    assert log.actor == assistant
    assert log.patient == patient
    assert log.changes["Téléphone"]["avant"] == "0550 12 34 56"
    assert log.changes["Téléphone"]["après"] == "0661 98 76 54"
    assert log.changes["Adresse"]["après"] == "Oran"


def test_audit_failure_rolls_back_the_patient_write(client, assistant):
    client.force_login(assistant)

    with mock.patch(
        "apps.patients.views.record",
        side_effect=DatabaseError("audit unavailable"),
    ):
        response = client.post(reverse("patients:create"), patient_payload())

    assert response.status_code == 503
    assert not Patient.objects.exists()
    assert not AuditLog.objects.filter(action=AuditLog.Action.CREATE).exists()
