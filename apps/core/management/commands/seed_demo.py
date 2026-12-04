
from __future__ import annotations

import os
from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.patients.models import Patient

DOCTOR_USERNAME = "doctor.demo"
ASSISTANT_USERNAME = "assistant.demo"
DEMO_PASSWORD_ENV = "PODODIAB_DEMO_PASSWORD"
DEFAULT_DEMO_PASSWORD = "DemoPododiab2026!"


FICTIONAL_PATIENTS = [
    ("Benali", "Amina", Patient.Sex.FEMALE),
    ("Bouzid", "Yacine", Patient.Sex.MALE),
    ("Cherif", "Meriem", Patient.Sex.FEMALE),
    ("Haddad", "Sofiane", Patient.Sex.MALE),
    ("Mansouri", "Yasmine", Patient.Sex.FEMALE),
    ("Bensalem", "Karim", Patient.Sex.MALE),
    ("Belkacem", "Lina", Patient.Sex.FEMALE),
    ("Hamdi", "Bilal", Patient.Sex.MALE),
    ("Boumediene", "Nesrine", Patient.Sex.FEMALE),
    ("Saidi", "Riad", Patient.Sex.MALE),
    ("Brahimi", "Rania", Patient.Sex.FEMALE),
    ("Khelifi", "Walid", Patient.Sex.MALE),
    ("Meziane", "Sabrina", Patient.Sex.FEMALE),
    ("Bouazza", "Anis", Patient.Sex.MALE),
    ("Zerrouki", "Souad", Patient.Sex.FEMALE),
    ("Benyahia", "Adel", Patient.Sex.MALE),
    ("Larbi", "Kahina", Patient.Sex.FEMALE),
    ("Taleb", "Mehdi", Patient.Sex.MALE),
    ("Guerroudj", "Lynda", Patient.Sex.FEMALE),
    ("Boudiaf", "Ayoub", Patient.Sex.MALE),
    ("Slimani", "Mounia", Patient.Sex.FEMALE),
    ("Ait Ali", "Ilyes", Patient.Sex.MALE),
    ("Ouali", "Assia", Patient.Sex.FEMALE),
    ("Djebbar", "Rayan", Patient.Sex.MALE),
    ("Ferhat", "Imene", Patient.Sex.FEMALE),
    ("Gacem", "Nabil", Patient.Sex.MALE),
    ("Hachemi", "Hanane", Patient.Sex.FEMALE),
    ("Ikhlef", "Samir", Patient.Sex.MALE),
    ("Kaddour", "Chaima", Patient.Sex.FEMALE),
    ("Lounis", "Mourad", Patient.Sex.MALE),
    ("Mameri", "Wissam", Patient.Sex.FEMALE),
    ("Naceri", "Rachid", Patient.Sex.MALE),
    ("Ould Ali", "Fatima", Patient.Sex.FEMALE),
    ("Rahmani", "Djamel", Patient.Sex.MALE),
    ("Sahraoui", "Zineb", Patient.Sex.FEMALE),
    ("Touati", "Fouad", Patient.Sex.MALE),
    ("Yousfi", "Kenza", Patient.Sex.FEMALE),
    ("Ziani", "Hocine", Patient.Sex.MALE),
    ("Amrani", "Nour", Patient.Sex.FEMALE),
    ("Belaid", "Kamel", Patient.Sex.MALE),
    ("Benaissa", "Malak", Patient.Sex.FEMALE),
    ("Boudjema", "Lounis", Patient.Sex.MALE),
    ("Chaoui", "Sara", Patient.Sex.FEMALE),
    ("Daoud", "Malik", Patient.Sex.MALE),
    ("Djelloul", "Ryma", Patient.Sex.FEMALE),
    ("Ghezali", "Noureddine", Patient.Sex.MALE),
    ("Hamzaoui", "Selma", Patient.Sex.FEMALE),
    ("Kaci", "Omar", Patient.Sex.MALE),
    ("Kherbache", "Yousra", Patient.Sex.FEMALE),
    ("Zeroual", "Zakaria", Patient.Sex.MALE),
]

ALGERIAN_CITIES = [
    "Alger",
    "Oran",
    "Constantine",
    "Annaba",
    "Blida",
    "Sétif",
    "Tizi Ouzou",
    "Béjaïa",
    "Batna",
    "Tlemcen",
]

ARCHIVED_PATIENT_COUNT = 10


class Command(BaseCommand):
    help = "Create repeatable, fictional demo users and patients."

    @transaction.atomic
    def handle(self, *args, **options):
        password = os.environ.get(DEMO_PASSWORD_ENV, DEFAULT_DEMO_PASSWORD)

        doctor, doctor_created = self._ensure_user(
            username=DOCTOR_USERNAME,
            first_name="Dr",
            last_name="Mecheri",
            role=User.Role.DOCTOR,
            password=password,
            is_staff=True,
            is_superuser=True,
        )
        assistant, assistant_created = self._ensure_user(
            username=ASSISTANT_USERNAME,
            first_name="Nadia",
            last_name="Cherif",
            role=User.Role.ASSISTANT,
            password=password,
            created_by=doctor,
        )

        created_patients = 0
        reused_patients = 0
        for index, (last_name, first_name, sex) in enumerate(FICTIONAL_PATIENTS):
            phone = f"055{index:07d}"
            archived = index >= len(FICTIONAL_PATIENTS) - ARCHIVED_PATIENT_COUNT
            city = ALGERIAN_CITIES[index % len(ALGERIAN_CITIES)]
            _, created = Patient.objects.get_or_create(
                phone=phone,
                defaults={
                    "last_name": last_name,
                    "first_name": first_name,
                    "sex": sex,
                    "date_of_birth": self._birth_date(index),
                    "address": (
                        f"Cité 1er Novembre, Bâtiment {index + 1}, {city}, Algérie"
                    ),
                    "created_by": doctor,
                    "archived_at": timezone.now() if archived else None,
                    "archived_by": doctor if archived else None,
                },
            )
            if created:
                created_patients += 1
            else:
                reused_patients += 1

        self.stdout.write(self.style.SUCCESS("Demo data is ready."))
        self.stdout.write(
            f"  Users: {DOCTOR_USERNAME} (doctor), {ASSISTANT_USERNAME} (assistant)"
        )
        if doctor_created or assistant_created:
            self.stdout.write(f"  Password: {password}")
        else:
            self.stdout.write("  Password: unchanged (existing demo accounts)")
        self.stdout.write(
            f"  Patients: {created_patients} created, {reused_patients} already present"
        )
        self.stdout.write(f"  Archived patients: {ARCHIVED_PATIENT_COUNT}")

    def _ensure_user(
        self,
        *,
        username: str,
        first_name: str,
        last_name: str,
        role: str,
        password: str,
        created_by: User | None = None,
        is_staff: bool = False,
        is_superuser: bool = False,
    ) -> tuple[User, bool]:
        user, created = User.objects.update_or_create(
            username=username,
            defaults={
                "first_name": first_name,
                "last_name": last_name,
                "role": role,
                "is_staff": is_staff,
                "is_superuser": is_superuser,
                "is_active": True,
                "must_change_password": False,
                "created_by": created_by,
            },
        )
        if created:
            user.set_password(password)
            user.save(update_fields=["password"])
        return user, created

    @staticmethod
    def _birth_date(index: int) -> date:
        return date(1935 + (index * 7) % 70, (index % 12) + 1, (index % 28) + 1)
