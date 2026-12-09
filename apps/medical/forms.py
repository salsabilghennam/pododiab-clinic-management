from django import forms

from .models import Medication


class MedicalSummaryForm(forms.Form):
    text = forms.CharField(
        label="Résumé médical",
        required=False,
        strip=True,
        widget=forms.Textarea(attrs={"rows": 5}),
    )


class MedicationForm(forms.ModelForm):
    class Meta:
        model = Medication
        fields = ["name", "dosage", "frequency", "duration"]
        labels = {
            "name": "Médicament",
            "dosage": "Dosage",
            "frequency": "Fréquence",
            "duration": "Durée",
        }
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Ex. : Metformine"}),
            "dosage": forms.TextInput(attrs={"placeholder": "850 mg"}),
            "frequency": forms.TextInput(attrs={"placeholder": "2 fois par jour"}),
            "duration": forms.TextInput(attrs={"placeholder": "3 mois"}),
        }
        error_messages = {"name": {"required": "Le nom du médicament est obligatoire."}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "input"
            field.widget.attrs["autocomplete"] = "off"
            # Les champs vivent dans une ligne de tableau, le <form> est à côté.
            field.widget.attrs["form"] = "med-form"

    def clean(self):
        cleaned = super().clean()
        for key in ("name", "dosage", "frequency", "duration"):
            if isinstance(cleaned.get(key), str):
                cleaned[key] = " ".join(cleaned[key].split())
        if "name" in self.fields and not cleaned.get("name") and "name" not in self.errors:
            self.add_error("name", "Le nom du médicament est obligatoire.")
        return cleaned
