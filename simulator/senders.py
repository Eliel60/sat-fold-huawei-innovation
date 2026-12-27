"""Where messages go: the local backend over HTTP, or IoTDA over MQTTS."""
from pathlib import Path

import requests

from .config import DEFAULT_CA_CERT, device_id_var_name, env, env_list, secret_var_name
from .iotda import IotdaDevice

BATCH = 500


class HttpSender:
    def __init__(self, api_url=None, token=None):
        self.api_url = (api_url or env("SIM_API_URL", "http://127.0.0.1:8000")).rstrip("/")
        self.token = token or env("INGEST_TOKEN")
        if not self.token:
            raise SystemExit("INGEST_TOKEN is not set in .env")
        self.session = requests.Session()
        self.session.headers["Authorization"] = f"Token {self.token}"

    def _post(self, path, body):
        resp = self.session.post(self.api_url + path, json=body, timeout=30)
        if resp.status_code >= 500:
            raise requests.HTTPError(f"POST {path} -> {resp.status_code}: {resp.text[:500]}", response=resp)
        if resp.status_code >= 400:
            raise SystemExit(f"POST {path} -> {resp.status_code}: {resp.text[:500]}")
        return resp.json()

    def register(self, animal):
        body = {k: animal[k] for k in ("tag", "name", "species", "device_id", "simulated")}
        return self._post("/api/herd/animals/", body)

    def send(self, messages):
        totals = {"stored": 0, "duplicates": 0}
        for i in range(0, len(messages), BATCH):
            result = self._post("/api/telemetry/", messages[i : i + BATCH])
            for k in totals:
                totals[k] += result.get(k, 0)
        return totals


class IotdaSender:
    """Sends the collars listed in IOTDA_DEVICES through IoTDA, one MQTTS connection each."""

    def __init__(self):
        self.host = env("IOTDA_MQTT_HOST")
        self.port = int(env("IOTDA_MQTT_PORT", "8883"))
        self.product_id = env("IOTDA_PRODUCT_ID")
        self.ca_cert = Path(env("IOTDA_CA_CERT") or DEFAULT_CA_CERT)
        self.node_ids = env_list("IOTDA_DEVICES")
        missing = [n for n, v in (("IOTDA_MQTT_HOST", self.host), ("IOTDA_DEVICES", self.node_ids)) if not v]
        if missing:
            raise SystemExit(f"Missing in .env: {', '.join(missing)}")
        if not self.ca_cert.exists():
            raise SystemExit(f"CA certificate not found: {self.ca_cert}")
        self.devices = {}

    def iotda_device_id(self, node_id):
        override = env(device_id_var_name(node_id))
        if override:
            return override
        if not self.product_id:
            raise SystemExit(f"Set IOTDA_PRODUCT_ID or {device_id_var_name(node_id)} in .env")
        return f"{self.product_id}_{node_id}"

    def handles(self, node_id):
        return node_id in self.node_ids

    def connect_all(self):
        for node_id in self.node_ids:
            secret = env(secret_var_name(node_id))
            if not secret:
                raise SystemExit(f"{secret_var_name(node_id)} is not set in .env")
            dev = IotdaDevice(self.host, self.port, self.iotda_device_id(node_id), secret, self.ca_cert)
            dev.connect()
            self.devices[node_id] = dev
            print(f"  connected {node_id} as IoTDA device {dev.device_id}")

    def send(self, messages):
        for m in messages:
            self.devices[m["device_id"]].publish(m)
        return len(messages)

    def close(self):
        for dev in self.devices.values():
            dev.close()
