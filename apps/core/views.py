from django.shortcuts import render


def permission_denied(request, exception=None):
    """Neutral 403 page (S2-04b).

    We do NOT pass `exception` to the template: whatever message it carries
    must never reach the screen.
    """
    return render(request, "errors/403.html", status=403)

