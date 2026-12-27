"""Reception of the IoTDA HTTP(S) push (data forwarding rule)."""
import json
import time
import uuid

import pytest
from django.test import Client

from conftest import PUSH_TOKEN
from services.iot.huawei import compute_signature
from telemetry.models import Measurement

URL = "/api/iotda/push/"


def test_signature_matches_huawei_documentation_example():
    # Example from https://support.huaweicloud.com/intl/en-us/usermanual-iothub/iot_01_0001.html
    assert (
        compute_signature("aaaaaa", "1675654743514", "8b9b796d388d49bba43adaa53aaf5bc4")
        == "2ff821fb8a976ede7d06434395ec8c25e4100bff8b3d12d8099ef7e30b58bd4c"
    )


def notification(message, node_id="COL-0007", content_as_string=True):
    content = json.dumps(message) if content_as_string else message
    return {
        "resource": "device.message",
        "event": "report",
        "event_time": "20261224T093000Z",
        "request_id": str(uuid.uuid4()),
        "notify_data": {
            "header": {
                "app_id": "app",
                "device_id": f"prod123_{node_id}",
                "node_id": node_id,
                "product_id": "prod123",
                "gateway_id": f"prod123_{node_id}",
            },
            "body": {"topic": "$oc/devices/prod123_COL-0007/sys/messages/up", "content": content},
        },
    }


def push(body, token=PUSH_TOKEN, timestamp=None, nonce=None, signature=None):
    timestamp = str(int(time.time() * 1000)) if timestamp is None else timestamp
    nonce = uuid.uuid4().hex if nonce is None else nonce
    if signature is None:
        signature = compute_signature(token, timestamp, nonce)
    return Client().post(
        URL,
        data=json.dumps(body),
        content_type="application/json",
        HTTP_TIMESTAMP=timestamp,
        HTTP_NONCE=nonce,
        HTTP_SIGNATURE=signature,
    )


@pytest.mark.django_db
@pytest.mark.parametrize("as_string", [True, False])
def test_signed_push_is_stored(collar, make_message, as_string):
    resp = push(notification(make_message(), content_as_string=as_string))
    assert resp.status_code == 200
    assert resp.json() == {"stored": 1, "duplicates": 0}
    assert Measurement.objects.get().source == "iotda"


@pytest.mark.django_db
def test_same_push_twice_is_stored_once(collar, make_message):
    body = notification(make_message())
    assert push(body).status_code == 200
    resp = push(body)
    assert resp.status_code == 200
    assert resp.json() == {"stored": 0, "duplicates": 1}
    assert Measurement.objects.count() == 1


@pytest.mark.django_db
def test_wrong_token_rejected(collar, make_message):
    assert push(notification(make_message()), token="someothertoken").status_code == 401
    assert Measurement.objects.count() == 0


@pytest.mark.django_db
def test_missing_signature_rejected(collar, make_message):
    assert push(notification(make_message()), signature="").status_code == 401


@pytest.mark.django_db
def test_old_timestamp_rejected(collar, make_message):
    old = str(int(time.time() * 1000) - 3_600_000)
    assert push(notification(make_message()), timestamp=old).status_code == 401


@pytest.mark.django_db
def test_collar_cannot_send_for_another_collar(collar, make_message):
    resp = push(notification(make_message(device_id="COL-0007"), node_id="COL-0001"))
    assert resp.status_code == 400
    assert Measurement.objects.count() == 0


@pytest.mark.django_db
def test_other_notification_types_are_acknowledged_and_ignored(collar):
    body = {"resource": "device.status", "event": "update", "notify_data": {}}
    resp = push(body)
    assert resp.status_code == 200 and resp.json()["ignored"] == 1


@pytest.mark.django_db
def test_invalid_message_rejected(collar, make_message):
    assert push(notification(make_message(temp_c=99))).status_code == 400


@pytest.mark.django_db
def test_disabled_when_backend_is_local(settings, collar, make_message):
    settings.IOT_BACKEND = "local"
    assert push(notification(make_message())).status_code == 404


@pytest.mark.django_db
def test_server_without_token_refuses(settings, collar, make_message):
    settings.IOTDA_PUSH_TOKEN = ""
    assert push(notification(make_message())).status_code == 503


@pytest.mark.django_db
@pytest.mark.parametrize(
    "bad_notify_data",
    [["not-a-dict"], {"header": "not-a-dict", "body": {}}, {"header": {}, "body": 123}],
)
def test_malformed_notify_data_returns_400(collar, bad_notify_data):
    body = {"resource": "device.message", "event": "report", "notify_data": bad_notify_data}
    assert push(body).status_code == 400
