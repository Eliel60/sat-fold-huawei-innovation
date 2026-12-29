# Key code snippets explained

Livestock Monitor follows one path: **collar → IoT platform → server → AI score → alert →
farmer**. The snippets below are the key steps of that path, in the order data passes through
them. They are copied from the repository, shortened where marked `...`. Full code:
https://github.com/Eliel60/sat-fold-huawei-innovation

| # | Step | File | Language |
|---|---|---|---|
| 1 | The collar never sends an invalid value | `firmware/src/app/message.cpp` | C++ |
| 2 | Storing a measurement exactly once | `backend/telemetry/ingest.py` | Python |
| 3 | Each cow compared with her own normal | `ai/features.py` | Python |
| 4 | Distance to the herd | `ai/features.py` | Python |
| 5 | Anomaly score without disease labels | `ai/iforest.py` | Python |
| 6 | Safety net and reasons in plain words | `ai/checks.py` | Python |
| 7 | From scores to one alert | `backend/alerts/rules.py` | Python |
| 8 | Herd warning: several cows at once | `backend/alerts/herd.py` | Python |
| 9 | Local or Huawei Cloud with one setting | `backend/services/notify/__init__.py` | Python |

---

## 1. The collar never sends an invalid value

```cpp
template <typename T>
void put(JsonDocument &doc, const char *key, const Reading<T> &r, double lo, double hi) {
  double v = static_cast<double>(r.value);
  if (r.ok && std::isfinite(v) && v >= lo && v <= hi)
    doc[key] = r.value;
  else
    doc[key] = nullptr;
}
```

**What it does.** Each reading (temperature, activity, heart rate) goes into the JSON message
only if the sensor answered and the value is physically possible. Otherwise the message carries
`null` ("not measured").

**Why it matters.** A loose sensor gives absurd values (for example 0 °C, or 85 °C on some
temperature chips). If such a value were sent as a real reading, the AI would raise a false alarm.
With `null`, the server knows the signal is missing, and the AI ignores it instead of treating
it as abnormal (snippet 6).

## 2. Storing a measurement exactly once

```python
def store_messages(messages, source=Measurement.SOURCE_HTTP, score=True):
    data, collars = validate_messages(messages)
    result = IngestResult()
    with transaction.atomic():
        for m in data:
            try:
                with transaction.atomic():  # savepoint: a duplicate must not abort the batch
                    created = Measurement.objects.create(message_id=m["message_id"], ...)
                result.stored += 1
            except IntegrityError:
                if not Measurement.objects.filter(message_id=m["message_id"]).exists():
                    raise
                result.duplicates += 1
    if score and result.ids:
        score_measurements(result.ids)   # AI score + alert rule, after the commit
```

**What it does.** Every message has a unique `message_id`, created by the collar. The database
refuses a second copy, which is counted as a duplicate and skipped.

**Why it matters.** Farms often have poor network coverage. The collar keeps unsent messages in
its memory and sends them again later. The same message can then arrive twice, through IoTDA or
directly, and it must not be counted twice. Scoring runs only after the measurement is safely
stored, so a problem in the AI can never lose data.

## 3. Each cow compared with her own normal (core idea)

```python
def compute_baselines(df):
    """Per animal, day block and signal: median and MAD over the training period."""
    df = rolling_medians(df)                       # median of the last 3 readings
    df["block"] = day_block(df["ts"])              # 0-5 h, 6-11 h, 12-17 h, 18-23 h
    for (animal, block), rows in df.groupby(["animal", "block"]):
        for s in SIGNALS:                          # temperature, activity, heart rate
            v = rows[f"med_{s}"].dropna().to_numpy()
            med = float(np.median(v))
            mad = float(np.median(np.abs(v - med)))
            b[s] = {"median": med, "mad": max(mad, MAD_FLOOR[s]), "n": len(v)}
    ...

# then, for every new reading:
df[f"dev_{s}"] = (df[f"med_{s}"] - med) / (MAD_TO_SIGMA * mad)
```

