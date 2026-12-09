from .models import AuditLog


def record(request, action, summary, *, patient=None, entity=None):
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
    )
