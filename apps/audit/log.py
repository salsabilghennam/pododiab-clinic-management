from .models import AuditLog


def _mask_ip(value: str) -> str:
    """Keep enough of the address for diagnostics, never the full client IP."""
    if not value:
        return ""
    if ":" in value:
        return ":".join(value.split(":")[:4]) + "::"
    parts = value.split(".")
    if len(parts) == 4:
        return ".".join(parts[:3] + ["0"])
    return ""


def record(request, action, summary, *, patient=None, entity=None, changes=None):
    """Ajoute une ligne au journal des accès pour l'utilisateur connecté."""
    user = request.user
    return AuditLog.objects.create(
        actor=user,
        actor_role=getattr(user, "role", ""),
        action=action,
        patient=patient,
        entity_type=entity._meta.model_name if entity is not None else "patient",
        entity_id=entity.pk if entity is not None else getattr(patient, "pk", None),
        summary=summary[:255],
        changes=changes,
        ip_masked=_mask_ip(request.META.get("REMOTE_ADDR", "")),
    )
