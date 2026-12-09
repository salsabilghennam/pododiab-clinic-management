import re

from django import forms
from django.utils import timezone

from .models import Patient

PHONE_ERROR = "Le format du téléphone n'est pas valide. Utilisez 0X XX XX XX XX."


def phone_digits(value):
    """Garde uniquement les chiffres ; un préfixe +213 / 00213 redevient 0."""
    digits = re.sub(r"\D", "", value or "")
    if digits.startswith("00213"):
        digits = "0" + digits[5:]
    elif digits.startswith("213") and len(digits) == 12:
        digits = "0" + digits[3:]
    return digits


def format_phone(digits):
    """0550123456 -> « 0550 12 34 56 », comme sur les maquettes."""
    return f"{digits[:4]} {digits[4:6]} {digits[6:8]} {digits[8:10]}"


def find_phone_duplicate(phone, exclude_pk=None):
    """Premier patient actif qui a déjà ce numéro, ou None."""
    digits = phone_digits(phone)
    if len(digits) != 10:
        return None
    qs = Patient.objects.filter(phone=format_phone(digits), archived_at__isnull=True)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    return qs.order_by("pk").first()


def _clean_name(value):
    # « bensalem » saisi avec des espaces en trop -> « bensalem »
    return " ".join((value or "").split())


class PatientForm(forms.ModelForm):
    date_of_birth = forms.DateField(
        label="Date de naissance",
        required=False,
        input_formats=["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"],
        widget=forms.DateInput(
            format="%d/%m/%Y",
            attrs={"placeholder": "JJ/MM/AAAA", "inputmode": "numeric", "autocomplete": "off"},
        ),
        error_messages={"invalid": "La date doit être au format JJ/MM/AAAA."},
    )
    sex = forms.ChoiceField(
        label="Sexe",
        required=False,
        choices=[(Patient.Sex.FEMALE, "Femme"), (Patient.Sex.MALE, "Homme")],
        widget=forms.RadioSelect,
    )

    class Meta:
        model = Patient
        fields = ["last_name", "first_name", "date_of_birth", "sex", "phone", "address"]
        labels = {
            "last_name": "Nom",
            "first_name": "Prénom",
            "phone": "Téléphone",
            "address": "Adresse",
        }
        widgets = {
            "last_name": forms.TextInput(
                attrs={"placeholder": "Ex. : Bensalem", "autocomplete": "off"}
            ),
            "first_name": forms.TextInput(
                attrs={"placeholder": "Ex. : Amine", "autocomplete": "off"}
            ),
            "phone": forms.TextInput(
                attrs={"placeholder": "0X XX XX XX XX", "inputmode": "tel", "autocomplete": "off"}
            ),
            "address": forms.Textarea(attrs={"placeholder": "Numéro, rue, ville", "rows": 3}),
        }
        error_messages = {
            "last_name": {"required": "Le nom est obligatoire."},
            "first_name": {"required": "Le prénom est obligatoire."},
            "phone": {"required": "Le téléphone est obligatoire."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name != "sex":
                field.widget.attrs["class"] = "input"

    @property
    def age_hint(self):
        """« Âge calculé : 34 ans » sous la date, sinon le rappel du format."""
        born = None
        if self.is_bound:
            born = getattr(self, "cleaned_data", {}).get("date_of_birth")
        else:
            born = self.initial.get("date_of_birth")
        if not born:
            return "Format JJ/MM/AAAA."
        today = timezone.localdate()
        age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        return f"Âge calculé : {age} an{'s' if age > 1 else ''}"

    def clean_last_name(self):
        value = _clean_name(self.cleaned_data.get("last_name"))
        if not value:
            raise forms.ValidationError("Le nom est obligatoire.", code="required")
        return value

    def clean_first_name(self):
        value = _clean_name(self.cleaned_data.get("first_name"))
        if not value:
            raise forms.ValidationError("Le prénom est obligatoire.", code="required")
        return value

    def clean_phone(self):
        digits = phone_digits(self.cleaned_data.get("phone"))
        if len(digits) != 10 or not digits.startswith("0"):
            raise forms.ValidationError(PHONE_ERROR, code="invalid")
        return format_phone(digits)

    def clean_date_of_birth(self):
        value = self.cleaned_data.get("date_of_birth")
        if value and value > timezone.localdate():
            raise forms.ValidationError(
                "La date de naissance ne peut pas être dans le futur.", code="future"
            )
        if value and value.year < 1900:
            raise forms.ValidationError("La date de naissance n'est pas valide.", code="invalid")
        return value

    def clean_address(self):
        return (self.cleaned_data.get("address") or "").strip()

    @property
    def phone_duplicate(self):
        """Avertissement non bloquant : un autre dossier a le même numéro."""
        raw = self.data.get(self.add_prefix("phone")) if self.is_bound else self.initial.get(
            "phone"
        )
        return find_phone_duplicate(raw, exclude_pk=self.instance.pk)

    def error_summary(self):
        """Un message par champ en erreur, dans l'ordre du formulaire."""
        summary = [str(e) for e in self.non_field_errors()]
        for field in self:
            if field.errors:
                summary.append(str(field.errors[0]))
        return summary
