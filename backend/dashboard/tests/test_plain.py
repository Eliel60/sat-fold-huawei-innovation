"""Plain-word pages: the to-do list, button labels, help page, menu by role."""
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.utils import timezone

from alerts.models import Alert
from dashboard.plain import duration, reasons_sentence, todo_items


@pytest.fixture
def login(client, django_user_model, give_role):
    def _login(role):
        user = give_role(django_user_model.objects.create_user(f"u-{role}", password="pw-for-tests"), role)
        client.force_login(user)
        return user
    return _login


@pytest.fixture
def vet(client, django_user_model, give_role):
    """Not a vet any more: the farm manager (a staff account with the farmer role)."""
    user = django_user_model.objects.create_user("boss", password="pw-for-tests", is_staff=True)
    user = give_role(user, "farmer")
    client.force_login(user)
    return user


def make_alert(animal, status=Alert.NEW, reasons=("temperature high",)):
    now = timezone.now()
    return Alert.objects.create(animal=animal, status=status, opened_at=now - timedelta(minutes=40),
                                last_anomaly_at=now, anomaly_count=4, lat=46.0, lon=2.0,
                                score=0.8, reasons=list(reasons), simulated=True)


def test_reasons_become_a_sentence():
    assert reasons_sentence(["temperature high"]) == "Her temperature is higher than her normal."
    assert reasons_sentence(["activity low", "distance to herd high"]) == (
        "She is moving much less than usual and she is far from the rest of the herd.")
    assert reasons_sentence([]) == "Her measurements are unusual for her."


def test_reasons_keep_one_per_measurement_and_skip_quiet_ones():
    # collected over many readings: first value per measurement wins, "close to herd" is quiet
    assert reasons_sentence(["distance to herd high", "activity low", "activity high",
                             "distance to herd low"]) == (
        "She is far from the rest of the herd and she is moving much less than usual.")
    assert reasons_sentence(["temperature high", "distance to herd low"]) == (
        "Her temperature is higher than her normal.")
    assert reasons_sentence(["distance to herd low"]) == (
        "She is staying unusually close to the others.")  # the only reason: still said


def test_duration_in_short_words():
    now = timezone.now()
    assert duration(now - timedelta(minutes=5), now) == "5 min"
    assert duration(now - timedelta(minutes=130), now) == "2 h 10 min"
    assert duration(now - timedelta(days=3), now) == "3 days"


def test_todo_puts_urgent_first():
    animal = SimpleNamespace(tag="0001", name="", collar_problems=["offline"], last_ts=None, simulated=True)
    checking = SimpleNamespace(status="examining", animal=SimpleNamespace(tag="0002", name="Bella"),
                               reasons=[], opened_at=timezone.now(), simulated=True)
    new = SimpleNamespace(status="new", animal=SimpleNamespace(tag="0003", name=""),
                          reasons=["temperature high"], opened_at=timezone.now(), simulated=False)
    items = todo_items([checking, new], collar_issues=[animal])
    assert [i["level"] for i in items] == ["urgent", "check", "info"]
    assert items[0]["title"] == "Cow #0003: go and check her"
    assert items[1]["title"] == "Cow #0002 (Bella): being checked"
    assert "stopped sending" in items[2]["why"]


@pytest.mark.django_db
def test_farmer_sees_plain_buttons_and_short_menu(client, login, collar):
    login("farmer")
    make_alert(collar.animal)
    page = client.get("/m/").content.decode()  # the "What to do now" list
    assert "Cow #0007 (Daisy): go and check her" in page
    assert "Her temperature is higher than her normal." in page
    assert "I&#x27;m checking her" in page and "False alarm" in page  # the farmer closes alerts too
    assert 'href="/help/"' in page and 'href="/feedback/"' not in page  # no analysis pages


@pytest.mark.django_db
def test_vet_closing_buttons_ask_to_confirm(client, vet, collar):
    alert = make_alert(collar.animal, status=Alert.EXAMINING)
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert 'value="false_alarm"' in page and 'data-confirm="False alarm?' in page
    assert 'href="/feedback/"' in page  # staff see the analysis pages


@pytest.mark.django_db
def test_status_message_in_plain_words(client, vet, collar):
    alert = make_alert(collar.animal)
    resp = client.post(f"/alerts/{alert.id}/status/", {"status": "examining", "next": "/"}, follow=True)
    assert "Cow #0007: being checked." in resp.content.decode()


@pytest.mark.django_db
def test_help_page_and_vet_phone(client, vet, settings):
    settings.VET_PHONE = "+10000000001"
    page = client.get("/help/").content.decode()
    assert "An alert is not a diagnosis." in page and 'href="tel:+10000000001"' in page


@pytest.mark.django_db
def test_help_needs_login(client):
    assert client.get("/help/").status_code == 302
