"""V1-10 - Doctor patient hub (AC-PH-01..12) and V1-06 for the assistant on the same URL."""

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.documents.models import Attachment
from apps.medical.models import MedicalEntry

Category = MedicalEntry.Category


def _entry(patient, doctor, category, title, details="", **extra):
    return MedicalEntry.objects.create(
        patient=patient, category=category, title=title, details=details,
        recorded_by=doctor, **extra,
    )  # fmt: skip


def _hub(client, patient, name="patients:detail"):
    return client.get(reverse(name, args=[patient.pk])).content.decode()


@pytest.fixture
def attachment(consultation, doctor):
    return Attachment.objects.create(
        consultation=consultation,
        file="attachments/1/radio.pdf",
        original_name="radio.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        caption="Radio du pied",
        uploaded_by=doctor,
    )


# ---------- header ----------
def test_header_shows_name_reference_age_and_phone(doctor_client, patient):
    page = _hub(doctor_client, patient)
    assert "Bensalem Amine" in page
    assert patient.reference in page
    assert f"{patient.age} ans" in page
    assert "0550123456" in page
    assert "Dossier administratif" not in page  # that is the assistant page


def test_archived_badge_and_restore_button_only_when_archived(doctor_client, patient, doctor):
    page = _hub(doctor_client, patient)
    assert "Archivé" not in page and "Restaurer" not in page and "Archiver" in page
    patient.archived_at, patient.archived_by = timezone.now(), doctor
    patient.save()
    page = _hub(doctor_client, patient)
    assert "Archivé" in page and "Restaurer" in page


# ---------- tabs + counters ----------
def test_tabs_are_links_and_mark_the_open_one(doctor_client, patient):
    page = _hub(doctor_client, patient)
    for name in ("patients:detail", "patients:consultations", "patients:documents"):
        assert f'href="{reverse(name, args=[patient.pk])}"' in page
    assert page.count('aria-current="page"') == 1  # exactly one open tab
    consultations = _hub(doctor_client, patient, "patients:consultations")
    assert consultations.count('aria-current="page"') == 1


def test_counters(doctor_client, patient, consultation, attachment):
    page = _hub(doctor_client, patient)
    assert "Consultations <span" in page
    assert page.count(">1</span>") == 2  # one consultation, one document


def test_counters_ignore_voided_consultations_and_removed_documents(
    doctor_client, patient, consultation, attachment
):
    consultation.status = consultation.Status.VOID
    consultation.save()
    attachment.removed_at = timezone.now()
    attachment.save()
    page = _hub(doctor_client, patient)
    assert page.count(">0</span>") == 2


# ---------- allergy alert ----------
def test_allergy_alert_on_every_tab(doctor_client, patient, doctor):
    _entry(patient, doctor, Category.ALLERGY, "Pénicilline", "Éruption")
    for name in ("patients:detail", "patients:consultations", "patients:documents"):
        page = _hub(doctor_client, patient, name)
        assert "Alerte allergie" in page and "Pénicilline" in page


def test_no_allergy_alert_without_allergy(doctor_client, patient):
    assert "Alerte allergie" not in _hub(doctor_client, patient)


# ---------- summary + medications ----------
def test_overview_shows_history_and_current_medications(doctor_client, patient, doctor):
    _entry(patient, doctor, Category.DISEASE, "Diabète de type 2")
    _entry(patient, doctor, Category.TREATMENT, "Metformine 850 mg", "2 fois par jour")
    _entry(patient, doctor, Category.TREATMENT, "Ancien traitement", is_active=False)
    page = _hub(doctor_client, patient)
    assert "Diabète de type 2" in page
    assert "Metformine 850 mg" in page and "2 fois par jour" in page
    assert "Ancien traitement" not in page


def test_french_empty_states(doctor_client, patient):
    assert "Aucun antécédent renseigné." in _hub(doctor_client, patient)
    assert "Aucun médicament en cours." in _hub(doctor_client, patient)
    consultations = _hub(doctor_client, patient, "patients:consultations")
    documents = _hub(doctor_client, patient, "patients:documents")
    assert "Aucune consultation enregistrée." in consultations
    assert "Aucun document." in documents


def test_consultations_and_documents_tabs_list_their_data(
    doctor_client, patient, consultation, attachment
):
    assert "Douleur talon" in _hub(doctor_client, patient, "patients:consultations")
    assert "radio.pdf" in _hub(doctor_client, patient, "patients:documents")


# ---------- archive / restore ----------
def test_doctor_can_archive_then_restore(doctor_client, patient, doctor):
    url = reverse("patients:archive", args=[patient.pk])
    response = doctor_client.post(url, {"action": "archive"})
    assert response.status_code == 302
    patient.refresh_from_db()
    assert patient.is_archived and patient.archived_by == doctor

    doctor_client.post(url, {"action": "restore"})
    patient.refresh_from_db()
    assert not patient.is_archived and patient.archived_by is None


def test_archive_needs_post(doctor_client, patient):
    assert doctor_client.get(reverse("patients:archive", args=[patient.pk])).status_code == 405


def test_assistant_cannot_archive(assistant_client, patient):
    response = assistant_client.post(
        reverse("patients:archive", args=[patient.pk]), {"action": "archive"}
    )
    assert response.status_code == 403
    patient.refresh_from_db()
    assert not patient.is_archived


# ---------- same URL, assistant ----------
def test_assistant_still_gets_the_administrative_page(
    assistant_client, patient, doctor, consultation
):
    _entry(patient, doctor, Category.ALLERGY, "Pénicilline")
    page = _hub(assistant_client, patient)
    assert "Dossier administratif" in page
    for secret in ("Pénicilline", "Douleur talon", "Vue d'ensemble", "Alerte allergie"):
        assert secret not in page
