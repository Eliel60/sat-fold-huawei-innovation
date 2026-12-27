# frontend/ — templates, CSS, JavaScript

> Status (2026-12-24): **implemented** — dashboard, animal page, login, `/3d/` viewer.

Server-rendered by Django: the views are in [../backend/](../backend/README.md) (apps `dashboard`
and `viewer3d`), which loads this folder through `FRONTEND_DIR` in `backend/config/settings.py`.
Nothing here is run on its own; start the backend and open http://127.0.0.1:8000/.

## Design

Dark theme taken from the FMDV illustration in `assets/3d/virus-illustration.jpg`: deep navy
gradient with a faint molecular network (`static/img/network.svg`), translucent rounded panels,
white bold headings, and the illustration's colours as accents: blue (activity, links), red
(alerts, heart rate), green (normal), gold (temperature, SIMULATED), violet (alert markers on
curves). Colours are CSS variables at the top of `static/css/app.css`.

## Layout

| Path | Content |
|---|---|
| `templates/base.html` | page frame: SIMULATED banner, nav, disclaimer footer |
| `templates/registration/login.html` | login |
| `templates/dashboard/` | dashboard (`index.html`, `_alert_actions.html`, `_herd_alert.html`), animal page (`animal.html`), alert page (`alert.html`), `feedback.html`, `outbreak.html`, phone view `mobile.html` |
| `templates/viewer3d/index.html` | illustrations and 3D models |
| `static/css/app.css` | all styles |
| `static/js/` | `dashboard-map.js` (Leaflet map with pastures), `outbreak-map.js`, `animal-charts.js` (Chart.js curves), `viewer3d.js` (image zoom), `structure-viewer.js` (main 3D viewer), `pwa.js` (service worker registration) |
| `static/pwa/` | `sw.js` (service worker, served at `/sw.js`), app icons |
| `static/vendor/` | Leaflet, Chart.js, model-viewer (see [static/vendor/README.md](static/vendor/README.md)) |

Templates link the app's own CSS and JS with `{% asset 'js/…' %}` (tag in
`backend/dashboard/templatetags/assets.py`): it adds `?v=<file modification time>` so a browser
always loads the edited file instead of an old cached one.

## Pages

Server-rendered Django templates + small plain-JavaScript files; no build step, no npm at run
time. Libraries are vendored in `static/vendor/` (versions, licences, checksums in
[static/vendor/README.md](static/vendor/README.md)).

| URL | Page | Login |
|---|---|---|
| `/` | **Dashboard**: herd warning banner, animals to examine (open alerts, status buttons allowed by the user's role, note), animals outside the pasture, collars to check, herd map (pastures dashed; red = to examine, violet = outside, gold = collar problem), herd table with latest values | yes |
| `/m/` | **Phone view**: herd warning, animals to examine, outside the pasture, collars to check; large rows, refreshes every minute. Installable ("Add to Home screen"); the last loaded pages stay readable offline | yes |
| `/outbreak/?days=7\|30\|90` | **Outbreak map**: alerts of the period by outcome (confirmed by lab, positive result, open, handled, false alarm) and the herd warnings | yes |
| `/feedback/` | **AI feedback**: closed alerts by outcome and by reason, lab results; says when there are too few to judge | yes |
| `/herd-alerts/<id>/close/` | POST only: close a herd warning (vet) | yes |
| `/manifest.webmanifest`, `/sw.js` | PWA manifest and service worker | no |
| `/animals/<tag>/?days=1\|3\|14` | **Animal**: temperature, activity, heart-rate curves (Chart.js), alert openings as dashed lines, alert history with who changed what | yes |
| `/alerts/<id>/` | **Alert page**: reasons, status buttons, history (opening, SMS, status changes) and **lab follow-up**: record a sample, enter the lab result, upload lab images / PDF reports (images open in the zoom viewer) | yes |
| `/alerts/<id>/status/` | POST only: status change (new → examining → resolved / false alarm / confirmed by lab — the last one only after a positive lab result), recorded in `AlertEvent` | yes |
| `/lab/files/<id>/` | a lab file, for logged-in users only (`?download=1` to download) | yes |
| `/api/dashboard/animals/`, `/api/dashboard/animals/<tag>/series/` | JSON for the map (refreshed every 30 s) and the curves | yes |
| `/3d/` | **3D structure viewer** for the first catalog model with details (FMDV capsid): full / cut-away views, protein highlight, labels on symmetry axes and the VP1 G-H loop, auto-rotate, reset, image download, full screen; `?view=cutaway` and `?rotate=0` in the URL. Below: **illustrations and other models** (images zoom with wheel, pinch, double-tap, + / −, drag) | no |
| `/3d/files/<file>` | serves only files listed in the catalog (SVG with a sandbox policy) | no |
| `/accounts/login/` | login (accounts created by an admin) | — |

- Every logged-in user sees every page; buttons and forms appear only for the user's role
  (farmer: start examining; vet: everything; lab: results and files). The server checks the
  permission again on each POST. Every change records user, time and note.
- Service worker: pages are network first, with the last copy shown offline (phone view, alert
  pages, dashboard only); API calls and lab files are never cached; cached pages are deleted
  on the login page (after logout).
- A **SIMULATED** banner (and SIM chips) appear whenever displayed data is simulated.
- Every page ends with: "This system detects anomalies… It does not make a diagnosis".
- Map tiles: CARTO Dark Matter basemap (OpenStreetMap data; free for non-commercial use), internet needed.
  The volunteer-run tile.openstreetmap.org servers returned "Access blocked" in the browser. Offline, the markers show on a blank background.
- Checked: pages, APIs and static files return 200 with real simulator data (2026-12-24);
  JavaScript syntax checked with Node. `/3d/` rendered in headless Chrome (software WebGL):
  both views, labels and the side panel display correctly. 2026-12-27: new pages checked live
  over HTTP as the `demo` vet (herd warning, fence alert, battery low, outbreak data, manifest,
  service worker). **Not checked yet**: the dashboard and new pages in a browser, clicks on the
  3D toolbar and legend, PWA install and offline mode on a phone.
