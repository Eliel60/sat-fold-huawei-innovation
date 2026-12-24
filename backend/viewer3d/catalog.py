"""Reads assets/3d/catalog.json (DATA_CONTRACT §7). Adding a file + an entry is enough."""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from django.conf import settings

ID_RE = re.compile(r"^[a-z0-9-]+$")
EXTENSIONS = {
    "image": {".png", ".jpg", ".jpeg", ".webp", ".svg"},
    "model": {".glb"},
}


@dataclass
class Item:
    id: str
    title: str
    type: str
    file: str
    description: str = ""
    credit: str = ""
    exists: bool = False


@dataclass
class Catalog:
    items: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def get_file(self, name):
        """The catalog item whose `file` is `name`, if it exists on disk."""
        for item in self.items:
            if item.file == name and item.exists:
                return item
        return None


def assets_dir():
    return Path(settings.ASSETS_3D_DIR)


def safe_relative(name):
    """True if `name` is a plain relative path inside the assets folder."""
    p = PurePosixPath(name)
    return bool(name) and "\\" not in name and not p.is_absolute() and ".." not in p.parts


def load_catalog():
    catalog = Catalog()
    path = assets_dir() / "catalog.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        catalog.errors.append(f"{path.name} not found in assets/3d/.")
        return catalog
    except json.JSONDecodeError as exc:
        catalog.errors.append(f"catalog.json is not valid JSON (line {exc.lineno}): {exc.msg}")
        return catalog

    seen = set()
    for i, entry in enumerate(raw.get("items", []) if isinstance(raw, dict) else []):
        where = f"entry {i + 1}"
        if not isinstance(entry, dict):
            catalog.errors.append(f"{where}: not an object")
            continue
        missing = [k for k in ("id", "title", "type", "file") if not entry.get(k)]
        if missing:
            catalog.errors.append(f"{where}: missing {', '.join(missing)}")
            continue
        item_id, kind, name = str(entry["id"]), entry["type"], str(entry["file"])
        if not ID_RE.match(item_id) or item_id in seen:
            catalog.errors.append(f"{where}: id '{item_id}' must be unique and use a-z, 0-9, -")
            continue
        if kind not in EXTENSIONS:
            catalog.errors.append(f"{where} ({item_id}): type must be 'image' or 'model'")
            continue
        if not safe_relative(name):
            catalog.errors.append(f"{where} ({item_id}): file must be a path inside assets/3d/")
            continue
        if PurePosixPath(name).suffix.lower() not in EXTENSIONS[kind]:
            allowed = ", ".join(sorted(EXTENSIONS[kind]))
            catalog.errors.append(f"{where} ({item_id}): a {kind} must be one of {allowed}")
            continue
        seen.add(item_id)
        catalog.items.append(
            Item(
                id=item_id,
                title=str(entry["title"]),
                type=kind,
                file=name,
                description=str(entry.get("description", "")),
                credit=str(entry.get("credit", "")),
                exists=(assets_dir() / name).is_file(),
            )
        )
    return catalog
