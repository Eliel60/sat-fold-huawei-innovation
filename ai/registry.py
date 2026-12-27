"""Where trained models live: ``<model_dir>/<model_version>/`` plus a ``LATEST`` pointer file.

Local folder in Phase 1; OBS (Huawei object storage) in Phase 3 behind the same functions.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from .autoencoder import AutoencoderModel
from .iforest import IsolationForestModel
from .model import AnomalyModel

MODELS: dict[str, type[AnomalyModel]] = {
    IsolationForestModel.name: IsolationForestModel,
    AutoencoderModel.name: AutoencoderModel,
}
LATEST = "LATEST"


def new_model(name: str) -> AnomalyModel:
    try:
        return MODELS[name]()
    except KeyError:
        raise ValueError(f"unknown AI_MODEL '{name}' (choose: {', '.join(MODELS)})") from None


def save_as_latest(model: AnomalyModel, model_dir: Path) -> Path:
    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    base_version = model.meta["model_version"]
    version = base_version
    suffix = 1
    while (model_dir / version).exists():
        version = f"{base_version}-{suffix}"
        suffix += 1
    model.meta["model_version"] = version
    target = model_dir / version
    model.save(target)
    tmp = model_dir / f"{LATEST}.{uuid.uuid4().hex}.tmp"
    try:
        tmp.write_text(version, encoding="utf-8")
        tmp.replace(model_dir / LATEST)  # atomic: a running server never reads a half-written name
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return target


def latest_version(model_dir: Path) -> str | None:
    p = Path(model_dir) / LATEST
    return p.read_text(encoding="utf-8").strip() if p.exists() else None


def load_latest(model_dir: Path) -> AnomalyModel | None:
    version = latest_version(model_dir)
    if not version:
        return None
    directory = Path(model_dir) / version
    meta_path = directory / "meta.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta_name = str(meta.get("model") or version.split("-", 1)[0])
    else:
        meta_name = version.split("-", 1)[0]
    if meta_name not in MODELS:
        raise ValueError(f"unknown model '{meta_name}' in {directory}")
    return MODELS[meta_name].load(directory)
