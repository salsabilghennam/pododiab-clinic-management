import pytest
from django.contrib.auth import get_user_model


@pytest.mark.django_db
def test_doctor_account_keeps_its_role():
    """The smallest possible test: the custom user and its role work."""
    user_model = get_user_model()

    doctor = user_model.objects.create_user(
        username="doctor",
        password="not-a-real-password",
        first_name="Test",
        last_name="Doctor",
        role=user_model.Role.DOCTOR,
    )

    assert doctor.role == user_model.Role.DOCTOR
    assert doctor.full_name == "Test Doctor"
    assert str(doctor) == "Test Doctor"
