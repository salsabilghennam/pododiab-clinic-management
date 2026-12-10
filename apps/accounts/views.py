from django.shortcuts import redirect, render, resolve_url
from django.contrib.auth import login
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters


from django.contrib.auth import login, logout
from django.views.decorators.http import require_POST

from .forms import LoginForm

LOCKOUT_MESSAGE = "Compte temporairement verrouillé. Réessayez dans 15 minutes."


def home_url_for(user):
    """Page d'accueil selon le rôle : médecin → tableau de bord, assistant → patients."""
    if user.role == user.Role.DOCTOR:
        return resolve_url("dashboard:index")
    return resolve_url("patients:list")


@sensitive_post_parameters("password")
@csrf_protect
@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirect(home_url_for(request.user))

    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.user)
        next_url = request.POST.get("next") or request.GET.get("next")
        if next_url and url_has_allowed_host_and_scheme(
            next_url, {request.get_host()}, request.is_secure()
        ):
            return redirect(next_url)
        return redirect(home_url_for(form.user))

    return render(
        request,
        "registration/login.html",
        {
            "form": form,
            "next": request.GET.get("next", ""),
            "locked": False,
            "expired": request.GET.get("expire") == "1",
        },
    )


def lockout(request, credentials=None, *args, **kwargs):
    """Réponse renvoyée par django-axes quand le compte est verrouillé."""
    form = LoginForm(request, initial={"username": (credentials or {}).get("username", "")})
    return render(
        request,
        "registration/login.html",
        {"form": form, "locked": True, "lockout_message": LOCKOUT_MESSAGE},
        status=429,
    )
@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")