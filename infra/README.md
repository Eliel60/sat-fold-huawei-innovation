# infra/ — local infrastructure

> Status: `docker-compose.yml` written (Phase 1); untested until Docker is installed.
> Docker is **not installed** on the development PC as of 2026-12-24; the default development
> database is therefore SQLite and the MySQL setup is untested.

## docker-compose.yml

One service: MySQL 8, port 3306, data in a named volume, credentials from the root `.env`
(`MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`).

```powershell
# requires Docker Desktop
docker compose --env-file .env -f infra\docker-compose.yml up -d
# then in .env: DB_ENGINE=mysql
python backend\manage.py migrate
```

## Connecting Huawei Cloud IoTDA

Path tested: **simulator → MQTTS → IoTDA → forwarding rule → HTTPS push → cloudflared tunnel →
Django on your PC**. Protocol details and sources: `docs/DATA_CONTRACT.md` §2.1.

You type every secret into `.env` yourself; never paste it into a chat, an issue or a commit.
Console labels below may differ slightly from your console language/version.

### Step 1 — local secrets in `.env`

```powershell
Copy-Item .env.example .env        # only if .env does not exist yet
# Generate values on your PC, then paste each one into .env yourself:
.\.venv\Scripts\python.exe -c "import secrets;print(secrets.token_urlsafe(48))"   # DJANGO_SECRET_KEY
.\.venv\Scripts\python.exe -c "import secrets;print(secrets.token_urlsafe(32))"   # INGEST_TOKEN
.\.venv\Scripts\python.exe -c "import secrets,string as s;print(''.join(secrets.choice(s.ascii_letters+s.digits) for _ in range(32)))"   # IOTDA_PUSH_TOKEN
```

Also set in `.env`:

```
IOT_BACKEND=huawei
DJANGO_BEHIND_TLS_PROXY=true
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,.trycloudflare.com
```

### Step 2 — backend and public HTTPS address

Window 1:
```powershell
.\.venv\Scripts\Activate.ps1
python backend\manage.py migrate
python backend\manage.py runserver 127.0.0.1:8000
```
Window 2 (Cloudflare quick tunnel: free, no account, publicly trusted certificate):
```powershell
cloudflared tunnel --url http://127.0.0.1:8000
```
Copy the `https://<random-words>.trycloudflare.com` address it prints. It changes every time
the tunnel restarts; you then have to update the forwarding rule (step 5).

Check from window 3 that the public HTTPS address reaches Django:
```powershell
curl.exe -i -X POST https://<random-words>.trycloudflare.com/api/iotda/push/
```
Expected: `HTTP/1.1 401` (or `HTTP/2 401`) with `{"error": "Missing signature header."}`.
`404` means `IOT_BACKEND` is not `huawei`; `400 Bad Request` (HTML) means the host is missing
from `DJANGO_ALLOWED_HOSTS`; `503` means `IOTDA_PUSH_TOKEN` is empty.

### Step 3 — product and device in the IoTDA console

1. Huawei Cloud console → **IoT Device Access (IoTDA)** → choose your region and instance.
2. **Products → Create Product**: protocol **MQTT**, data format **JSON**, any name
   (e.g. `livestock-collar`). No product model is needed: the collar sends device *messages*.
   Note the **Product ID** → `IOTDA_PRODUCT_ID` in `.env`.
3. **Devices → All Devices → Register Device**: the product above, **Node ID = `COL-0007`**
   (must equal the collar id), authentication **Secret**. Let the console generate the secret or
   type your own.
4. Copy the **Device ID** shown after registration → `IOTDA_DEVICE_ID_COL_0007` and the
   **secret** → `IOTDA_SECRET_COL_0007` in `.env`. The secret is shown only once.
5. In `.env`: `IOTDA_DEVICES=COL-0007`.

### Step 4 — MQTTS address

**Overview → Access Details** (or "Instance Information → Access Details"): copy the
**MQTTS** device-side domain for port **8883** → `IOTDA_MQTT_HOST` (domain only, no `ssl://`,
no port).

Your region must be one served by the bundled GlobalSign Root R3 certificate (list in
`simulator/README.md`). Otherwise download your region's device certificate from
https://support.huaweicloud.com/intl/en-us/devg-iothub/iot_02_1004.html and set `IOTDA_CA_CERT`.

### Step 5 — data forwarding rule (HTTPS push)

1. **Rules → Data Forwarding → Create Rule**.
2. Data source **Device message**, trigger **Device message reported**; limit it to the product
   created above if the console offers it.
3. **Set Forwarding Target → Add**: **HTTP/HTTPS message push** (third-party application).
   - Push URL: `https://<random-words>.trycloudflare.com/api/iotda/push/` (final `/` included).
   - Certificate / SNI: leave the defaults (the tunnel certificate is publicly trusted).
   - **Enable the token / signature** option and enter the same value as `IOTDA_PUSH_TOKEN`.
4. **Enable** the rule (rules are often created *inactive*).

### Step 6 — end-to-end test

Window 3:
```powershell
.\.venv\Scripts\Activate.ps1
python -m simulator init-herd          # registers COL-0001..COL-0020 in Django
python -m simulator iotda-check        # one MQTTS message from COL-0007
```
Expected in window 3: `connected COL-0007 ...`, `published COL-0007 ...`, `OK`.
Expected in window 1 within a few seconds:
`IoTDA push COL-0007: {'stored': 1, 'duplicates': 0}` and `"POST /api/iotda/push/ HTTP/1.1" 200`.
Then continuously:
```powershell
python -m simulator stream --via iotda
```

### Troubleshooting

| Symptom | Likely cause |
|---|---|
| `TLS certificate check failed` | `IOTDA_MQTT_HOST` wrong or CA of another region → set `IOTDA_CA_CERT` |
| `IoTDA refused COL-0007: Bad user name or password` / `Not authorized` | device ID or secret in `.env` wrong, or device not registered |
| `Cannot reach ...:8883` | wrong host, or port 8883 blocked by your network |
| `OK` in window 3, nothing in window 1 | rule not enabled, wrong data source, wrong URL, tunnel restarted (new URL) → IoTDA **Run Logs** / rule push statistics |
| `401 Invalid signature` in window 1 | token in the rule ≠ `IOTDA_PUSH_TOKEN`, or signature option off |
| `401 Timestamp outside the allowed window` | PC clock wrong, or retried pushes → raise `IOTDA_PUSH_MAX_SKEW_S` |
| `400 ... does not match IoTDA node_id` | device's Node ID in IoTDA is not `COL-0007` |
| `400 Unknown device` | run `python -m simulator init-herd` first |

The quick tunnel is for development only. For the competition demo, a fixed HTTPS domain on a
Huawei Cloud ECS replaces it (to be written).
