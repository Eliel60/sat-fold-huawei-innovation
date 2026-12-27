"""MQTT over TLS (MQTTS) connection of a simulated collar to Huawei Cloud IoTDA.

Sources (official Huawei Cloud documentation, read 2026-12-24):
- Secret authentication (ClientId, Username, Password, ports):
  https://support.huaweicloud.com/intl/en-us/devg-iothub/iot_02_0203.html
  ClientId = <device_id>_0_0_<timestamp>, timestamp = UTC YYYYMMDDHH,
  "0" = device id type, "0" = signature type without timestamp verification.
  Username = device_id. Password = HMAC-SHA256 of the device secret with the timestamp
  as the key, hex encoded. MQTTS port 8883.
- Java demo (confirms key = timestamp, message = secret):
  https://support.huaweicloud.com/intl/en-us/devg-iothub/iot_02_2128.html
- Device message topic $oc/devices/{device_id}/sys/messages/up (Topics):
  https://support.huaweicloud.com/intl/en-us/api-iothub/iot_06_v5_3004.html
- Device CA certificate (GlobalSign Root R3 for the regions listed on the page):
  https://support.huaweicloud.com/intl/en-us/devg-iothub/iot_02_1004.html
"""
import hashlib
import hmac
import json
import ssl
import threading
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

KEEPALIVE_S = 120  # documented range 30-1200 s, 120 recommended


def utc_timestamp(now=None):
    dt = now or datetime.now(timezone.utc)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y%m%d%H")


def client_id(device_id, timestamp):
    return f"{device_id}_0_0_{timestamp}"


def password(secret, timestamp):
    return hmac.new(timestamp.encode(), secret.encode(), hashlib.sha256).hexdigest()


def messages_up_topic(device_id):
    return f"$oc/devices/{device_id}/sys/messages/up"


class IotdaConnectionError(RuntimeError):
    pass


class IotdaDevice:
    """One MQTTS connection = one IoTDA device (one collar)."""

    def __init__(self, host, port, device_id, secret, ca_cert):
        self.host, self.port, self.device_id = host, port, device_id
        ts = utc_timestamp()
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id(device_id, ts),
            protocol=mqtt.MQTTv311,
        )
        self.client.username_pw_set(device_id, password(secret, ts))
        self.client.tls_set(ca_certs=str(ca_cert), cert_reqs=ssl.CERT_REQUIRED,
                            tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self._connected = threading.Event()
        self._reason = None
        self.client.on_connect = self._on_connect

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self._reason = reason_code
        self._connected.set()

    def connect(self, timeout=15):
        try:
            self.client.connect(self.host, self.port, keepalive=KEEPALIVE_S)
        except ssl.SSLCertVerificationError as exc:
            raise IotdaConnectionError(
                f"TLS certificate check failed for {self.host}: {exc}. "
                "Check IOTDA_CA_CERT matches your region (see simulator/README.md)."
            ) from exc
        except OSError as exc:
            raise IotdaConnectionError(f"Cannot reach {self.host}:{self.port}: {exc}") from exc
        self.client.loop_start()
        if not self._connected.wait(timeout) or self._reason is None or self._reason.is_failure:
            self.client.disconnect()
            self.client.loop_stop()
            reason = self._reason or "no CONNACK (timeout)"
            raise IotdaConnectionError(
                f"IoTDA refused {self.device_id}: {reason}. Check the device id and the "
                "device secret in .env."
            )

    def publish(self, message, timeout=10):
        info = self.client.publish(messages_up_topic(self.device_id), json.dumps(message), qos=1)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise IotdaConnectionError(f"Publish failed for {self.device_id} (rc={info.rc})")
        try:
            info.wait_for_publish(timeout)
        except (ValueError, RuntimeError) as exc:
            raise IotdaConnectionError(f"Publish failed for {self.device_id}: {exc}") from exc
        if not info.is_published():
            raise IotdaConnectionError(f"Publish not acknowledged for {self.device_id}")

    def close(self):
        self.client.disconnect()
        self.client.loop_stop()
