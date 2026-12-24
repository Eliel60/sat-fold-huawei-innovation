"""Scoring (DATA_CONTRACT §5). SCORING_BACKEND in .env chooses the implementation.

- local:  the latest model in AI_MODEL_DIR (Isolation Forest from the `ai` package).
- huawei: a ModelArts real-time service (Phase 3, not implemented).
"""
from django.conf import settings


def get_backend():
    if settings.SCORING_BACKEND == "huawei":
        from .huawei import ModelArtsScoringBackend

        return ModelArtsScoringBackend()
    from .local import LocalScoringBackend

    return LocalScoringBackend()
