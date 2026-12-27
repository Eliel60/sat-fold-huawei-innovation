import hashlib
import hmac
import ssl
from datetime import datetime, timedelta, timezone

from simulator.config import DEFAULT_CA_CERT, secret_var_name
from simulator.iotda import client_id, messages_up_topic, password, utc_timestamp


def test_timestamp_is_utc_yyyymmddhh():
    assert utc_timestamp(datetime(2018, 7, 24, 17, 56, tzinfo=timezone.utc)) == "2018072417"
    tz_plus2 = timezone(timedelta(hours=2))
    assert utc_timestamp(datetime(2018, 7, 24, 19, 56, tzinfo=tz_plus2)) == "2018072417"


def test_client_id_format():
    # <device_id>_0_0_<timestamp>: device-id type 0, signature type 0 (no timestamp check)
    assert client_id("prod123_COL-0007", "2026122409") == "prod123_COL-0007_0_0_2026122409"


def test_password_is_hmac_sha256_hex_keyed_by_timestamp():
    expected = hmac.new(b"2026122409", b"my-device-secret", hashlib.sha256).hexdigest()
    pwd = password("my-device-secret", "2026122409")
    assert pwd == expected
    assert len(pwd) == 64
    assert pwd != hmac.new(b"my-device-secret", b"2026122409", hashlib.sha256).hexdigest()


def test_topic():
    assert messages_up_topic("p_COL-0007") == "$oc/devices/p_COL-0007/sys/messages/up"


def test_secret_variable_name():
    assert secret_var_name("COL-0007") == "IOTDA_SECRET_COL_0007"


def test_bundled_ca_certificate_loads():
    ctx = ssl.create_default_context(cafile=str(DEFAULT_CA_CERT))
    subjects = [dict(x[0] for x in c["subject"]) for c in ctx.get_ca_certs()]
    assert {"organizationalUnitName": "GlobalSign Root CA - R3"}.items() <= subjects[0].items()
