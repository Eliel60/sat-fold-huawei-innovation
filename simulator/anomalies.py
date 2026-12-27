"""Active anomalies, shared between `trigger` and a running `stream` through a small JSON file."""
import json
import uuid

from .config import STATE_DIR

PATH = STATE_DIR / "anomalies.json"


def load(path=PATH):
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, PermissionError):
        return {}


def save(data, path=PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(path)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
