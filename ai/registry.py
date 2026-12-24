"""Where trained models live: ``<model_dir>/<model_version>/`` plus a ``LATEST`` pointer file.

Local folder in Phase 1; OBS (Huawei object storage) in Phase 3 behind the same functions.
"""
from __future__ import annotations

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
    target = model_dir / model.meta["model_version"]
    model.save(target)
    tmp = model_dir / (LATEST + ".tmp")
    tmp.write_text(model.meta["model_version"])
    tmp.replace(model_dir / LATEST)  # atomic: a running server never reads a half-written name
    return target


def latest_version(model_dir: Path) -> str | None:
    p = Path(model_dir) / LATEST
    return p.read_text().strip() if p.exists() else None


def load_latest(model_dir: Path) -> AnomalyModel | None:
    version = latest_version(model_dir)
    if not version:
        return None
    directory = Path(model_dir) / version
    meta_name = version.split("-", 1)[0]
    return MODELS[meta_name].load(directory)
