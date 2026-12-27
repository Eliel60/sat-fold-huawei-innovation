import csv
import sys

from django.core.management.base import BaseCommand

from alerts.models import Alert


class Command(BaseCommand):
    help = ("Write every closed alert with the vet's decision and lab results as CSV: the labels "
            "a future model can be checked or trained against. Simulated rows are marked.")

    def add_arguments(self, parser):
        parser.add_argument("--out", help="CSV file (default: print to the console)")

    def handle(self, out=None, **options):
        fh = open(out, "w", newline="", encoding="utf-8") if out else sys.stdout
        try:
            w = csv.writer(fh)
            w.writerow(["alert_id", "animal", "opened_at", "last_anomaly_at", "outcome", "score",
                        "reasons", "lab_results", "simulated"])
            rows = (Alert.objects.exclude(status__in=Alert.OPEN_STATUSES)
                    .select_related("animal").prefetch_related("lab_samples").order_by("opened_at"))
            n = 0
            for a in rows:
                labs = ";".join(f"{s.test}:{s.result}" for s in a.lab_samples.all())
                w.writerow([a.pk, a.animal.tag, a.opened_at.isoformat(), a.last_anomaly_at.isoformat(),
                            a.status, a.score, ";".join(a.reasons or []), labs, a.simulated])
                n += 1
        finally:
            if out:
                fh.close()
        if out:
            self.stdout.write(f"{n} closed alert(s) written to {out}")
