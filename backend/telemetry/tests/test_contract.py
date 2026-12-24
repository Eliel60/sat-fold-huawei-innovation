"""The simulator's messages must pass the backend's DATA_CONTRACT validation."""
from datetime import datetime, timedelta, timezone

import pytest

from herd.models import Collar
from simulator.generator import HerdGenerator
from simulator.herd import generate_herd
from telemetry.ingest import store_messages


@pytest.mark.django_db
def test_simulator_history_is_accepted():
    animals = generate_herd(3, seed=1)
    for a in animals:
        Collar.objects.create(device_id=a["device_id"])
    gen = HerdGenerator(animals, 46.0, 2.0, seed=1)
    end = datetime.now(timezone.utc) - timedelta(minutes=1)
    messages = [m for tick in gen.history(end, days=1) for m in tick]
    assert len(messages) == 3 * 145
    assert store_messages(messages).stored == len(messages)
