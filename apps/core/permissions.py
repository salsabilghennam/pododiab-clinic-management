from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def doctor_required(view):
    """Only the doctor may open this view. Everybody else gets a 403.

    The check runs BEFORE the view body, so nothing is read from the database
    for an assistant: the 403 page can never reveal that a patient exists.
    Not logged in -> redirect to the login page.
    """

    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_doctor:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper
