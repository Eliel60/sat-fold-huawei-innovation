"""What the vets' decisions say about the alerts (DATA_CONTRACT §12).

Every closed alert is a label: a false alarm, an animal the vet handled (resolved), or a
lab-confirmed case. These numbers help a person judge the threshold; nothing here changes the
model automatically.
"""
from collections import Counter, defaultdict

from alerts.models import Alert
from lab.models import LabSample

# Below this many closed alerts, proportions are too unreliable to tune anything.
MIN_CLOSED_FOR_TUNING = 30
CLOSED = (Alert.RESOLVED, Alert.FALSE_ALARM, Alert.LAB_CONFIRMED)


def alert_feedback(alerts=None):
    alerts = list(alerts if alerts is not None else
                  Alert.objects.prefetch_related("lab_samples").order_by("opened_at"))
    closed = [a for a in alerts if a.status in CLOSED]
    by_status = Counter(a.status for a in closed)
    reasons = defaultdict(lambda: {"closed": 0, "false_alarm": 0, "lab_confirmed": 0})
    for a in closed:
        for r in a.reasons or ["(no reason recorded)"]:
            reasons[r]["closed"] += 1
            if a.status == Alert.FALSE_ALARM:
                reasons[r]["false_alarm"] += 1
            elif a.status == Alert.LAB_CONFIRMED:
                reasons[r]["lab_confirmed"] += 1
    results = Counter(s.result for a in alerts for s in a.lab_samples.all())
    n = len(closed)
    return {
        "total": len(alerts),
        "open": sum(a.is_open for a in alerts),
        "closed": n,
        "false_alarm": by_status[Alert.FALSE_ALARM],
        "resolved": by_status[Alert.RESOLVED],
        "lab_confirmed": by_status[Alert.LAB_CONFIRMED],
        "false_alarm_share": by_status[Alert.FALSE_ALARM] / n if n else None,
        "reasons": sorted(({"reason": k, **v, "false_alarm_share": v["false_alarm"] / v["closed"]}
                           for k, v in reasons.items()), key=lambda r: -r["closed"]),
        "lab_results": {label: results[value] for value, label in LabSample.RESULTS},
        "enough_for_tuning": n >= MIN_CLOSED_FOR_TUNING,
        "min_for_tuning": MIN_CLOSED_FOR_TUNING,
        "simulated": any(a.simulated for a in alerts),
    }
