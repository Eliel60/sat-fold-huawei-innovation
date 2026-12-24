"""Local scoring with the latest model saved by `train_model` (AI_MODEL_DIR/LATEST).

The model is reloaded when LATEST changes, so a running server uses a new model without restart.
"""
import threading

from django.conf import settings

from ai.registry import latest_version, load_latest

_lock = threading.Lock()
_cache = {"key": None, "model": None}


class LocalScoringBackend:
    def model(self):
        """The current model, or None when none has been trained yet."""
        directory = settings.AI_MODEL_DIR
        key = (str(directory), latest_version(directory))
        with _lock:
            if _cache["key"] != key:
                _cache["model"] = load_latest(directory) if key[1] else None
                _cache["key"] = key
            return _cache["model"]

    def score(self, df):
        model = self.model()
        return None if model is None else model.score(df)
