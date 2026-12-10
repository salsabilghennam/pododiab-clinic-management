import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.cache import add_never_cache_headers

PUBLIC_PREFIXES = ("/connexion/", "/static/")
SESSION_KEY = "_pd_last_activity"


class SessionIdleTimeoutMiddleware:
    """Déconnecte après SESSION_IDLE_TIMEOUT secondes d'inactivité (délai glissant)
    et renvoie vers la connexion avec le bandeau « Votre session a expiré »."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            now = int(time.time())
            last = request.session.get(SESSION_KEY)
            if last is not None and now - last > settings.SESSION_IDLE_TIMEOUT:
                logout(request)
                return redirect(f"{reverse('login')}?{urlencode({'expire': 1})}")
            request.session[SESSION_KEY] = now
        return self.get_response(request)


class NoStoreMiddleware:
    """Empêche le navigateur de garder les pages protégées, pour que le bouton
    Retour n'affiche rien après la déconnexion."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.user.is_authenticated:
            add_never_cache_headers(response)
        return response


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