**What it does.** For each cow, at each time of day, the system learns what is normal *for
her*: her usual value (median) and her usual spread (MAD, a robust form of standard
deviation). A new reading becomes a **deviation**: how many "usual spreads" it is from her
usual value.

**Why it matters (the innovation).** Most collar systems use one fixed threshold for every
animal, such as "temperature above 39.5 °C". But one healthy cow may live at 38.3 °C and another
at 38.9 °C, and every cow is more active at noon than at night. A fixed threshold either misses
the first cow's fever or keeps alarming on the second. Comparing a cow with herself, at the same
time of day, finds smaller changes sooner. It also needs **no disease labels**, which do not
exist publicly for collar data.

**Details.**
- The **rolling median of 3 readings** ignores one isolated peak, such as a cow drinking cold
  water.
- **Median and MAD** are not distorted by a few odd values in the history.
- Activity is compared on a **log scale**, because it changes by ratios: "half as active", not
  "minus 0.1 g".
- **`MAD_FLOOR`** stops an unusually steady cow from producing huge deviations for tiny changes.

## 4. Distance to the herd

```python
for _animal, rows in pos.groupby("animal"):
    m = pd.merge_asof(times, rows[["ts", "lat", "lon"]], on="ts",
                      direction="backward", tolerance=HERD_WINDOW)   # 15 minutes
    lat_cols.append(m["lat"].to_numpy()); lon_cols.append(m["lon"].to_numpy())
herd_lat = np.nanmedian(np.vstack(lat_cols), axis=0)
herd_lon = np.nanmedian(np.vstack(lon_cols), axis=0)
d = _haversine_m(joined["lat"], joined["lon"], joined["herd_lat"], joined["herd_lon"])
```

**What it does.** At each moment, the herd's position is the **median** of every cow's latest
GPS position. Each cow's distance to that point, in metres, is the fourth feature.

**Why it matters.** A sick cow often isolates herself from the herd, sometimes before her
temperature changes. The median keeps the herd's position steady even if one or two cows wander
off. This uses the whole herd's data, not only one cow's.

## 5. Anomaly score without disease labels

```python
def fit(self, df, threshold_quantile=0.995):
    X, self.baselines = self.training_matrix(df, threshold_quantile)   # snippets 3 and 4
    self.forest = IsolationForest(n_estimators=200, contamination="auto",
                                  random_state=42).fit(X)
    self.meta = training_meta(self.name, df, X, self.baselines, self._raw(X), threshold_quantile)

def _raw(self, X):
    return -self.forest.score_samples(X)        # higher = more unusual
```

**What it does.** An **Isolation Forest** learns what normal combinations of the four features
look like, from 14 days of history. Readings that are easy to isolate from the rest get a high
score. The alarm threshold is the 99.5th percentile of the scores seen in training, and it is
stored with the model.

**Why this model.**
- It is **unsupervised**: it learns from normal data only, so it works on a new farm from the
  first two weeks, without labelled sick animals.
- It looks at **combinations**: a slightly high temperature and a slightly low activity together
  can be unusual even when neither is unusual alone.
- It is fast, small and explainable enough to run on a modest server or on ModelArts.
- An **autoencoder** (a neural network) implements the same interface and can be swapped in. It
  finds fevers faster but gives more false alerts (see the results section).

## 6. Safety net and reasons in plain words

```python
far = (observed & has_spread & ((X < lo - margin) | (X > hi + margin))).any(axis=1)
far |= observed[:, j] & (X[:, j] < lo[j] - inactivity * width[j])        # sustained inactivity
reasons = [[f"{REASON_TEXT[f]} {'high' if v > h else 'low'}"
            for f, v, l, h, obs, sp in zip(F.FEATURES, row, lo, hi, obs_row, has_spread)
            if obs and sp and (v > h or v < l)]
           for row, obs_row in zip(X, observed)]
# in model.py:  is_anomaly = (score >= threshold) | far
```

**What it does.**
- **Safety net.** A reading is also flagged if one feature is far outside anything seen in
  training, or if activity drops well below the cow's normal.
