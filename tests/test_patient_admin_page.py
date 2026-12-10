"""Sprint 2 - S2-09a (record view) and S2-09b (record template)."""

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

CLINICAL_TABLES = (
    "consultations_consultation",
    "consultations_prescriptionitem",
    "billing_payment",
    "documents_attachment",
    "medical_medicalentry",
)


def _record_page(client, patient):
    return client.get(reverse("patients:detail", args=[patient.pk])).content.decode()


def test_page_shows_identity_and_contact(assistant_client, patient):
    page = _record_page(assistant_client, patient)
    assert "Bensalem Amine" in page
    assert patient.reference in page
    assert "0550123456" in page
    assert "12 rue Didouche Mourad" in page
    assert "14/03/1992" in page
    assert "Dossier administratif" in page


def test_page_has_edit_action(assistant_client, patient):
    page = _record_page(assistant_client, patient)
    assert reverse("patients:edit", args=[patient.pk]) in page


def test_page_shows_no_clinical_or_financial_data(assistant_client, patient, consultation, payment):
    page = _record_page(assistant_client, patient)
    for secret in ("Douleur talon", "Talalgie", "2500", "2 500", "Solde", "Paiement"):
        assert secret not in page
    # no clinical tabs
    assert reverse("patients:consultations", args=[patient.pk]) not in page
    assert reverse("patients:documents", args=[patient.pk]) not in page


def test_archived_badge_only_when_archived(assistant_client, patient, doctor):
    assert "Archivé" not in _record_page(assistant_client, patient)
    patient.archived_at = timezone.now()
    patient.archived_by = doctor
    patient.save()
    assert "Archivé" in _record_page(assistant_client, patient)


def test_clinical_urls_return_403_for_assistant(assistant_client, patient):
    for name in ("patients:consultations", "patients:documents"):
        response = assistant_client.get(reverse(name, args=[patient.pk]))
        assert response.status_code == 403
        assert "Bensalem" not in response.content.decode()


def test_doctor_can_open_clinical_urls(doctor_client, patient):
    for name in ("patients:consultations", "patients:documents"):
        assert doctor_client.get(reverse(name, args=[patient.pk])).status_code == 200


def test_assistant_view_does_not_query_clinical_tables(assistant_client, patient, consultation):
    with CaptureQueriesContext(connection) as queries:
        response = assistant_client.get(reverse("patients:detail", args=[patient.pk]))
    assert response.status_code == 200
    for query in queries:
        assert not any(table in query["sql"].lower() for table in CLINICAL_TABLES)


def test_unknown_patient_gives_404(assistant_client, db):
    assert assistant_client.get(reverse("patients:detail", args=[999999])).status_code == 404
