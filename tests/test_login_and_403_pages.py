"""Sprint 2 - S2-01b (login page) and S2-04b (403 page)."""

import re

from django.urls import reverse

from tests.conftest import PASSWORD


# ---------- S2-01b : login page ----------
def test_login_page_has_labelled_fields_and_uses_tailwind(client, db):
    page = client.get(reverse("accounts:login")).content.decode()
    assert re.search(r'<label for="id_username"[^>]*>\s*Identifiant', page)
    assert re.search(r'<label for="id_password"[^>]*>\s*Mot de passe', page)
    assert 'id="id_username"' in page and 'id="id_password"' in page
    assert "css/tailwind.css" in page and "bootstrap" not in page
    assert "focus:ring-2" in page  # visible focus


def test_login_page_first_field_has_autofocus(client, db):
    page = client.get(reverse("accounts:login")).content.decode()
    assert re.search(r'id="id_username"[^>]*autofocus', page)


def test_login_wrong_password_shows_one_generic_error(client, doctor):
    response = client.post(
        reverse("accounts:login"), {"username": doctor.username, "password": "faux"}
    )
    page = response.content.decode()
    assert 'role="alert"' in page
    assert "Identifiant ou mot de passe incorrect." in page


def test_login_unknown_user_shows_the_same_error(client, db):
    response = client.post(reverse("accounts:login"), {"username": "nobody", "password": "x"})
    assert "Identifiant ou mot de passe incorrect." in response.content.decode()


def test_login_works_and_redirects_to_patients(client, doctor):
    response = client.post(
        reverse("accounts:login"), {"username": doctor.username, "password": PASSWORD}
    )
    assert response.status_code == 302
    assert response.url == reverse("patients:list")


def test_login_page_has_no_app_navigation_when_logged_out(client, db):
    page = client.get(reverse("accounts:login")).content.decode()
    assert "Se déconnecter" not in page


def test_anonymous_user_is_sent_to_login(client, patient):
    response = client.get(reverse("patients:detail", args=[patient.pk]))
    assert response.status_code == 302
    assert response.url.startswith(reverse("accounts:login"))


# ---------- S2-04b : 403 page ----------
def test_403_is_french_neutral_and_leaks_nothing(assistant_client, patient):
    response = assistant_client.get(reverse("patients:consultations", args=[patient.pk]))
    page = response.content.decode()
    assert response.status_code == 403
    assert "Accès refusé" in page and "Erreur 403" in page
    assert reverse("patients:list") in page  # a safe way back
    for leak in ("Bensalem", "Amine", patient.reference, "Traceback", "PermissionDenied"):
        assert leak not in page


def test_403_uses_tailwind(assistant_client, patient):
    page = assistant_client.get(reverse("patients:documents", args=[patient.pk])).content.decode()
    assert "css/tailwind.css" in page and "bootstrap" not in page


def test_403_for_unknown_patient_does_not_reveal_if_it_exists(assistant_client, db):
    response = assistant_client.get(reverse("patients:consultations", args=[999999]))
    assert response.status_code == 403
