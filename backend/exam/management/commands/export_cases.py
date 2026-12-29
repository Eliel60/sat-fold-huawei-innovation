import csv
import sys

from django.core.management.base import BaseCommand

from exam.learning import build_cases


class Command(BaseCommand):
    help = ("Write every examined alert as a case for the symptom AI (DATA_CONTRACT §14): what the "
            "collar measured, what the farmer answered, what the vet ticked, and the lab results. "
            "Then: python -m ai.symptoms cases.csv --label fmd")

    def add_arguments(self, parser):
        parser.add_argument("--out", help="CSV file (default: print to the console)")
        parser.add_argument("--real-only", action="store_true", help="leave simulated cases out")

    def handle(self, out=None, real_only=False, **options):
        cases = [c for c in build_cases() if not (real_only and c["simulated"])]
        fh = open(out, "w", newline="", encoding="utf-8") if out else sys.stdout
        try:
            if cases:
                w = csv.DictWriter(fh, fieldnames=list(cases[0]))
                w.writeheader()
                for c in cases:
                    w.writerow({k: "" if v is None else v for k, v in c.items()})
        finally:
            if out:
                fh.close()
        if out:
            sim = sum(c["simulated"] for c in cases)
            self.stdout.write(f"{len(cases)} case(s) written to {out} ({sim} simulated)")
