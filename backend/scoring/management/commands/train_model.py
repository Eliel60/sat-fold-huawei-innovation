"""Train the anomaly model on the stored history and make it the current model.

    python backend\\manage.py train_model                # last 14 days
    python backend\\manage.py train_model --days 7

The running server picks the new model up at the next measurement (no restart).
"""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from ai.registry import new_model, save_as_latest
from scoring.pipeline import measurements_frame
from telemetry.models import Measurement


class Command(BaseCommand):
    help = "Train the anomaly model (AI_MODEL) on the last N days of measurements."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=14, help="training period (default 14)")
        parser.add_argument("--quantile", type=float, default=None,
                            help="threshold quantile (default AI_THRESHOLD_QUANTILE)")

    def handle(self, *args, days, quantile, **options):
        if settings.SCORING_BACKEND != "local":
            raise CommandError("train_model trains a local model; SCORING_BACKEND is not 'local'.")
        since = timezone.now() - timedelta(days=days)
        qs = Measurement.objects.filter(animal__isnull=False, ts__gte=since)
        df = measurements_frame(qs)
        if df.empty:
            raise CommandError(f"No measurement in the last {days} days. Load history first "
                               "(python -m simulator history --days 14).")
        self.stdout.write(f"training {settings.AI_MODEL} on {len(df)} measurements "
                          f"({df['animal'].nunique()} animals) ...")
        model = new_model(settings.AI_MODEL)
        q = quantile if quantile is not None else settings.AI_THRESHOLD_QUANTILE
        try:
            meta = model.fit(df, threshold_quantile=q)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        path = save_as_latest(model, settings.AI_MODEL_DIR)
        sim = " [SIMULATED data]" if meta.get("trained_on_simulated") else ""
        self.stdout.write(self.style.SUCCESS(
            f"model {meta['model_version']}{sim}: {meta['rows']} rows, {meta['animals']} animals, "
            f"threshold {meta['threshold']:.4f} (quantile {meta['threshold_quantile']})"
        ))
        self.stdout.write(f"saved to {path}")
        self.stdout.write("Only measurements newer than the training period are scored. "
                          "The false-alert rate is to be measured.")
