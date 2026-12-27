"""Huawei Cloud IoTDA: reception of the HTTP(S) push sent by a data forwarding rule.

Sources (official Huawei Cloud documentation, read 2026-12-24):
- Push signature ("Token-based IoT Platform Authentication for HTTP/HTTPS Subscription/Push"):
  https://support.huaweicloud.com/intl/en-us/usermanual-iothub/iot_01_0001.html
  IoTDA adds the headers `timestamp`, `nonce` and `signature`.
  signature = lowercase hex SHA-256 of the concatenation (no separator) of
  token, timestamp and nonce, sorted alphabetically; empty values are skipped.
- Rule action fields (signature_enable, token):
  https://support.huaweicloud.com/intl/en-us/api-iothub/iot_06_v5_01303.html
- Device message notification body (resource "device.message", event "report",
  notify_data.header / notify_data.body.content):
  https://support.huaweicloud.com/intl/en-us/api-iothub/iot_06_v5_01205.html
"""
import hashlib
import hmac
import json
import logging
import time

logger = logging.getLogger("services.iot.huawei")


class PushRejected(Exception):
    """The push is not authentic or not usable. `status` is the HTTP status to return."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def compute_signature(token, timestamp, nonce):
    parts = sorted(p for p in (token, timestamp, nonce) if p)
    return hashlib.sha256("".join(parts).encode("utf-8")).hexdigest()


def verify_signature(headers, token, max_skew_s=300, now_ms=None):
    """Check the `signature` header of an IoTDA push. Raises PushRejected(401)."""
    if not token:
        raise PushRejected("IOTDA_PUSH_TOKEN is not configured on the server.", status=503)
    timestamp = headers.get("timestamp", "")
    nonce = headers.get("nonce", "")
    signature = headers.get("signature", "")
    if not signature:
        raise PushRejected("Missing signature header.", status=401)
    expected = compute_signature(token, timestamp, nonce)
    if not hmac.compare_digest(signature.lower(), expected):
        raise PushRejected("Invalid signature.", status=401)
    if max_skew_s:
        try:
            ts_ms = int(timestamp)
        except ValueError:
            raise PushRejected("Missing or invalid timestamp header.", status=401)
        now_ms = int(time.time() * 1000) if now_ms is None else now_ms
        if abs(now_ms - ts_ms) > max_skew_s * 1000:
            raise PushRejected("Timestamp outside the allowed window.", status=401)


def message_from_notification(notification):
    """Extract the DATA_CONTRACT message from an IoTDA device.message notification.

    Returns None for notification types this backend does not use (they are acknowledged
    and ignored, so that IoTDA does not retry or block-list the URL).
    """
    if not isinstance(notification, dict):
        raise PushRejected("Notification body must be a JSON object.")
    resource, event = notification.get("resource"), notification.get("event")
    if (resource, event) != ("device.message", "report"):
        logger.warning("Ignoring IoTDA notification resource=%s event=%s", resource, event)
        return None

    notify_data = notification.get("notify_data")
    if notify_data is None:
        notify_data = {}
    if not isinstance(notify_data, dict):
        raise PushRejected("notify_data must be a JSON object.")
    header = notify_data.get("header")
    if header is None:
        header = {}
    if not isinstance(header, dict):
        raise PushRejected("notify_data.header must be a JSON object.")
    body = notify_data.get("body")
    if body is None:
        body = {}
    if not isinstance(body, dict):
        raise PushRejected("notify_data.body must be a JSON object.")
    content = body.get("content")
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except json.JSONDecodeError:
            raise PushRejected("Message content is not JSON.")
    if not isinstance(content, dict):
        raise PushRejected("Message content must be a DATA_CONTRACT message object.")

    # IoTDA has authenticated the device: its node_id (set to the collar id when the device
    # was registered) must match the collar id inside the message, so that one collar
    # cannot send data in the name of another.
    node_id = header.get("node_id")
    if not node_id or content.get("device_id") != node_id:
        raise PushRejected(
            f"device_id in content ({content.get('device_id')!r}) does not match "
            f"IoTDA node_id ({node_id!r})."
        )
    return content
