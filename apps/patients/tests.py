import datetime
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.db import DatabaseError
from django.urls import reverse
from django.utils import timezone

from .forms import PatientForm, format_phone, phone_digits
from .models import Patient

pytestmark = pytest.mark.django_db


@pytest.fixture
def assistant():
    return get_user_model().objects.create_user(
        username="lynda",
        password="pas-un-vrai-mdp",
        first_name="Lynda",
        last_name="Hamdi",
        role="assistant",
    )


@pytest.fixture
def client_in(client, assistant):
    client.force_login(assistant)
    return client


def make_patient(user, **kwargs):
    data = {
        "last_name": "Bensalem",
        "first_name": "Amine",
        "phone": "0550 12 34 56",
        "created_by": user,
        "updated_by": user,
    }
    data.update(kwargs)
    return Patient.objects.create(**data)


def valid_post(**overrides):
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


# ---------- Formulaire ----------


@pytest.mark.parametrize(
    "raw",
    ["0550123456", "0550 12 34 56", "05 50 12 34 56", "0550-12-34-56", "+213 550 12 34 56"],
)
def test_phone_is_normalised(raw):
    form = PatientForm(data=valid_post(phone=raw))
    assert form.is_valid(), form.errors
    assert form.cleaned_data["phone"] == "0550 12 34 56"


@pytest.mark.parametrize("raw", ["055 12 34", "1550123456", "05501234567", "abc"])
def test_invalid_phone_is_rejected(raw):
    form = PatientForm(data=valid_post(phone=raw))
    assert not form.is_valid()
    assert "format du téléphone" in form.errors["phone"][0]


def test_phone_helpers():
    assert phone_digits("00213 661 98 76 54") == "0661987654"
    assert format_phone("0661987654") == "0661 98 76 54"


def test_names_are_trimmed():
    form = PatientForm(data=valid_post(last_name="  Ben   Salem ", first_name=" Amine  "))
    assert form.is_valid()
    assert form.cleaned_data["last_name"] == "Ben Salem"
    assert form.cleaned_data["first_name"] == "Amine"


def test_blank_names_report_mockup_messages():
    form = PatientForm(data=valid_post(last_name="   ", first_name="", phone="055 12 34"))
    assert not form.is_valid()
    assert form.error_summary() == [
        "Le nom est obligatoire.",
        "Le prénom est obligatoire.",
        "Le format du téléphone n'est pas valide. Utilisez 0X XX XX XX XX.",
    ]


def test_birth_date_cannot_be_in_the_future():
    tomorrow = timezone.localdate() + datetime.timedelta(days=1)
    form = PatientForm(data=valid_post(date_of_birth=tomorrow.strftime("%d/%m/%Y")))
    assert not form.is_valid()
    assert "futur" in form.errors["date_of_birth"][0]


def test_birth_date_uses_french_format():
    form = PatientForm(data=valid_post(date_of_birth="1992-04-12"))
    assert not form.is_valid()
    assert "JJ/MM/AAAA" in form.errors["date_of_birth"][0]


def test_optional_fields_can_stay_empty():
    form = PatientForm(data=valid_post(date_of_birth="", sex="", address=""))
    assert form.is_valid(), form.errors


# ---------- Accès ----------


@pytest.mark.parametrize("name", ["patients:list", "patients:create", "patients:phone_check"])
def test_pages_require_login(client, name):
    response = client.get(reverse(name))
    assert response.status_code == 302
    assert response.url.startswith(reverse("login"))


# ---------- Liste et recherche ----------


def test_list_shows_active_patients_only(client_in, assistant):
    make_patient(assistant)
    make_patient(
        assistant, last_name="Archivé", phone="0661 00 00 00", archived_at=timezone.now()
    )
    response = client_in.get(reverse("patients:list"))
    assert response.status_code == 200
    content = response.content.decode()
    assert "Bensalem Amine" in content
    assert "Archivé" not in content


def test_empty_clinic_shows_first_patient_prompt(client_in):
    response = client_in.get(reverse("patients:list"))
    assert "Aucun patient pour le moment." in response.content.decode()


@pytest.mark.parametrize(
    "query",
    ["benali", "BENALI", "Bénali", "karim benali", "Benali Karim", "0770", "0770 11", "PAT-0000"],
)
def test_search_ignores_accents_case_and_order(client_in, assistant, query):
    make_patient(assistant, last_name="Bénali", first_name="Karim", phone="0770 11 22 33")
    make_patient(assistant)
    response = client_in.get(reverse("patients:list"), {"q": query})
    names = [p.last_name for p in response.context["page"].object_list]
    assert "Bénali" in names


