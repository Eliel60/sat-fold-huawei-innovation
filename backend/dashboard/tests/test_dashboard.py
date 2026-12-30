import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from alerts.models import Alert
from herd.models import Animal, Collar
from telemetry.models import Measurement


@pytest.fixture
def vet(client, django_user_model, give_role):
    user = give_role(django_user_model.objects.create_user("vet", password="pw-for-tests"), "farmer")
    client.force_login(user)
    return user


def measure(collar, minutes_ago, **values):
    defaults = dict(lat=46.01, lon=2.0, temp_c=38.6, activity=0.14, heart_rate=64,
                    battery_pct=90, simulated=collar.animal.simulated)
    defaults.update(values)
    return Measurement.objects.create(
        message_id=uuid.uuid4(), collar=collar, animal=collar.animal,
        ts=timezone.now() - timedelta(minutes=minutes_ago), **defaults,
    )


def open_alert(animal):
    now = timezone.now()
    return Alert.objects.create(animal=animal, opened_at=now, last_anomaly_at=now,
                                lat=46.01, lon=2.0, simulated=animal.simulated)


@pytest.mark.django_db
def test_login_required(client):
    resp = client.get("/")
    assert resp.status_code == 302 and "/accounts/login/" in resp["Location"]
    assert client.get("/api/dashboard/animals/").status_code == 302


@pytest.mark.django_db
def test_dashboard_lists_animal_to_examine_with_simulated_marker(client, vet, collar):
    measure(collar, 10)
    open_alert(collar.animal)
    alert = collar.animal.alerts.get()
    home = client.get("/").content.decode()
    assert "What to do now" not in home and "My cows" in home    # the list lives on /m/ now
    assert f'href="/alerts/{alert.id}/">Needs a check' in home     # her row opens her alert
    assert "#0007" in home and "Daisy" in home and "SIMULATED" in home
    html = client.get("/m/").content.decode()
    assert "What to do now" in html and "go and check her" in html
    assert "I&#x27;m checking her" in html  # allowed next status button, plain words
    assert "diagnosis" in html  # disclaimer


@pytest.mark.django_db
def test_no_simulated_banner_for_real_data(client, vet):
    animal = Animal.objects.create(tag="0100", name="Real", simulated=False)
    measure(Collar.objects.create(device_id="COL-0100", animal=animal), 5, simulated=False)
    assert "banner-simulated" not in client.get("/").content.decode()


@pytest.mark.django_db
def test_api_animals_returns_latest_values(client, vet, collar):
    measure(collar, 30, temp_c=38.1)
    measure(collar, 5, temp_c=40.2, lat=46.02)
    open_alert(collar.animal)
    data = client.get("/api/dashboard/animals/").json()["animals"]
    assert len(data) == 1
    a = data[0]
    assert a["tag"] == "0007" and a["has_open_alert"] and a["simulated"]
    assert a["last"]["temp_c"] == 40.2 and a["last"]["lat"] == 46.02


@pytest.mark.django_db
def test_api_series_respects_period(client, vet, collar):
    measure(collar, 60)                 # 1 hour ago
    measure(collar, 60 * 24 * 2)        # 2 days ago
    assert len(client.get("/api/dashboard/animals/0007/series/?days=1").json()["points"]) == 1
    assert len(client.get("/api/dashboard/animals/0007/series/?days=3").json()["points"]) == 2
    assert client.get("/api/dashboard/animals/0007/series/?days=abc").json()["days"] == 3


@pytest.mark.django_db
def test_vet_changes_status_from_dashboard(client, vet, collar):
    alert = open_alert(collar.animal)
    resp = client.post(f"/alerts/{alert.id}/status/", {"status": "examining", "note": "checking", "next": "/"})
    assert resp.status_code == 302 and resp["Location"] == "/"
    alert.refresh_from_db()
    assert alert.status == "examining"
    assert alert.events.get().user == vet
    client.post(f"/alerts/{alert.id}/status/", {"status": "false_alarm"})
    alert.refresh_from_db()
    assert alert.status == "false_alarm"
    page = client.get("/").content.decode()
    assert f"/alerts/{alert.id}/status/" not in page  # closed: no longer in "What to do now"


@pytest.mark.django_db
def test_invalid_transition_shows_error(client, vet, collar):
    alert = open_alert(collar.animal)
    client.post(f"/alerts/{alert.id}/status/", {"status": "resolved"})
    resp = client.post(f"/alerts/{alert.id}/status/", {"status": "new"}, follow=True)
    assert "Cannot go from" in resp.content.decode()


@pytest.mark.django_db
def test_status_change_ignores_external_redirect(client, vet, collar):
    alert = open_alert(collar.animal)
    resp = client.post(f"/alerts/{alert.id}/status/", {"status": "examining", "next": "https://evil.example/"})
    assert resp["Location"] == "/"


@pytest.mark.django_db
def test_status_change_requires_post(client, vet, collar):
    alert = open_alert(collar.animal)
    assert client.get(f"/alerts/{alert.id}/status/").status_code == 405


@pytest.mark.django_db
def test_animal_page(client, vet, collar):
    measure(collar, 10)
    html = client.get("/animals/0007/").content.decode()
    assert "Body temperature" in html and "SIMULATED" in html
    assert client.get("/animals/9999/").status_code == 404
