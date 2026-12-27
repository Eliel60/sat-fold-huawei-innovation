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
from lab.models import LabSample
from telemetry.models import Measurement


@pytest.fixture
def user(client, django_user_model, give_role):
    u = give_role(django_user_model.objects.create_user("vet", password="pw-for-tests"), "vet")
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
    assert "check the collar" in page and "battery is low" in page and "stopped sending" in page
    data = client.get("/api/dashboard/animals/").json()
    problems = {a["tag"]: a["collar_problems"] for a in data["animals"]}
    assert problems == {"0007": ["battery low"], "0008": ["offline"]}


@pytest.mark.django_db
def test_feedback_counts_and_page(client, user, collar):
    a = collar.animal
    closed_alert(a, Alert.FALSE_ALARM, ["temperature high"])
    closed_alert(a, Alert.RESOLVED, ["activity low"])
    confirmed = closed_alert(a, Alert.LAB_CONFIRMED, ["temperature high", "heart rate high"])
    LabSample.objects.create(alert=confirmed, test="pcr", taken_at=timezone.now(), result="positive",
                             simulated=True)
    s = alert_feedback()
    assert (s["closed"], s["false_alarm"], s["resolved"], s["lab_confirmed"]) == (3, 1, 1, 1)
    temp = next(r for r in s["reasons"] if r["reason"] == "temperature high")
    assert temp["closed"] == 2 and temp["false_alarm"] == 1 and temp["lab_confirmed"] == 1
    assert s["lab_results"]["Positive"] == 1 and not s["enough_for_tuning"]
    page = client.get("/feedback/").content.decode()
    assert "AI feedback" in page and "at least" in page and "33 %" in page


@pytest.mark.django_db
def test_export_labels_csv(collar, tmp_path):
    closed_alert(collar.animal, Alert.FALSE_ALARM, ["temperature high"])
    out = tmp_path / "labels.csv"
    call_command("export_labels", "--out", str(out), stdout=io.StringIO())
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert len(rows) == 1 and rows[0]["outcome"] == "false_alarm" and rows[0]["simulated"] == "True"


@pytest.mark.django_db
def test_outbreak_api_outcomes(client, user, collar):
    a = collar.animal
    closed_alert(a, Alert.FALSE_ALARM, [])
    confirmed = closed_alert(a, Alert.LAB_CONFIRMED, [])
    t = timezone.now()
    open_alert = Alert.objects.create(animal=a, opened_at=t, last_anomaly_at=t, lat=46.0, lon=2.0,
                                      simulated=True)
    LabSample.objects.create(alert=open_alert, test="elisa", taken_at=t, result="positive", simulated=True)
    Pasture.objects.create(name="North", polygon=[[46, 2], [46, 2.01], [46.01, 2.01]])
    data = client.get("/api/dashboard/outbreak/?days=7").json()
    outcomes = {x["id"]: x["outcome"] for x in data["alerts"]}
    assert outcomes[confirmed.id] == "confirmed" and outcomes[open_alert.id] == "positive"
    assert "false_alarm" in outcomes.values() and data["pastures"][0]["name"] == "North"
    assert "Outbreak map" in client.get("/outbreak/?days=30").content.decode()


@pytest.mark.django_db
def test_mobile_page_and_pwa_files(client, user, collar):
    measure(collar, 5)
    page = client.get("/m/").content.decode()
    assert "What to do now" in page and "All is well" in page  # collar reporting, nothing to do
    manifest = client.get("/manifest.webmanifest")
    assert manifest["Content-Type"] == "application/manifest+json"
    assert manifest.json()["start_url"] == "/m/"
    sw = client.get("/sw.js")
    assert sw["Content-Type"].startswith("text/javascript") and b"lm-pages" in sw.content


@pytest.mark.django_db
def test_new_pages_need_login(client):
    for url in ("/m/", "/feedback/", "/outbreak/", "/api/dashboard/outbreak/"):
        assert client.get(url).status_code == 302


def test_login_page_renders_and_clears_offline_pages(client):
    resp = client.get("/accounts/login/")
    assert resp.status_code == 200
    assert b"lm-pages" in resp.content and b'rel="manifest"' in resp.content
