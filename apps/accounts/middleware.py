from urllib.parse import urlencode

from django.shortcuts import redirect
from django.urls import reverse

PUBLIC_PREFIXES = ("/connexion/", "/static/")


class LoginRequiredMiddleware:
    """Toute page exige une session, sauf la connexion et les fichiers statiques."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated and not request.path.startswith(PUBLIC_PREFIXES):
            login_url = reverse("login")
            if request.path in ("/", ""):
                return redirect(login_url)
            return redirect(f"{login_url}?{urlencode({'next': request.get_full_path()})}")
        return self.get_response(request)