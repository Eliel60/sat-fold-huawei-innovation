import csv
import io
import uuid
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from alerts.models import Alert
from dashboard.feedback import alert_feedback
from geofence.models import Pasture
from herd.models import Animal, Collar
from telemetry.models import Measurement


@pytest.fixture
def user(client, django_user_model, give_role):
    u = django_user_model.objects.create_user("boss", password="pw-for-tests", is_staff=True)
    u = give_role(u, "farmer")
    client.force_login(u)
    return u


def measure(collar, minutes_ago, battery=80):
    return Measurement.objects.create(
        message_id=uuid.uuid4(), collar=collar, animal=collar.animal,
        ts=timezone.now() - timedelta(minutes=minutes_ago), lat=46.0, lon=2.0, temp_c=38.5,
        activity=0.1, heart_rate=60, battery_pct=battery, simulated=True)


def closed_alert(animal, status, reasons, lat=46.0):
    t = timezone.now() - timedelta(days=1)
    return Alert.objects.create(animal=animal, status=status, opened_at=t, last_anomaly_at=t,
                                closed_at=t, reasons=reasons, lat=lat, lon=2.0, simulated=True)


@pytest.mark.django_db
def test_collar_status_offline_and_battery_low(client, user, collar):
    other = Collar.objects.create(device_id="COL-0008",
                                  animal=Animal.objects.create(tag="0008", name="Rosa", simulated=True))
    measure(collar, 5, battery=12)      # online, battery low
    measure(other, 90)                  # offline (> 30 min)
    page = client.get("/").content.decode()
    assert "battery low" in page and "offline" in page               # next to her name on Home
    data = client.get("/api/dashboard/animals/").json()
    problems = {a["tag"]: a["collar_problems"] for a in data["animals"]}
    assert problems == {"0007": ["battery low"], "0008": ["offline"]}


@pytest.mark.django_db
def test_feedback_counts_and_page(client, user, collar):
    a = collar.animal
    closed_alert(a, Alert.FALSE_ALARM, ["temperature high"])
    closed_alert(a, Alert.RESOLVED, ["activity low"])
    closed_alert(a, Alert.VET_FOUND, ["temperature high", "heart rate high"])
    s = alert_feedback()
    assert (s["closed"], s["false_alarm"], s["resolved"], s["vet_found"]) == (3, 1, 1, 1)
    temp = next(r for r in s["reasons"] if r["reason"] == "temperature high")
    assert temp["closed"] == 2 and temp["false_alarm"] == 1 and temp["vet_found"] == 1
    assert not s["enough_for_tuning"]
    page = client.get("/feedback/").content.decode()
    assert "AI feedback" in page and "30 needed to judge the threshold" in page and "33 %" in page
    assert "share-seg seg-false_alarm" in page and "Fine now" in page   # outcome share bar


@pytest.mark.django_db
def test_export_labels_csv(collar, tmp_path):
    closed_alert(collar.animal, Alert.FALSE_ALARM, ["temperature high"])
    out = tmp_path / "labels.csv"
    call_command("export_labels", "--out", str(out), stdout=io.StringIO())
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert len(rows) == 1 and rows[0]["outcome"] == "false_alarm" and rows[0]["simulated"] == "True"
    assert "vet_finding" in rows[0] and "lab_results" not in rows[0]


@pytest.mark.django_db
def test_outbreak_api_outcomes(client, user, collar):
    a = collar.animal
    closed_alert(a, Alert.FALSE_ALARM, [])
    confirmed = closed_alert(a, Alert.VET_FOUND, [])
    t = timezone.now()
    open_alert = Alert.objects.create(animal=a, opened_at=t, last_anomaly_at=t, lat=46.0, lon=2.0,
                                      simulated=True)
    Pasture.objects.create(name="North", polygon=[[46, 2], [46, 2.01], [46.01, 2.01]])
    data = client.get("/api/dashboard/outbreak/?days=7").json()
    outcomes = {x["id"]: x["outcome"] for x in data["alerts"]}
    assert outcomes[confirmed.id] == "confirmed" and outcomes[open_alert.id] == "open"
    assert "false_alarm" in outcomes.values() and data["pastures"][0]["name"] == "North"
    assert "Outbreak map" in client.get("/outbreak/?days=30").content.decode()


@pytest.mark.django_db
def test_old_to_do_page_goes_home_and_pwa_files(client, user, collar):
    measure(collar, 5)
    resp = client.get("/m/")                      # removed page: an installed app still opens
    assert resp.status_code == 302 and resp["Location"] == "/"
    page = client.get("/").content.decode()
    assert "What to do now" not in page and 'href="/m/"' not in page
    manifest = client.get("/manifest.webmanifest")
    assert manifest["Content-Type"] == "application/manifest+json"
    assert manifest.json()["start_url"] == "/"
    sw = client.get("/sw.js")
    assert sw["Content-Type"].startswith("text/javascript") and b"lm-pages-v3" in sw.content


@pytest.mark.django_db
def test_new_pages_need_login(client):
    for url in ("/m/", "/feedback/", "/outbreak/", "/api/dashboard/outbreak/"):
        assert client.get(url).status_code == 302


def test_login_page_renders_and_clears_offline_pages(client):
    resp = client.get("/accounts/login/")
    assert resp.status_code == 200
    assert b"lm-pages" in resp.content and b'rel="manifest"' in resp.content
