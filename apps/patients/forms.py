from django import forms
from django.utils import timezone

from .models import Patient


class PatientForm(forms.ModelForm):
    date_of_birth = forms.DateField(
        label="Date de naissance",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )

    class Meta:
        model = Patient
        fields = ("last_name", "first_name", "phone", "date_of_birth", "sex", "address")
        labels = {
            "last_name": "Nom",
            "first_name": "Prénom",
            "phone": "Téléphone",
            "sex": "Sexe",
            "address": "Adresse",
        }
        widgets = {
            "phone": forms.TextInput(attrs={"type": "tel"}),
            "address": forms.Textarea(attrs={"rows": 2}),
        }

    def clean_date_of_birth(self):
        date_of_birth = self.cleaned_data["date_of_birth"]
        if date_of_birth and date_of_birth > timezone.localdate():
            raise forms.ValidationError("La date de naissance ne peut pas être dans le futur.")
        return date_of_birth
