from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def doctor_required(view):
    """Vue réservée au médecin : connexion obligatoire, puis 403 pour les autres rôles."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_doctor:
            raise PermissionDenied("Réservé au médecin.")
        return view(request, *args, **kwargs)

    return login_required(wrapper)
