# frontend/ — templates, CSS, JavaScript

> Status (2026-12-27): **implemented** — home page with "What to do now", phone view, help, animal
> and alert pages, login, `/3d/` viewer. Farmer pages use plain words (see below).

Server-rendered by Django: the views are in [../backend/](../backend/README.md) (apps `dashboard`
and `viewer3d`), which loads this folder through `FRONTEND_DIR` in `backend/config/settings.py`.
Nothing here is run on its own; start the backend and open http://127.0.0.1:8000/.

## Design

Calm dark field-instrument theme using a single semantic CSS design-token palette in `:root` at
the top of `static/css/app.css` (zero hardcoded colours in CSS rules or JS; map and chart scripts
read live CSS tokens via `getComputedStyle`). Deep neutral slate surfaces (`--surface-canvas`,
`--surface-panel`, `--surface-raised`, `--surface-inset`) with crisp hairline borders and muted
natural accents harmonised with the capsid proteins (steel blue for activity/links, terracotta
crimson for alerts/heart rate, sage green for normal/pastures, warm ochre for
temperature/SIMULATED, slate plum for fence/alert markers).

## Layout

| Path | Content |
|---|---|
| `templates/base.html` | page frame: SIMULATED banner, nav, disclaimer footer |
| `templates/registration/login.html` | login |
| `templates/dashboard/` | home (`index.html`), shared parts `_todo.html` ("What to do now" list), `_alert_actions.html` (plain buttons), `_welcome.html` (one-time welcome box), phone view `mobile.html`, `help.html`, animal page (`animal.html`), alert page (`alert.html`), `feedback.html`, `outbreak.html` |
| `templates/viewer3d/index.html` | illustrations and 3D models |
| `static/css/app.css` | all styles |
| `static/js/` | `dashboard-map.js` (Leaflet map with pastures), `outbreak-map.js`, `animal-charts.js` (Chart.js curves), `viewer3d.js` (image zoom), `structure-viewer.js` (main 3D viewer), `ui.js` (welcome box, "are you sure?" on closing buttons), `pwa.js` (service worker registration) |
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
| `/` | **Home**: one-time welcome box; **What to do now**: one list, most urgent first ("Act now": herd warning, cows nobody has checked; "To do": cows being checked, cows outside the pasture; "When you can": collar problems), each in a plain sentence with its buttons; "All is well" when empty. Then the map (pastures dashed; red = needs a check, violet = outside, gold = collar problem) and, folded, the table of all cows | yes |
| `/m/` | **Phone view**: the same "What to do now" list with large buttons, a "Call the vet" button when `VET_PHONE` is set; refreshes every minute. Installable ("Add to Home screen"); the last loaded pages stay readable offline | yes |
| `/help/` | **Help**: what the system does, the list levels, each button, who does what, words you may see | yes |
| `/outbreak/?days=7\|30\|90` | **Outbreak map**: alerts of the period by outcome (confirmed by lab, positive result, open, handled, false alarm) and the herd warnings | yes |
| `/feedback/` | **AI feedback**: closed alerts by outcome and by reason, lab results; says when there are too few to judge | yes |
| `/herd-alerts/<id>/close/` | POST only: close a herd warning (vet) | yes |
| `/manifest.webmanifest`, `/sw.js` | PWA manifest and service worker | no |
| `/animals/<tag>/?days=1\|3\|14` | **Animal**: temperature, activity, heart-rate curves (Chart.js), alert openings as dashed lines, alert history with who changed what | yes |
| `/alerts/<id>/` | **Alert page**: the reasons as a sentence, how long, "Show where she was", after a positive lab result for foot-and-mouth disease a "See the virus in 3D" link to `/3d/?alert=<id>`, plain buttons, technical details folded (score, raw reasons), history (opening, SMS, status changes) and **lab follow-up**: record a sample, enter the lab result, upload lab images / PDF reports (images open in the zoom viewer) | yes |
| `/alerts/<id>/exam/` (farmer) | **Farmer check**, for farmers (and vets with `?mode=farmer`): the 3D cow, "What the collar's AI saw" in plain words, then questions part by part (how to look, Yes / No / Not sure; collar-measured answers filled in). Under 9 questions, **"Does it look like this?"** opens example photos of real cases (13 photos from Wikimedia Commons in `static/img/signs/`, author and licence under each, list in [CREDITS.md](static/img/signs/CREDITS.md)). Each answer refreshes **What to do**: "Call the vet now" (blisters, drooling with limping, several animals, young calves dying), "Call the vet today" or "Watch her", with the steps meanwhile (keep animals on the farm, hygiene) and a message for the vet with "Call the vet" and "Send this by SMS" buttons (`VET_PHONE`). Never a disease name as the answer. "Save my check" stores it, moves a new alert to "being checked" and, for "now" and "today", **tells the vet automatically by SMS and e-mail** (the page says so before saving; afterwards "The vet has been told…" or "Could not tell the vet…: call the vet yourself"); the alert page shows the check and each message sent | yes |
| `/alerts/<id>/exam/` (vet) | **Examination guide** (vet, lab, staff): a 3D cow (`/exam/cow.glb`) with 7 zones to click (mouth, muzzle, eyes, feet, udder, rear, general state); clicking a zone opens its checklist, highlights it and zooms the camera on it ("Whole cow" goes back). Signs the collar measured (fever, moves less) start ticked. Each tick refreshes **What fits these signs** (`/alerts/<id>/exam/assess/`, nothing stored): compatible diseases in order, signs that do not fit, and what to do now; a blister shows "vesicular disease suspected" and the WOAH steps (report, stop movements, samples, transport, lab tests). The vet records the exam (signs, notes, the list shown); the alert page then shows its summary and an "Examination guide (3D)" button | yes |
| `/alerts/<id>/status/` | POST only: status change (new → examining → resolved / false alarm / confirmed by lab — the last one only after a positive lab result), recorded in `AlertEvent` | yes |
| `/lab/files/<id>/` | a lab file, for logged-in users only (`?download=1` to download) | yes |
| `/api/dashboard/animals/`, `/api/dashboard/animals/<tag>/series/` | JSON for the map (refreshed every 30 s) and the curves | yes |
| `/3d/` | **3D structure viewer** for the first catalog model with details (FMDV capsid), lit by a studio light (`static/img/studio-env.hdr`, see [assets/3d/README.md](../assets/3d/README.md)): full / cut-away views, protein highlight, labels on symmetry axes and the VP1 G-H loop, auto-rotate, reset, image download, full screen; `?view=cutaway` and `?rotate=0` in the URL; `?alert=<id>` (logged in) adds a link back to that cow's alert. Any other catalog entry appears below as a gallery (images zoom with wheel, pinch, double-tap, + / −, drag); today the catalog holds only the capsid, so there is no gallery | no |
| `/3d/files/<file>` | serves only files listed in the catalog (SVG with a sandbox policy) | no |
| `/accounts/login/` | login (accounts created by an admin) | — |

