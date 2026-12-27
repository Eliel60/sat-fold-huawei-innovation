"""Reads assets/3d/catalog.json (DATA_CONTRACT §7). Adding a file + an entry is enough."""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from django.conf import settings
from django.urls import reverse

ID_RE = re.compile(r"^[a-z0-9-]+$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")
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
    details: dict | None = None  # models only: facts, parts, variants with hotspots

    @property
    def url(self):
        return file_url(self.file)

    def files(self):
        """Every file this item may serve (its file and its variants' files)."""
        names = [self.file]
        if self.details:
            names += [v["file"] for v in self.details["variants"]]
        return names


@dataclass
class Catalog:
    items: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    def get_file(self, name):
        """The catalog item that lists file `name` (its file or a variant), if it is on disk."""
        path = resolve_inside(name)
        if path is None or not path.is_file():
            return None
        for item in self.items:
            if name in item.files():
                return item
        return None


def assets_dir():
    return Path(settings.ASSETS_3D_DIR)


def file_url(name):
    """URL of a catalog file, with ?v=<modification time> so an updated file is fetched again
    (files are served with a one-hour cache)."""
    url = reverse("viewer3d:asset", args=[name])
    path = assets_dir() / name
    return f"{url}?v={int(path.stat().st_mtime)}" if path.is_file() else url


def safe_relative(name):
    """True if `name` is a plain relative path inside the assets folder."""
    p = PurePosixPath(name)
    return (bool(name) and "\\" not in name and ":" not in name
            and not p.is_absolute() and ".." not in p.parts)


def resolve_inside(name):
    """Resolved path under assets_dir(), or None if invalid or escaping via symlink."""
    if not safe_relative(name):
        return None
    root = assets_dir().resolve()
    target = (root / name).resolve()
    return target if target.is_relative_to(root) else None


def _vec3(value):
    return (isinstance(value, list) and len(value) == 3
            and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in value))


def _safe_color(value):
    s = str(value) if value is not None else ""
    return s if COLOR_RE.match(s) else "#888888"


def load_details(name, main_file):
    """Read and check a model's details file. Returns (details, error)."""
    path = resolve_inside(name)
    if path is None or PurePosixPath(name).suffix.lower() != ".json":
        return None, "details must be a .json path inside assets/3d/"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, f"details file {name} not found"
    except json.JSONDecodeError as exc:
        return None, f"{name} is not valid JSON (line {exc.lineno})"
    if not isinstance(raw, dict):
        return None, f"{name} must be a JSON object"
    raw_facts = raw.get("facts", [])
    if not isinstance(raw_facts, list):
        return None, f"{name}: facts must be a list"
    facts = [
        [str(pair[0]), str(pair[1])]
        for pair in raw_facts
        if isinstance(pair, (list, tuple)) and len(pair) == 2 and isinstance(pair[0], str)
    ]
    raw_parts = raw.get("parts", [])
    if not isinstance(raw_parts, list):
        return None, f"{name}: parts must be a list"
    parts = [
        {"material": str(p["material"]), "label": str(p.get("label", p["material"])),
         "color": _safe_color(p.get("color", "#888888")), "role": str(p.get("role", ""))}
        for p in raw_parts if isinstance(p, dict) and p.get("material")
    ]
    raw_variants = raw.get("variants")
    if raw_variants is None:
        raw_variants = []
    if not isinstance(raw_variants, list):
        return None, f"{name}: variants must be a list"
    variants = []
    for v in raw_variants or [{"id": "main", "label": "Model", "file": main_file}]:
        if not isinstance(v, dict):
            return None, f"{name}: each variant must be an object"
        f = str(v.get("file", ""))
        vpath = resolve_inside(f)
        if vpath is None or PurePosixPath(f).suffix.lower() != ".glb":
            return None, f"variant file '{f}' must be a .glb inside assets/3d/"
        raw_spots = v.get("hotspots", [])
        if not isinstance(raw_spots, list):
            raw_spots = []
        spots = [
            {"id": str(h["id"]), "label": str(h["label"]), "text": str(h.get("text", "")),
             "position": " ".join(f"{x}m" for x in h["position"]),
             "normal": " ".join(f"{x}m" for x in h["normal"])}
            for h in raw_spots
            if isinstance(h, dict) and ID_RE.match(str(h.get("id", ""))) and h.get("label")
            and _vec3(h.get("position")) and _vec3(h.get("normal"))
        ]
        variants.append({"id": str(v.get("id", f"v{len(variants)}")), "label": str(v.get("label", f)),
                         "file": f, "url": file_url(f), "exists": vpath.is_file(),
                         "hotspots": spots})
    return {"facts": facts, "parts": parts, "variants": variants}, None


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
        item_path = resolve_inside(name)
        if item_path is None:
            catalog.errors.append(f"{where} ({item_id}): file must be a path inside assets/3d/")
            continue
        if PurePosixPath(name).suffix.lower() not in EXTENSIONS[kind]:
            allowed = ", ".join(sorted(EXTENSIONS[kind]))
            catalog.errors.append(f"{where} ({item_id}): a {kind} must be one of {allowed}")
            continue
        details = None
        if kind == "model" and entry.get("details"):
            details, error = load_details(str(entry["details"]), name)
            if error:
                catalog.errors.append(f"{where} ({item_id}): {error}")
        seen.add(item_id)
        catalog.items.append(
            Item(
                id=item_id,
                title=str(entry["title"]),
                type=kind,
                file=name,
                description=str(entry.get("description", "")),
                credit=str(entry.get("credit", "")),
                exists=item_path.is_file(),
                details=details,
            )
        )
    return catalog


def featured_and_others(catalog):
    """The first model with details is shown in the main viewer; the rest in the gallery."""
    featured = next((i for i in catalog.items if i.type == "model" and i.details and i.exists), None)
    return featured, [i for i in catalog.items if i is not featured]
