"""Home "My cows": one row per cow, the name the farmer writes, the treatment records."""
import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from alerts.models import Alert
from herd.models import Treatment
from telemetry.models import Measurement


@pytest.fixture
def farmer(client, django_user_model, give_role):
    user = give_role(django_user_model.objects.create_user("farmer1", password="pw-for-tests"), "farmer")
    client.force_login(user)
    return user


@pytest.fixture
def reading(collar):
    return Measurement.objects.create(message_id=uuid.uuid4(), animal=collar.animal, collar=collar, ts=timezone.now(), lat=-1.95,
                                      lon=30.06, temp_c=40.1, activity=0.04, heart_rate=88,
                                      battery_pct=80, simulated=True)


def test_home_shows_one_row_per_cow_with_the_four_boxes(client, farmer, collar, reading):
    now = timezone.now()
    Alert.objects.create(animal=collar.animal, opened_at=now, last_anomaly_at=now, simulated=True,
                         reasons=["temperature high", "activity low"])
    page = client.get("/").content.decode()
    assert 'id="cow-0007"' in page and "Daisy" in page
    assert "40.1 °C" in page and "88 bpm" in page and "0.04 g" in page
    assert 'href="/map/?cow=0007"' in page                                # "Where is she?" -> map page
    assert 'id="map"' not in page                                         # no map on Home
    assert page.count("Higher than her normal") == 1 and "Lower than her normal" in page
    assert "Treated before: no" in page and "Give her a name" not in page   # she has a name


def test_no_position_no_map_button(client, farmer, collar):
    page = client.get("/").content.decode()
    assert "No position yet" in page and 'href="/map/?cow=0007"' not in page


def test_farmer_names_a_cow(client, farmer, collar):
    resp = client.post("/animals/0007/name/", {"name": "Rosa", "next": "/#cow-0007"})
    assert resp.status_code == 302 and resp["Location"] == "/#cow-0007"
    collar.animal.refresh_from_db()
    assert collar.animal.name == "Rosa"
    assert client.post("/animals/0007/name/", {"name": "x" * 65}).status_code == 302
    collar.animal.refresh_from_db()
    assert collar.animal.name == "Rosa"                                    # too long: refused


def test_farmer_writes_down_a_treatment_and_sees_it(client, farmer, collar):
    today = timezone.localdate()
    client.post("/animals/0007/treatments/", {"given_on": today.isoformat(), "illness": "foot rot",
                                              "treatment": "Oxytetracycline spray, 3 days",
                                              "vet_name": "Dr Uwase", "next": "/"})
    t = Treatment.objects.get()
    assert (t.animal, t.recorded_by, t.illness) == (collar.animal, farmer, "foot rot")
    page = client.get("/").content.decode()
    assert "Treated before: yes" in page and "Oxytetracycline spray, 3 days" in page and "Dr Uwase" in page
    assert "Oxytetracycline" in client.get("/animals/0007/").content.decode()   # her page too
    # a day in the future is refused
    client.post("/animals/0007/treatments/", {"given_on": (today + timedelta(days=2)).isoformat(),
                                              "illness": "x", "treatment": "y"})
    assert Treatment.objects.count() == 1


def test_vet_came_form_keeps_the_treatment(client, farmer, collar):
    now = timezone.now()
    alert = Alert.objects.create(animal=collar.animal, status=Alert.EXAMINING, opened_at=now,
                                 last_anomaly_at=now, simulated=True)
    client.post(f"/alerts/{alert.id}/status/", {"status": "vet_found", "finding": "mastitis",
                                                "treatment": "Intramammary antibiotic, 4 days"})
    t = Treatment.objects.get()
    assert (t.alert, t.illness) == (alert, "mastitis")
    page = client.get("/").content.decode()
    assert page.count("She had:</strong> mastitis") == 1                   # shown once, not twice


def test_vet_finding_without_treatment_is_still_in_her_records(client, farmer, collar):
    now = timezone.now()
    alert = Alert.objects.create(animal=collar.animal, status=Alert.EXAMINING, opened_at=now,
                                 last_anomaly_at=now, simulated=True)
    client.post(f"/alerts/{alert.id}/status/", {"status": "vet_found", "finding": "BVD"})
    page = client.get("/").content.decode()
    assert "She had:</strong> BVD" in page and "No treatment written down" in page


def test_without_the_role_no_forms_and_posts_refused(client, django_user_model, collar):
    client.force_login(django_user_model.objects.create_user("visitor", password="pw-for-tests"))
    page = client.get("/").content.decode()
    assert "Write down a treatment" not in page and "name-form" not in page
    client.post("/animals/0007/name/", {"name": "Hacked"})
    client.post("/animals/0007/treatments/", {"given_on": "2026-12-01", "illness": "x", "treatment": "y"})
    collar.animal.refresh_from_db()
    assert collar.animal.name == "Daisy" and not Treatment.objects.exists()


def test_map_page_centres_on_the_cow_asked(client, farmer, collar, reading):
    assert client.get("/map/").status_code == 200
    page = client.get("/map/?cow=0007").content.decode()
    assert 'id="map"' in page and 'data-cow="0007"' in page and 'href="/#cow-0007"' in page
    assert 'data-cow=' not in client.get("/map/?cow=nobody").content.decode()   # unknown tag ignored
    client.logout()
    assert client.get("/map/").status_code == 302