- Plain words for farmers (`backend/dashboard/plain.py`): reasons become a sentence ("Her
  temperature is higher than her normal."), one reason per measurement, at most 3, "staying close
  to the others" left out unless it is the only one; statuses read "Not checked yet", "Being
  checked", "Done: she is fine", "False alarm", "Confirmed by lab"; buttons read "I'm checking her",
  "She is fine now", "False alarm", "Lab confirmed it". Buttons that close an alert ask to confirm.
- The menu shows Home, Phone and Help to everyone; Outbreak map, AI feedback and 3D only to vet,
  lab and staff (the pages stay reachable by URL for any logged-in user).
- Every logged-in user sees every page; buttons and forms appear only for the user's role
  (farmer: start examining; vet: everything; lab: results and files). The server checks the
  permission again on each POST. Every change records user, time and note.
- Service worker: pages are network first, with the last copy shown offline (phone view, alert
  pages, dashboard only); API calls and lab files are never cached; cached pages are deleted
  on the login page (after logout).
- A **SIMULATED** banner (and SIM chips) appear whenever displayed data is simulated.
- Every page ends with: "This system detects anomalies and helps the vet diagnose; it never decides in their place".
- Map tiles: CARTO Dark Matter basemap (OpenStreetMap data; free for non-commercial use), internet needed.
  The volunteer-run tile.openstreetmap.org servers returned "Access blocked" in the browser. Offline, the markers show on a blank background.
- Checked: pages, APIs and static files return 200 with real simulator data (2026-12-24);
  JavaScript syntax checked with Node. `/3d/` rendered in headless Chrome (software WebGL):
  both views, labels and the side panel display correctly. 2026-12-27: new pages checked live
  over HTTP as the `demo` vet (herd warning, fence alert, battery low, outbreak data, manifest,
  service worker). Later that day: home, phone (412 px wide), help and alert pages rendered in
  headless Edge as a farmer and as the vet. **Not checked yet**: real clicks in a browser (the
  welcome box and "are you sure?" prompts are only covered by reading the code), clicks on the 3D
  toolbar and legend, PWA install and offline mode on a phone.
