import json

import pytest
from rest_framework.test import APIClient

from telemetry.models import Measurement
from telemetry.serializers import MeasurementMessageSerializer

URL = "/api/telemetry/"


@pytest.mark.django_db
def test_new_message_is_stored(api, collar, make_message):
    resp = api.post(URL, make_message(), format="json")
    assert resp.status_code == 201
    assert resp.json() == {"stored": 1, "duplicates": 0}
    m = Measurement.objects.get()
    assert m.animal.tag == "0007" and m.simulated is True and m.source == "http"


@pytest.mark.django_db
def test_same_message_twice_is_stored_once(api, collar, make_message):
    msg = make_message()
    first = api.post(URL, msg, format="json")
    second = api.post(URL, msg, format="json")
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json() == {"stored": 0, "duplicates": 1}
    assert Measurement.objects.count() == 1


@pytest.mark.django_db
def test_duplicate_inside_one_batch_is_stored_once(api, collar, make_message):
    msg = make_message()
    resp = api.post(URL, [msg, make_message(), msg], format="json")
    assert resp.json() == {"stored": 2, "duplicates": 1}
    assert Measurement.objects.count() == 2


@pytest.mark.django_db
def test_invalid_message_in_batch_stores_nothing(api, collar, make_message):
    resp = api.post(URL, [make_message(), make_message(temp_c=60.0)], format="json")
    assert resp.status_code == 400
    assert Measurement.objects.count() == 0


@pytest.mark.django_db
def test_missing_sensor_is_null(api, collar, make_message):
    resp = api.post(URL, make_message(heart_rate=None, lat=None, lon=None), format="json")
    assert resp.status_code == 201
    assert Measurement.objects.get().heart_rate is None


@pytest.mark.django_db
def test_unknown_device_rejected(api, collar, make_message):
    resp = api.post(URL, make_message(device_id="COL-9999"), format="json")
    assert resp.status_code == 400


@pytest.mark.django_db
def test_wrong_token_rejected(collar, make_message):
    client = APIClient()
    assert client.post(URL, make_message(), format="json").status_code == 401
    client.credentials(HTTP_AUTHORIZATION="Token wrong")
    assert client.post(URL, make_message(), format="json").status_code == 401
    assert Measurement.objects.count() == 0


@pytest.mark.django_db
def test_non_finite_float_rejected(api, collar, make_message):
    raw = json.dumps(make_message(temp_c=float("nan")), allow_nan=True)
    resp = api.post(URL, data=raw, content_type="application/json")
    assert resp.status_code == 400
    assert not MeasurementMessageSerializer(data=make_message(temp_c=float("nan"))).is_valid()
    assert Measurement.objects.count() == 0


@pytest.mark.django_db
def test_register_animal_is_idempotent(api):
    body = {"tag": "0003", "name": "Rosa", "device_id": "COL-0003", "simulated": True}
    assert api.post("/api/herd/animals/", body, format="json").status_code == 201
    assert api.post("/api/herd/animals/", body, format="json").status_code == 200
