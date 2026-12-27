import uuid
from datetime import datetime, timedelta, timezone

import pytest
from rest_framework.test import APIClient

from herd.models import Animal, Collar

INGEST_TOKEN = "test-ingest-token"
PUSH_TOKEN = "testpushtoken01"


@pytest.fixture(autouse=True)
def _project_settings(settings, tmp_path):
    settings.INGEST_TOKEN = INGEST_TOKEN
    settings.AI_MODEL_DIR = tmp_path / "models"  # empty: no model unless a test trains one
    settings.MEDIA_ROOT = tmp_path / "media"  # uploaded lab files never touch the real folder
    settings.LAB_MAX_UPLOAD_MB = 10
    settings.SCORING_BACKEND = "local"
    settings.NOTIFY_BACKEND = "console"
    settings.ALERT_CONSECUTIVE = 3
    settings.ALERT_SMS_RECIPIENTS = ["+10000000000"]
    settings.IOTDA_PUSH_TOKEN = PUSH_TOKEN
    settings.IOT_BACKEND = "huawei"
    settings.IOTDA_PUSH_MAX_SKEW_S = 300


@pytest.fixture
def collar(db):
    animal = Animal.objects.create(tag="0007", name="Daisy", simulated=True)
    return Collar.objects.create(device_id="COL-0007", animal=animal)


@pytest.fixture
def api():
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {INGEST_TOKEN}")
    return client


@pytest.fixture
def make_message():
    def _make(**overrides):
        msg = {
            "schema_version": 1,
            "message_id": str(uuid.uuid4()),
            "device_id": "COL-0007",
            "ts": (datetime.now(timezone.utc) - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lat": 46.01,
            "lon": 2.0,
            "temp_c": 38.6,
            "activity": 0.14,
            "heart_rate": 64,
            "battery_pct": 87,
            "simulated": True,
        }
        msg.update(overrides)
        return msg

    return _make


@pytest.fixture
def give_role(db):
    """give_role(user, "vet"): put a user in a role group (accounts/roles.py)."""
    from django.contrib.auth.models import Group

    from accounts.roles import create_groups

    def _give(user, role):
        create_groups()
        user.groups.add(Group.objects.get(name=role))
        return type(user).objects.get(pk=user.pk)  # fresh object: no cached permissions

    return _give
