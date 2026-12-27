import pytest
from django.db import IntegrityError
from django.utils import timezone

from alerts.models import Alert
from alerts.rules import sms_text
from alerts.services import TransitionError, change_status


def make_alert(animal, status=Alert.NEW):
    now = timezone.now()
    return Alert.objects.create(
        animal=animal, status=status, opened_at=now, last_anomaly_at=now, simulated=True
    )


@pytest.mark.django_db
def test_status_change_is_recorded(collar, django_user_model):
    vet = django_user_model.objects.create_user("vet", password="x")
    alert = make_alert(collar.animal)
    change_status(alert.id, Alert.EXAMINING, vet, "on my way")
    alert = change_status(alert.id, Alert.RESOLVED, vet)
    assert alert.status == Alert.RESOLVED and alert.closed_at is not None
    events = list(alert.events.values_list("from_status", "to_status", "user__username", "note"))
    assert events == [("new", "examining", "vet", "on my way"), ("examining", "resolved", "vet", "")]


@pytest.mark.django_db
def test_closed_alert_cannot_reopen(collar):
    alert = make_alert(collar.animal, Alert.FALSE_ALARM)
    with pytest.raises(TransitionError):
        change_status(alert.id, Alert.EXAMINING, None)


@pytest.mark.django_db
def test_one_open_alert_per_animal(collar):
    make_alert(collar.animal)
    with pytest.raises(IntegrityError):
        make_alert(collar.animal, Alert.EXAMINING)


@pytest.mark.django_db
def test_new_alert_allowed_after_closing(collar):
    make_alert(collar.animal, Alert.RESOLVED)
    assert make_alert(collar.animal).is_open


@pytest.mark.django_db
def test_sms_text_without_animal_name(collar):
    collar.animal.name = ""
    collar.animal.save(update_fields=["name"])
    alert = make_alert(collar.animal)
    text = sms_text(alert)
    assert "()" not in text and "animal #0007 anomaly" in text
