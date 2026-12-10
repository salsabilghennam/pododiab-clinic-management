"""Demo data to try the Sprint 2 pages by hand.

    python manage.py seed_sprint2_demo

Safe to run twice (it never creates duplicates). Development only.
"""

from datetime import date

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.billing.models import Payment
from apps.consultations.models import Consultation
from apps.documents.models import Attachment
from apps.medical.models import MedicalEntry
from apps.patients.models import Patient

PASSWORD = "Pododiab-2026"


class Command(BaseCommand):
    help = "Create 2 users (doctor, assistant) and 3 patients (one archived) with clinical data."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is for development only (DEBUG=False).")

        doctor = self._user("doctor", "Samir", "Mechri", User.Role.DOCTOR)
        self._user("assistant", "Lynda", "Hamdi", User.Role.ASSISTANT)

        amine = self._patient(
            doctor, "Bensalem", "Amine", "0550123456", "12 rue Didouche Mourad, Alger"
        )
        if amine.date_of_birth is None:
            amine.date_of_birth = date(1992, 3, 14)
            amine.sex = Patient.Sex.MALE
            amine.save()
        self._patient(doctor, "Khelifi", "Fatima Zohra", "0661234567", "Bab Ezzouar, Alger")
        old = self._patient(doctor, "Haddad", "Samira", "0770112233", "")
        if not old.is_archived:
            old.archived_at = timezone.now()
            old.archived_by = doctor
            old.save()

        # Clinical + financial data, to PROVE the assistant never sees it.
        consultation = amine.consultations.first()
        if consultation is None:
            consultation = Consultation.objects.create(
                patient=amine,
                doctor=doctor,
                chief_complaint="Douleur talon",
                diagnosis="Talalgie",
                fee_amount=2500,
                status=Consultation.Status.FINAL,
            )
        if not consultation.payments.exists():
            Payment.objects.create(
                consultation=consultation,
                amount=1000,
                method=Payment.Method.CASH,
                recorded_by=doctor,
            )
        if not consultation.attachments.exists():
            Attachment.objects.create(
                consultation=consultation,
                file="attachments/demo/radio-pied.pdf",  # record only, no real file
                original_name="radio-pied.pdf",
                mime_type="application/pdf",
                size_bytes=1024,
                caption="Radio du pied gauche",
                uploaded_by=doctor,
            )

        # Medical background, for the doctor's hub.
        if not amine.medical_entries.exists():
            entry = MedicalEntry.Category
            for category, title, details in (
                (entry.ALLERGY, "Pénicilline", "Éruption cutanée"),
                (entry.DISEASE, "Diabète de type 2", "Depuis 2018"),
                (entry.SURGERY, "Appendicectomie", ""),
                (entry.TREATMENT, "Metformine 850 mg", "2 fois par jour"),
            ):
                MedicalEntry.objects.create(
                    patient=amine,
                    category=category,
                    title=title,
                    details=details,
                    recorded_by=doctor,
                )

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write(f"  doctor    / {PASSWORD}")
        self.stdout.write(f"  assistant / {PASSWORD}")

    def _user(self, username, first_name, last_name, role):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"first_name": first_name, "last_name": last_name, "role": role},
        )
        if created:
            user.set_password(PASSWORD)
            user.must_change_password = False
            user.save()
        return user

    def _patient(self, creator, last_name, first_name, phone, address):
        patient, _ = Patient.objects.get_or_create(
            last_name=last_name,
            first_name=first_name,
            defaults={"phone": phone, "address": address, "created_by": creator},
        )
        return patient
