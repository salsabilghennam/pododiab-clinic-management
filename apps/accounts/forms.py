from django import forms
from django.contrib.auth import authenticate

GENERIC_ERROR = "Identifiant ou mot de passe incorrect."


class LoginForm(forms.Form):
    username = forms.CharField(
        label="Identifiant",
        max_length=150,
        error_messages={"required": "Saisissez votre identifiant."},
        widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True}),
    )
    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        error_messages={"required": "Saisissez votre mot de passe."},
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, request, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        username, password = cleaned.get("username"), cleaned.get("password")
        if username and password:
            self.user = authenticate(self.request, username=username, password=password)
            # Même message pour un mauvais identifiant, un mauvais mot de passe
            # ou un compte désactivé : on ne révèle rien.
            if self.user is None or not self.user.is_active:
                raise forms.ValidationError(GENERIC_ERROR, code="invalid_login")
        return cleaned