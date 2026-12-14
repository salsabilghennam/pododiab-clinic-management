from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.billing.models import Payment
from apps.consultations.models import Consultation
from apps.patients.models import Patient

from .models import MedicalEntry, MedicalSummary, Medication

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


@pytest.fixture
def patient(assistant):
    return Patient.objects.create(
        last_name="Bensalem", first_name="Amine", phone="0550 12 34 56", created_by=assistant
    )


@pytest.fixture
def dr_client(client, doctor):
    client.force_login(doctor)
    return client


# ---------- Liste médecin ----------


def test_doctor_list_shows_last_consultation_and_balance(dr_client, doctor, patient):
    c = Consultation.objects.create(
        patient=patient, doctor=doctor, status="final", fee_amount=Decimal("3000")
    )
    Payment.objects.create(consultation=c, amount=Decimal("500"), method="cash",
                           recorded_by=doctor)
    Consultation.objects.create(patient=patient, doctor=doctor, status="draft",
                                fee_amount=Decimal("9999"))
    response = dr_client.get(reverse("patients:list"))
    row = response.context["page"].object_list[0]
    assert row.balance == Decimal("2500")
    assert row.last_consultation is not None
    assert "2 500,00 DZD" in response.content.decode()


def test_patient_without_final_consultation_has_no_balance(dr_client, patient):
    response = dr_client.get(reverse("patients:list"))
    assert response.context["page"].object_list[0].fees_total is None


def test_status_filter_and_archived_hint(dr_client, assistant):
    Patient.objects.create(last_name="Haddad", first_name="Samira", phone="0771 55 66 77",
                           created_by=assistant, archived_at=timezone.now())
    response = dr_client.get(reverse("patients:list"), {"q": "haddad"})
    assert response.context["archived_matches"] == 1
    assert "1 patient archivé correspond à votre recherche" in response.content.decode()

    response = dr_client.get(reverse("patients:list"), {"q": "haddad", "statut": "archives"})
    assert [p.last_name for p in response.context["page"].object_list] == ["Haddad"]
    response = dr_client.get(reverse("patients:list"), {"statut": "tous"})
    assert response.context["total"] == 1


def test_assistant_cannot_use_status_filter(client, assistant):
    Patient.objects.create(last_name="Haddad", first_name="Samira", phone="0771 55 66 77",
                           created_by=assistant, archived_at=timezone.now())
    client.force_login(assistant)
    response = client.get(reverse("patients:list"), {"statut": "archives"})
    assert response.context["total"] == 0


# ---------- Dossier ----------


def test_doctor_sees_full_record_and_access_is_logged(dr_client, doctor, patient):
    MedicalEntry.objects.create(patient=patient, category="allergy", title="pénicilline",
                                details="Réaction cutanée.", recorded_by=doctor)
    response = dr_client.get(patient.get_absolute_url())
    content = response.content.decode()
    assert "Allergie : pénicilline." in content
    assert "Résumé médical" in content
    assert "Aucun médicament enregistré." in content
    assert AuditLog.objects.filter(action="record_view", patient=patient, actor=doctor).exists()


def test_assistant_does_not_see_medical_record(client, assistant, patient):
    client.force_login(assistant)
    content = client.get(patient.get_absolute_url()).content.decode()
    assert "Résumé médical" not in content
    assert "Les informations médicales sont réservées au médecin." in content


def test_summary_update(dr_client, doctor, patient):
    url = reverse("patients:summary_update", args=[patient.pk])
    response = dr_client.post(url, {"text": "  HTA suivie depuis 2019.  "}, follow=True)
    summary = MedicalSummary.objects.get(patient=patient)
    assert summary.text == "HTA suivie depuis 2019."
    assert summary.updated_by == doctor
    assert "Résumé médical enregistré." in response.content.decode()


@pytest.mark.parametrize(
    "name",
    [
        "patients:summary_update",
        "patients:medication_create",
    ],
)
def test_medical_writes_are_doctor_only(client, assistant, patient, name):
    client.force_login(assistant)
    response = client.post(reverse(name, args=[patient.pk]), {"text": "x", "name": "x"})
    assert response.status_code == 403


def test_medication_lifecycle(dr_client, doctor, patient):
    create = reverse("patients:medication_create", args=[patient.pk])
    response = dr_client.post(create, {"name": "  Metformine ", "dosage": "850 mg",
                                       "frequency": "2 fois par jour", "duration": "3 mois"})
    assert response.status_code == 302
    med = Medication.objects.get()
    assert med.name == "Metformine"
    assert med.started_on == timezone.localdate()
    assert med.recorded_by == doctor

    update = reverse("patients:medication_update", args=[patient.pk, med.pk])
    dr_client.post(update, {"name": "Metformine", "dosage": "1000 mg"})
    med.refresh_from_db()
    assert med.dosage == "1000 mg"

    remove = reverse("patients:medication_remove", args=[patient.pk, med.pk])
    dr_client.post(remove)
    med.refresh_from_db()
    assert med.removed_at is not None
    content = dr_client.get(patient.get_absolute_url()).content.decode()
    assert "Aucun médicament enregistré." in content


def test_medication_requires_name(dr_client, patient):
    response = dr_client.post(
        reverse("patients:medication_create", args=[patient.pk]), {"name": "   "}
    )
    assert response.status_code == 400
    assert "Le nom du médicament est obligatoire." in response.content.decode()
    assert not Medication.objects.exists()


def test_archived_record_is_read_only(dr_client, patient):
    patient.archived_at = timezone.now()
    patient.save()
    response = dr_client.post(
        reverse("patients:medication_create", args=[patient.pk]), {"name": "Metformine"}
    )
    assert response.status_code == 404
    content = dr_client.get(patient.get_absolute_url()).content.decode()
    assert "Dossier archivé : lecture seule." in content


def test_consultations_tab(dr_client, doctor, patient):
    Consultation.objects.create(patient=patient, doctor=doctor, status="final",
                                chief_complaint="Callosités plantaires")
    response = dr_client.get(patient.get_absolute_url(), {"onglet": "consultations"})
    assert "Callosités plantaires" in response.content.decode()
