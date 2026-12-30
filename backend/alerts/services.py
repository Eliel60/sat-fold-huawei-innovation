from django.db import transaction
from django.utils import timezone

from .models import Alert, AlertEvent


class TransitionError(ValueError):
    pass


def change_status(alert_id, to_status, user, note="", finding=""):
    """Change an alert's status and record who did it. Raises TransitionError if not allowed.
    `finding` (what the vet found) is required for, and kept only with, "the vet found an illness"."""
    with transaction.atomic():
        alert = Alert.objects.select_for_update().get(pk=alert_id)
        if to_status not in Alert.TRANSITIONS[alert.status]:
            raise TransitionError(
                f"Cannot go from '{alert.get_status_display()}' to '{to_status}'."
            )
        finding = " ".join((finding or "").split())[:200]
        if to_status == Alert.VET_FOUND and not finding:
            raise TransitionError("Write what the vet found.")
        AlertEvent.objects.create(
            alert=alert, from_status=alert.status, to_status=to_status, user=user, note=note[:500]
        )
        alert.status = to_status
        fields = ["status", "closed_at"]
        if to_status == Alert.VET_FOUND:
            alert.vet_finding = finding
            fields.append("vet_finding")
        if to_status not in Alert.OPEN_STATUSES:
            alert.closed_at = timezone.now()
        alert.save(update_fields=fields)
    return alert
