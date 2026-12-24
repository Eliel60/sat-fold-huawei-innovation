"""Score newly stored measurements, then apply the alert rule (DATA_CONTRACT §4-§6).

Called after ingestion. The features come from the `ai` package, the same code used for
training, so a measurement gets the same features in both cases.
"""
import logging
import math

import pandas as pd
from django.db import IntegrityError, transaction

from ai import features as F
from services.scoring import get_backend
from telemetry.models import Measurement

from .models import Score

logger = logging.getLogger("scoring")

COLUMNS = ("id", "animal__tag", "animal_id", "ts", "lat", "lon", "temp_c", "activity",
           "heart_rate", "simulated")


def measurements_frame(queryset) -> pd.DataFrame:
    rows = list(queryset.values(*COLUMNS))
    df = pd.DataFrame(rows, columns=COLUMNS).rename(columns={"animal__tag": "animal"})
    return df.set_index("id")


def _context(targets: pd.DataFrame) -> pd.DataFrame:
    """Targets + what their features need: each animal's previous readings (rolling median)
    and every animal's positions in the herd window."""
    t0, t1 = targets["ts"].min(), targets["ts"].max()
    ids = set(targets.index)
    prev = []
    for animal_id in targets["animal_id"].unique():
        q = (Measurement.objects.filter(animal_id=animal_id, ts__lt=t0)
             .order_by("-ts").values_list("id", flat=True)[: F.ROLLING_WINDOW - 1])
        prev.extend(q)
    herd = Measurement.objects.filter(
        animal__isnull=False, ts__gte=t0 - F.HERD_WINDOW, ts__lte=t1
    ).values_list("id", flat=True)
    extra = (set(prev) | set(herd)) - ids
    context = measurements_frame(Measurement.objects.filter(id__in=extra))
    return pd.concat([context, targets]) if len(context) else targets


def _clean(value):
    return None if value is None or (isinstance(value, float) and math.isnan(value)) else round(float(value), 4)


def score_measurements(measurement_ids) -> list[Score]:
    """Score the given measurements (those not scored yet, with an animal, newer than the
    model's training period). Returns the new Score rows, then applies the alert rule."""
    backend = get_backend()
    model = backend.model()
    if model is None:
        return []  # no model trained yet: stored without score, no alert possible
    targets = measurements_frame(
        Measurement.objects.filter(id__in=list(measurement_ids), animal__isnull=False,
                                   score__isnull=True)
    )
    if targets.empty:
        return []
    trained_until = pd.Timestamp(model.meta["training_period"][1])
    targets = targets[pd.to_datetime(targets["ts"], utc=True) > trained_until]
    if targets.empty:
        return []

    df = _context(targets)
    result = model.score(df)
    by_id = dict(zip(result.index, range(len(result.index))))
    created = []
    for mid, row in targets.sort_values("ts").iterrows():
        pos = by_id.get(mid)
        if pos is None:
            continue  # animal without baseline: not scored
        feats = {f: _clean(result.features.iloc[pos][f]) for f in F.FEATURES}
        try:
            with transaction.atomic():
                created.append(Score.objects.create(
                    measurement_id=mid, animal_id=row["animal_id"], ts=row["ts"],
                    score=float(result.score[pos]), threshold=result.threshold,
                    is_anomaly=bool(result.is_anomaly[pos]), model_version=result.model_version,
                    features=feats, reasons=result.reasons[pos], simulated=bool(row["simulated"]),
                ))
        except IntegrityError:
            continue  # scored concurrently by another request
    anomalies = sum(s.is_anomaly for s in created)
    if created:
        logger.info("scored %d measurement(s), %d anomalous (%s)", len(created), anomalies,
                    result.model_version)

    from alerts.rules import apply_rule

    for score in created:
        apply_rule(score)
    return created
