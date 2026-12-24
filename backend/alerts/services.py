from django.db import transaction
from django.utils import timezone

from .models import Alert, AlertEvent


class TransitionError(ValueError):
    pass


def change_status(alert_id, to_status, user, note=""):
    """Change an alert's status and record who did it. Raises TransitionError if not allowed."""
    with transaction.atomic():
        alert = Alert.objects.select_for_update().get(pk=alert_id)
        if to_status not in Alert.TRANSITIONS[alert.status]:
            raise TransitionError(
                f"Cannot go from '{alert.get_status_display()}' to '{to_status}'."
            )
        if to_status == Alert.LAB_CONFIRMED and not alert.has_positive_lab_result():
            raise TransitionError("Record a positive lab result before confirming by lab.")
        AlertEvent.objects.create(
            alert=alert, from_status=alert.status, to_status=to_status, user=user, note=note[:500]
        )
        alert.status = to_status
        if to_status not in Alert.OPEN_STATUSES:
            alert.closed_at = timezone.now()
        alert.save(update_fields=["status", "closed_at"])
    return alert
