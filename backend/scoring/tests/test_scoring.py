"""Scoring and alert rule, end to end through the ingestion API (DATA_CONTRACT §4-§6).

All data are simulated (marked simulated=True). No performance figure is claimed here: these
tests check behaviour (one alert, one SMS, no alert for a single peak), not accuracy.
"""
import uuid
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest
from django.core.management import CommandError, call_command

from ai.registry import new_model, save_as_latest
from alerts.models import Alert, AlertEvent, Notification
from alerts.rules import sms_text
from herd.models import Animal, Collar
from scoring.models import Score
from simulator.generator import HerdGenerator
from simulator.herd import generate_herd
from telemetry.models import Measurement

HERD = generate_herd(size=8)
TAG = {a["device_id"]: a["tag"] for a in HERD}
# Yesterday at 00:00 UTC: recent (train_model reads the last 8 days) and always the same hour.
# The simulated herd has a daily rhythm, so "now minus 4 h" made the result depend on the hour
# the tests ran (a normal animal sometimes reached the alert rule).
END = (datetime.now(timezone.utc) - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
HISTORY_DAYS = 7
STEP = timedelta(minutes=10)


def history_generator():
    g = HerdGenerator(HERD, 46.0, 2.0, seed=5)
    ticks = list(g.history(END, days=HISTORY_DAYS))
    return g, [m for t in ticks for m in t]


@pytest.fixture(scope="session")
def trained_dir(tmp_path_factory):
    """A model trained once on the simulated history (same data the tests put in the DB)."""
    _g, history = history_generator()
    df = pd.DataFrame([{"animal": TAG[m["device_id"]], **m} for m in history])
    model = new_model("iforest")
    model.fit(df, threshold_quantile=0.995)
    directory = tmp_path_factory.mktemp("models")
    save_as_latest(model, directory)
    return directory


class Farm:
    def __init__(self, api):
        self.api = api
        self.gen, self.history = history_generator()
        self.ts = END

    def load_history(self):
        collars = {c.device_id: c for c in Collar.objects.select_related("animal")}
        Measurement.objects.bulk_create([
            Measurement(message_id=m["message_id"], collar=collars[m["device_id"]],
                        animal=collars[m["device_id"]].animal, ts=m["ts"], lat=m["lat"],
                        lon=m["lon"], temp_c=m["temp_c"], activity=m["activity"],
                        heart_rate=m["heart_rate"], battery_pct=m["battery_pct"], simulated=True)
            for m in self.history
        ], batch_size=2000)

    def tick(self, anomalies=None):
        self.ts += STEP
        messages = self.gen.tick(self.ts, anomalies or {})
        resp = self.api.post("/api/telemetry/", messages, format="json")
        assert resp.status_code == 201, resp.content
        return messages


@pytest.fixture
def farm(db, api):
    for a in HERD:
        animal = Animal.objects.create(tag=a["tag"], name=a["name"], simulated=True)
        Collar.objects.create(device_id=a["device_id"], animal=animal)
    f = Farm(api)
    f.load_history()
    return f


@pytest.fixture
def model_ready(farm, settings, trained_dir):
    settings.AI_MODEL_DIR = trained_dir
    return farm


def alerts_for(tag):
    return Alert.objects.filter(animal__tag=tag)


def test_without_model_measurements_are_stored_but_not_scored(farm):
    farm.tick({"0007": "fever"})
    assert Measurement.objects.filter(ts=farm.ts).count() == len(HERD)
    assert Score.objects.count() == 0
    assert Alert.objects.count() == 0


def test_end_to_end_fever_creates_one_alert_and_one_sms(
    give_role,
        model_ready, client, django_user_model, capsys, django_capture_on_commit_callbacks):
    farm = model_ready
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(3):
            farm.tick()
        for _ in range(8):
            farm.tick({"0007": "fever"})

    # Every new measurement was scored (history is not: it is the training period).
    assert Score.objects.count() == 11 * len(HERD)
    alert = alerts_for("0007").get()  # exactly ONE alert
    assert alert.status == Alert.NEW and alert.simulated
    assert alert.anomaly_count >= 3
    assert "temperature high" in alert.reasons
    assert Alert.objects.exclude(animal__tag="0007").count() == 0

    note = Notification.objects.get()  # exactly ONE SMS
    assert note.sent_at is not None and note.backend == "console"
    out = capsys.readouterr().out
    assert out.count("[SMS -> +10000000000]") == 1
    assert f"[SIMULATED] Livestock alert: animal #0007 ({alert.animal.name}) anomaly at " in out
    assert f"{alert.lat:.5f},{alert.lon:.5f}" in out and "Not a diagnosis." in out

    # The vet sees it on the dashboard and changes its status.
    vet = give_role(django_user_model.objects.create_user("vet", password="pw-for-tests"), "farmer")
    client.force_login(vet)
    assert "#0007" in client.get("/").content.decode()
    page = client.get(f"/alerts/{alert.id}/").content.decode()
    assert "temperature is higher than her normal" in page
    client.post(f"/alerts/{alert.id}/status/", {"status": "examining", "note": "on my way"})
    alert.refresh_from_db()
    assert alert.status == Alert.EXAMINING
    assert AlertEvent.objects.get(alert=alert).user == vet


def test_single_peak_creates_no_alert(model_ready, django_capture_on_commit_callbacks):
    farm = model_ready
    with django_capture_on_commit_callbacks(execute=True):
        farm.tick()
        farm.tick({"0007": "spike"})  # one abnormal reading (+3 degC)
        for _ in range(4):
            farm.tick()
    assert Alert.objects.count() == 0
    assert Notification.objects.count() == 0


def test_duplicate_message_is_stored_and_scored_once(model_ready, api):
    farm = model_ready
    messages = farm.tick()
    resp = api.post("/api/telemetry/", messages[:1], format="json")
    assert resp.status_code == 200 and resp.json() == {"stored": 0, "duplicates": 1}
    mid = messages[0]["message_id"]
    assert Measurement.objects.filter(message_id=mid).count() == 1
    assert Score.objects.filter(measurement__message_id=mid).count() == 1


def test_measurements_of_the_training_period_are_not_scored(model_ready, api):
    old = dict(model_ready.history[-1], message_id=str(uuid.uuid4()))
    old["ts"] = (END - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    api.post("/api/telemetry/", [old], format="json")
    assert Score.objects.count() == 0


def test_open_alert_is_updated_and_new_alert_only_after_closing(
        model_ready, django_capture_on_commit_callbacks):
    farm = model_ready
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(6):
            farm.tick({"0007": "fever"})
        first = alerts_for("0007").get()
        count = first.anomaly_count
        farm.tick({"0007": "fever"})
        first.refresh_from_db()
        assert first.anomaly_count == count + 1 and alerts_for("0007").count() == 1

        from alerts.services import change_status
        change_status(first.id, Alert.RESOLVED, user=None, note="treated")
        for _ in range(3):  # the anomaly goes on: a new sequence of 3 opens a new alert
            farm.tick({"0007": "fever"})
    assert alerts_for("0007").count() == 2
    assert alerts_for("0007").filter(status=Alert.NEW).count() == 1
    assert Notification.objects.count() == 2  # one SMS per alert


def test_scoring_error_never_loses_a_measurement(model_ready, monkeypatch):
    import scoring.pipeline

    def boom(ids):
        raise RuntimeError("scoring down")

    monkeypatch.setattr(scoring.pipeline, "score_measurements", boom)
    model_ready.tick()
    assert Measurement.objects.filter(ts=model_ready.ts).count() == len(HERD)


def test_sms_text_format_and_length(db):
    animal = Animal.objects.create(tag="0007", name="Daisy", simulated=True)
    alert = Alert(animal=animal, lat=46.012345, lon=2.003456, simulated=True)
    assert sms_text(alert) == ("[SIMULATED] Livestock alert: animal #0007 (Daisy) anomaly at "
                               "46.01235,2.00346. Please examine. Not a diagnosis.")
    animal.name = "N" * 120
    assert len(sms_text(alert)) <= 160 and "N" * 10 not in sms_text(alert)
    alert.simulated = False
    assert not sms_text(alert).startswith("[SIMULATED]")


def test_train_model_command(farm, settings, tmp_path):
    settings.AI_MODEL_DIR = tmp_path / "trained"
    call_command("train_model", days=HISTORY_DAYS + 1)
    assert (settings.AI_MODEL_DIR / "LATEST").exists()
    farm.tick()
    assert Score.objects.count() == len(HERD)


def test_train_model_without_data(db, settings, tmp_path):
    settings.AI_MODEL_DIR = tmp_path / "empty"
    with pytest.raises(CommandError, match="No measurement"):
        call_command("train_model")


def test_huawei_backends_are_not_implemented(settings):
    from services.notify import get_backend as notify_backend
    from services.scoring import get_backend as scoring_backend

    settings.SCORING_BACKEND = settings.NOTIFY_BACKEND = "huawei"
    with pytest.raises(NotImplementedError, match="ModelArts"):
        scoring_backend().model()
    with pytest.raises(NotImplementedError, match="SMN"):
        notify_backend().send_sms(["+1"], "x")
