"""Fictional herd: animals with their own normal values. Illustrative, not a veterinary reference."""
import json
import random

from .config import STATE_DIR

NAMES = [
    "Daisy", "Bella", "Rosa", "Luna", "Molly", "Clover", "Hazel", "Maple", "Willow", "Poppy",
    "Ivy", "Olive", "Ruby", "Pearl", "Fern", "Sage", "Basil", "Juniper", "Holly", "Tansy",
]


def generate_herd(size=20, seed=42):
    if not 1 <= size <= 9999:
        raise ValueError("herd size must be between 1 and 9999")
    rng = random.Random(seed)
    animals = []
    for i in range(1, size + 1):
        animals.append(
            {
                "tag": f"{i:04d}",
                "name": NAMES[(i - 1) % len(NAMES)],
                "species": "cattle",
                "device_id": f"COL-{i:04d}",
                "simulated": True,
                "profile": {
                    "temp_c": round(rng.uniform(38.2, 38.8), 2),
                    "activity": round(rng.uniform(0.10, 0.20), 3),
                    "heart_rate": rng.randint(55, 75),
                    "activity_phase_h": round(rng.uniform(-1.5, 1.5), 2),
                },
            }
        )
    return animals


def save_herd(animals, path=None):
    path = path or STATE_DIR / "herd.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(animals, indent=2), encoding="utf-8")
    return path


def load_herd(path=None):
    path = path or STATE_DIR / "herd.json"
    if not path.exists():
        raise SystemExit("No herd yet. Run: python -m simulator init-herd")
    return json.loads(path.read_text(encoding="utf-8"))