def test_search_without_result_shows_empty_state(client_in, assistant):
    make_patient(assistant)
    response = client_in.get(reverse("patients:list"), {"q": "benali"})
    content = response.content.decode()
    assert "0 patient trouvé pour « benali »" in content
    assert "Aucun patient ne correspond à « benali »." in content
    assert "Effacer la recherche" in content


# ---------- Création ----------


def test_create_sets_author_and_redirects_with_toast(client_in, assistant):
    response = client_in.post(reverse("patients:create"), valid_post(), follow=True)
    patient = Patient.objects.get()
    assert response.redirect_chain[-1][0] == patient.get_absolute_url()
    assert patient.created_by == assistant
    assert patient.updated_by == assistant
    assert patient.phone == "0550 12 34 56"
    assert patient.reference == f"PAT-{patient.pk:06d}"
    content = response.content.decode()
    assert "Patient enregistré." in content
    assert f"Référence attribuée : {patient.reference}" in content


def test_create_with_errors_keeps_input(client_in):
    response = client_in.post(
        reverse("patients:create"), valid_post(last_name="", first_name="", phone="055 12 34")
    )
    assert response.status_code == 200
    assert not Patient.objects.exists()
    content = response.content.decode()
    assert "Le formulaire contient 3 erreurs." in content
    assert 'value="055 12 34"' in content


def test_duplicate_phone_warns_but_does_not_block(client_in, assistant):
    existing = make_patient(assistant)
    url = reverse("patients:phone_check")

    data = client_in.get(url, {"phone": "0550123456"}).json()
    assert data["duplicate"]["reference"] == existing.reference
    assert data["duplicate"]["url"] == existing.get_absolute_url()

    response = client_in.post(reverse("patients:create"), valid_post(first_name="Ilyes"))
    assert response.status_code == 302
    assert Patient.objects.filter(phone="0550 12 34 56").count() == 2


def test_phone_check_ignores_current_patient_and_bad_input(client_in, assistant):
    patient = make_patient(assistant)
    url = reverse("patients:phone_check")
    assert client_in.get(url, {"phone": "0550123456", "exclude": patient.pk}).json() == {
        "duplicate": None
    }
    assert client_in.get(url, {"phone": "0550"}).json() == {"duplicate": None}


def test_database_error_keeps_input_and_shows_banner(client_in):
    with mock.patch.object(Patient, "save", side_effect=DatabaseError("boom")):
        response = client_in.post(reverse("patients:create"), valid_post())
    assert response.status_code == 503
    content = response.content.decode()
    assert "Le patient n’a pas pu être enregistré. Réessayez." in content
    assert "Vos saisies sont conservées." in content
    assert 'value="Bensalem"' in content
    assert not Patient.objects.exists()


# ---------- Fiche et modification ----------


def test_detail_page(client_in, assistant):
    patient = make_patient(
        assistant, date_of_birth=datetime.date(1992, 4, 12), sex="M", address="Alger"
    )
    response = client_in.get(patient.get_absolute_url())
    content = response.content.decode()
    assert response.status_code == 200
    assert "Amine Bensalem" in content
    assert patient.reference in content
    assert "Masculin" in content
    assert "Actif" in content
    assert "Lynda Hamdi" in content


def test_detail_unknown_patient_is_404(client_in):
    assert client_in.get(reverse("patients:detail", args=[999])).status_code == 404


def test_update_records_editor(client_in, assistant):
    patient = make_patient(assistant)
    other = get_user_model().objects.create_user(
        username="dr", password="x", first_name="Samir", last_name="Haddad", role="doctor"
    )
    client_in.force_login(other)
    response = client_in.post(
        reverse("patients:update", args=[patient.pk]),
        valid_post(phone="0661 98 76 54", address="Oran"),
        follow=True,
    )
    patient.refresh_from_db()
    assert patient.phone == "0661 98 76 54"
    assert patient.address == "Oran"
    assert patient.created_by == assistant
    assert patient.updated_by == other
    assert "Modifications enregistrées." in response.content.decode()


def test_update_form_header_keeps_saved_name_on_error(client_in, assistant):
    patient = make_patient(assistant)
    response = client_in.post(
        reverse("patients:update", args=[patient.pk]), valid_post(first_name="")
    )
    assert response.status_code == 200
    assert response.context["patient"].first_name == "Amine"


def test_archived_patient_cannot_be_edited(client_in, assistant):
    patient = make_patient(assistant, archived_at=timezone.now())
    response = client_in.get(reverse("patients:update", args=[patient.pk]))
    assert response.status_code == 302
    assert response.url == patient.get_absolute_url()
