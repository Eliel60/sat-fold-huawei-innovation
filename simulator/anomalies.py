"""Active anomalies, shared between `trigger` and a running `stream` through a small JSON file."""
import json

from .config import STATE_DIR

PATH = STATE_DIR / "anomalies.json"


def load(path=PATH):
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def save(data, path=PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(path)
