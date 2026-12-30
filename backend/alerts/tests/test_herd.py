from datetime import timedelta

import pytest
from django.utils import timezone

from alerts.herd import check_herd, close_herd_alert, notify_herd
from alerts.models import Alert, HerdAlert
from herd.models import Animal


def alert_for(tag, hours_ago=0, status=Alert.NEW):
    animal, _ = Animal.objects.get_or_create(tag=tag, defaults={"name": f"A{tag}", "simulated": True})
    t = timezone.now() - timedelta(hours=hours_ago)
    return Alert.objects.create(animal=animal, status=status, opened_at=t, last_anomaly_at=t,
                                simulated=True)


@pytest.mark.django_db
def test_two_animals_are_not_a_herd_warning():
    alert_for("0001")
    assert check_herd(alert_for("0002").pk) is None
    assert not HerdAlert.objects.exists()


@pytest.mark.django_db
def test_three_animals_within_window_open_one_warning_with_one_sms(capsys, django_capture_on_commit_callbacks):
    alert_for("0001", hours_ago=20)
    alert_for("0002", hours_ago=5)
    with django_capture_on_commit_callbacks(execute=True):
        herd = check_herd(alert_for("0003").pk)
    assert herd.animal_count == 3 and herd.simulated
    assert herd.sms_text.startswith("[SIMULATED] Herd warning: 3 animals abnormal within 24 h")
    assert len(herd.sms_text) <= 160 and "Not a diagnosis." in herd.sms_text
    herd.refresh_from_db()
    assert herd.sms_sent_at is not None
    assert notify_herd(herd.pk) is False  # sent once
    with django_capture_on_commit_callbacks(execute=True):
        again = check_herd(alert_for("0004").pk)  # joins the open warning, no new SMS
    assert again.pk == herd.pk and again.animal_count == 4
    assert capsys.readouterr().out.count("Herd warning") == 1


@pytest.mark.django_db
def test_old_alerts_and_false_alarms_do_not_count():
    alert_for("0001", hours_ago=30)                       # outside the 24 h window
    alert_for("0002", hours_ago=2, status=Alert.FALSE_ALARM)
    alert_for("0003", hours_ago=1)
    assert check_herd(alert_for("0004").pk) is None


@pytest.mark.django_db
def test_close_then_new_warning_possible(django_user_model):
    for tag in ("0001", "0002"):
        alert_for(tag)
    herd = check_herd(alert_for("0003").pk)
    vet = django_user_model.objects.create_user("vet", password="x")
    close_herd_alert(herd.pk, vet, "checked, isolated #0003")
    herd.refresh_from_db()
    assert herd.status == HerdAlert.CLOSED and herd.closed_by == vet
    assert check_herd(alert_for("0004").pk) is not None


@pytest.mark.django_db
def test_herd_warning_is_kept_and_each_cow_marked_on_home(client, django_user_model, give_role):
    # The To do list (with "Close herd warning") was removed on 2026-12-30: the herd warning is
    # sent by SMS and listed on the outbreak map; on Home each of the cows shows "Needs a check".
    for tag in ("0001", "0002", "0003"):
        a = alert_for(tag)
    herd = check_herd(a.pk)
    assert herd is not None and herd.animal_count == 3
    client.force_login(give_role(django_user_model.objects.create_user("v", password="x"), "farmer"))
    page = client.get("/").content.decode()
    assert page.count("Needs a check →") == 3


@pytest.mark.django_db
def test_herd_window_does_not_span_future_alerts():
    alert_for("0001", hours_ago=40)
    mid = alert_for("0002", hours_ago=20)
    alert_for("0003", hours_ago=0)
    assert check_herd(mid.pk) is None
