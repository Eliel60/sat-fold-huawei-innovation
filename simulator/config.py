import os
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
STATE_DIR = PACKAGE_DIR / "state"
DEFAULT_CA_CERT = PACKAGE_DIR / "certs" / "GlobalSign-Root-R3.pem"

load_dotenv(REPO_ROOT / ".env")


def env(name, default=""):
    return os.environ.get(name, default)


def env_list(name):
    return [x.strip() for x in env(name).split(",") if x.strip()]


def secret_var_name(node_id):
    """COL-0007 -> IOTDA_SECRET_COL_0007"""
    return "IOTDA_SECRET_" + node_id.replace("-", "_")


def device_id_var_name(node_id):
    """COL-0007 -> IOTDA_DEVICE_ID_COL_0007 (optional override)"""
    return "IOTDA_DEVICE_ID_" + node_id.replace("-", "_")