- **Reasons.** It lists, in words, what differs from her normal, such as `"temperature high"` or
  `"activity low"`. Missing signals (`observed` is false) are never used as a reason.

**Why it matters.**
- An Isolation Forest scores extreme values weakly: a cow 900 m from the herd, with a normal
  temperature, would not score much higher than one at 300 m. The range check catches her.
- The **reasons** are what the farmer reads: "temperature high, moving much less". The system
  describes *what changed*, never *which disease* it might be.

## 7. From scores to one alert

```python
n = settings.ALERT_CONSECUTIVE                       # default 3
recent = list(Score.objects.filter(animal_id=score.animal_id, ts__lte=score.ts)
              .order_by("-ts")[:n])
if len(recent) < n or not all(s.is_anomaly for s in recent):
    return None                                       # a single odd reading is not enough
...
alert = Alert.objects.create(animal_id=score.animal_id, status=Alert.NEW,
                             opened_at=start, anomaly_count=n, lat=m.lat, lon=m.lon,
                             reasons=reasons, simulated=any(s.simulated for s in recent))
transaction.on_commit(lambda: _after_open(alert.pk))  # SMS once, then herd check
```

**What it does.** An alert opens only after **3 unusual readings in a row** (30 minutes). Each
cow has **at most one open alert**: further unusual readings update it, without a new SMS. The
SMS is sent once, after the alert is safely stored, and the text always ends with "Not a
diagnosis".

**Why it matters.** False alarms are the main reason farmers stop trusting monitoring systems.
Requiring several readings in a row removes isolated peaks: on simulated spikes, 0 alerts. One
SMS per problem, not one per reading, respects the farmer's time. The alert keeps the cow's
last position ("Show where she was").

## 8. Herd warning: several cows at once

```python
window = timedelta(hours=settings.HERD_ALERT_WINDOW_HOURS)          # default 24 h
recent = list(Alert.objects.filter(opened_at__gt=alert.opened_at - window,
                                   opened_at__lte=alert.opened_at)
              .exclude(status=Alert.FALSE_ALARM))
animals = {a.animal_id for a in recent}
if len(animals) < settings.HERD_ALERT_MIN_ANIMALS:                  # default 3
    return None
herd = HerdAlert.objects.create(...)
# SMS: "Herd warning: 3 animals abnormal within 24 h. Possible spread:
#       call your vet, limit animal movements. Not a diagnosis."
```

**What it does.** After each new alert, the system counts how many different cows have had an
alert in the last 24 hours, without counting alerts the vet closed as false alarms. From 3 cows,
it opens one **herd warning** and sends one SMS.

**Why it matters.** Diseases such as foot-and-mouth disease spread from animal to animal. Three
cows unwell at the same time matter far more than three separate alerts. Each alert alone may
look minor, but together they point to a possible outbreak, so the vet can act on the whole
herd early. The farmer's feedback improves it: a false alarm stops counting.

## 9. Local or Huawei Cloud with one setting

```python
def get_backend():
    if settings.NOTIFY_BACKEND == "huawei":
        from .huawei import SmnNotificationBackend      # Huawei SMN (real SMS)
        return SmnNotificationBackend()
    from .console import ConsoleNotificationBackend     # local: SMS printed in the console
    return ConsoleNotificationBackend()
```

**What it does.** Each cloud service sits behind a small interface, with a local version and a
Huawei Cloud version, chosen in the `.env` file: IoT data (`IOT_BACKEND`, IoTDA),
notifications (`NOTIFY_BACKEND`, SMN) and AI scoring (`SCORING_BACKEND`, ModelArts). The rest of
the code never knows which one runs.

**Why it matters.** The whole system can be developed, tested and shown on a laptop without
cloud costs. Moving a farm to Huawei Cloud is a configuration change, not a rewrite, which makes
the solution easy to replicate from one farm to many. The IoTDA path (MQTTS from the collar,
HTTPS push to the server) is implemented. The SMN and ModelArts versions are planned
(Phase 3), and none has been tested on a real Huawei Cloud account yet.
