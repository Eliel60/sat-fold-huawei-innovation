from django.core.management.base import BaseCommand

from exam.learning import learning_summary


def pct(x):
    return "-" if x is None else f"{x:.0%}"


class Command(BaseCommand):
    help = ("How many checked cases the vet named, whether the symptom AI may be trained, "
            "and how the rules did.")

    def handle(self, **options):
        s = learning_summary()
        w = self.stdout.write
        w(f"Cases: {s['cases']} checked alerts ({s['real']} real, {s['simulated']} simulated: not counted)")
        w(f"Real cases: {s['with_farmer_check']} with a farmer check, {s['with_vet_finding']} with what the vet found")
        m = s["min"]
        w(f"\nTraining needs, per disease: {m['positive']} positive and {m['negative']} negative "
          f"cases, {m['cases']} labelled cases (real only)")
        for r in s["readiness"]:
            if r["labelled"] or r["disease"] == "fmd":
                w(f"  {r['name']}: {r['labelled']} labelled ({r['positive']} +, {r['negative']} -) -> "
                  + ("READY: python -m ai.symptoms cases.csv --label " + r["disease"] if r["ready"]
                     else "not yet: the guide keeps its rules"))
        f = s["rules"]["farmer"]
        w("\nRules against what the vet found (real cases):")
        w(f"  Farmer check 'Call the vet now' for foot-and-mouth disease: {f['tp']} of {f['positives']} "
          f"positive cases (sensitivity {pct(f['sensitivity'])}); not sent 'now' for {f['tn']} of "
          f"{f['negatives']} negative cases (specificity {pct(f['specificity'])})")
