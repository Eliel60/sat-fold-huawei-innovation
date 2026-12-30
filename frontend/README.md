# frontend/ — templates, CSS, JavaScript

> Status (2026-12-27): **implemented** — home page ("My cows"), help, animal
> and alert pages, login, `/3d/` cow guide, `/3d/virus/` viewer. Farmer pages use plain words (see below).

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
| `templates/dashboard/` | home (`index.html`), shared parts `_alert_actions.html` (plain buttons), `_welcome.html` (one-time welcome box), `map.html` (map page), `_cow_rows.html` ("My cows" rows), `_health_history.html` and `_treatment_form.html` (treatments, also on the animal page), `help.html`, animal page (`animal.html`), alert page (`alert.html`), `feedback.html`, `outbreak.html` |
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
| `/` | **Home**: one-time welcome box, then **My cows**, one row per cow like a table: her tag and name (the farmer writes it: "Give her a name" / "Change name"), "Needs a check →" (opens her open alert) or "Fine", then four boxes: **temperature**, **heart rate**, **movement** (latest reading; a box turns orange with "Higher / Lower than her normal" when her open alert names that measure) and **"Where is she?"**, which opens the map page centred on her with her details open. Under each row, **"See more"**: treated before or not, each treatment (day, what she had, what the vet gave, the vet's name) and what the vet found on closed alerts, "Write down a treatment", a link to her page. On a phone the name is on top and the four boxes in one row below. No map on Home since 2026-12-30 (it is on `/map/`) | yes |
| `/map/?cow=<tag>` | **Map** ("Where the cows are"): pastures dashed; red = needs a check, violet = outside, gold = collar problem; refreshes every 30 s. With `?cow=` (from "Where is she?") it centres on her and opens her details; "← My cows" goes back to her row | yes |
| `/m/` | Removed on 2026-12-30 (it was the "What to do now" list): redirects to Home so a phone app installed from it still opens. Each alert is opened from "Needs a check →" on Home | yes |
| `/help/` | **Help**: what the system does, the list levels, each button, who does what, words you may see | yes |
| `/outbreak/?days=7\|30\|90` | **Outbreak map**: alerts of the period by outcome (the vet found an illness, open, fine now, false alarm) and the herd warnings | yes |
| `/feedback/` | **AI feedback** (staff): four headline numbers (alerts, closed, false-alarm rate, the vet found an illness); "How the closed alerts ended" as one share bar (red = the vet found an illness, blue = fine now, gray = false alarm; colours checked with the dataviz palette validator on the dark panels; hover a part for its count) with a legend and a meter "labels collected / 30"; "By reason" table in plain words with a false-alarm bar per row; the learning loop (cases, per disease meters towards 10 positive / 10 negative / 50 cases, rules against what the vet found); the export and training commands. Empty states say what will appear | yes |
| `/herd-alerts/<id>/close/` | POST only: close a herd warning (farmer) | yes |
| `/manifest.webmanifest`, `/sw.js` | PWA manifest and service worker | no |
| `/animals/<tag>/?days=1\|3\|14` | **Animal**: temperature, activity, heart-rate curves (Chart.js), alert openings as dashed lines, **Treatments** (same list and form as "See more" on Home), alert history with who changed what | yes |
| `/alerts/<id>/` | **Alert page**: the reasons as a sentence, how long, "Show where she was", the farmer check and the messages sent to the vet, plain buttons, **"The vet came: write what the vet found"** (closes the alert with the vet's words; when they name foot-and-mouth disease a "See the virus in 3D" link to `/3d/virus/?alert=<id>` appears), technical details folded (score, raw reasons), history (opening, SMS, status changes) | yes |
| `/alerts/<id>/exam/` | **Farmer check** (any logged-in user; the farmer role saves it, others can look): the realistic 3D cow (`/exam/cow.glb?v=<file time>`; "Cow" by Stephengury, CC BY 4.0, credited under it) with 7 zones to click (clicking a zone opens its questions, highlights it and zooms on it; "Whole cow" goes back), "What the collar's AI saw" in plain words, then questions part by part (how to look, Yes / No / Not sure; collar-measured answers filled in). Under 9 questions, **"Does it look like this?"** opens example photos of real cases (13 photos from Wikimedia Commons in `static/img/signs/`, author and licence under each, list in [CREDITS.md](static/img/signs/CREDITS.md)). Each answer refreshes **What to do**: "Call the vet now" (blisters, drooling with limping, several animals, young calves dying), "Call the vet today" or "Watch her", with the steps meanwhile (keep animals on the farm, hygiene) and a message for the vet with "Call the vet" and "Send this by SMS" buttons (`VET_PHONE`). Never a disease name as the answer. "Save my check" stores it, moves a new alert to "being checked" and, for "now" and "today", **tells the vet automatically by SMS and e-mail** (the page says so before saving; afterwards "The vet has been told…" or "Could not tell the vet…: call the vet yourself"); the alert page shows the check and each message sent | yes |
| `/alerts/<id>/status/` | POST only: status change (new → examining → resolved / false alarm / the vet found an illness — the last one needs `finding`, what the vet found), recorded in `AlertEvent` | yes |
| `/api/dashboard/animals/`, `/api/dashboard/animals/<tag>/series/` | JSON for the map (refreshed every 30 s) and the curves | yes |
| `/3d/` | **Cow guide** (menu "Cow guide", for farmers): the realistic 3D cow (author credited under it) with its 7 parts; clicking a part zooms on it and shows how to look, the signs to look for (those enough on their own marked "call the vet now") and example photos; below, the cows to check now (5 at most, the rest on Home) with a "Check her" button to their farmer check. Nothing is saved on this page | yes |
| `/3d/virus/` | **3D structure viewer** for the first catalog model with details (FMDV capsid), lit by a studio light (`static/img/studio-env.hdr`, see [assets/3d/README.md](../assets/3d/README.md)): full / cut-away views, protein highlight, labels on symmetry axes and the VP1 G-H loop, auto-rotate, reset, image download, full screen; `?view=cutaway` and `?rotate=0` in the URL; `?alert=<id>` (logged in) adds a link back to that cow's alert. Any other catalog entry appears below as a gallery (images zoom with wheel, pinch, double-tap, + / −, drag); today the catalog holds only the capsid, so there is no gallery | no |
| `/3d/files/<file>` | serves only files listed in the catalog (SVG with a sandbox policy) | no |
| `/accounts/login/` | login (accounts created by an admin) | — |

- Plain words for farmers (`backend/dashboard/plain.py`): reasons become a sentence ("Her
  temperature is higher than her normal."), one reason per measurement, at most 3, "staying close
  to the others" left out unless it is the only one; statuses read "Not checked yet", "Being
  checked", "Done: she is fine", "False alarm", "The vet found an illness"; buttons read "I'm checking her",
  "She is fine now", "False alarm", and a folded form "The vet came: write what the vet found" (with "What the vet gave" and the vet's name, kept as a treatment in her records). Buttons that close an alert ask to confirm.
- The menu shows Home, Cow guide and Help to everyone; Outbreak map, and AI feedback only to staff
  accounts (the pages stay reachable by URL for any logged-in user).
- **On a phone** (screen 640 px wide or less): the header is one line (name and "Log out"); Home,
  Cow guide and Help move to a **tab bar at the bottom** of the screen ("My cows", "Cow guide",
  "Help"), within reach of the thumb; the SIMULATED banner is one short line. On the farmer check
  and the cow guide, a row of **part buttons** (Mouth, Nose, Eyes, Feet, Udder, Rear, Whole body;
  each shows how many signs were seen there) opens a part without aiming at the 3D cow; on the
  cow only the chosen part's label is shown, so labels do not cover each other. The questions
  follow the page (no small scrolling box) and **"Save my check" stays at the bottom** of the
  screen with the current answer ("Call the vet today"…) next to it. Answer buttons are at least
  46 px high. The tab bar is placed outside the header: a fixed bar inside the header (which
  has a blur filter) would stick to the header instead of the screen bottom.
- Every logged-in user sees every page; buttons and forms appear only for the user's role
  (one role, farmer: check, close alerts and the herd warning, save the farmer check, name a cow,
  write down a treatment; the vet and
  the lab have no account). The server checks the
  permission again on each POST. Every change records user, time and note.
- Service worker: pages are network first, with the last copy shown offline (home and alert
  pages only; cache `lm-pages-v3`); API calls are never cached; cached pages are deleted
  on the login page (after logout).
- A **SIMULATED** banner (and SIM chips) appear whenever displayed data is simulated.
- Every page ends with: "This system detects anomalies and helps the farmer check the animal and tell the vet; it never makes a diagnosis".
- Map tiles (`static/js/basemap.js`, used by `/map/` and `/outbreak/`), **no API key**:
  - **Without internet** (LoRa collars, farm server on the farm): the **farm map saved on the
    server** is always drawn at the bottom: `data/maps/farm.pmtiles` (outside Git), an
    OpenStreetMap extract of the farm area made once by `python backend\manage.py download_offline_map`
    (Protomaps build, ODbL, credit shown), served by `/map/farm.pmtiles` (login, HTTP Range) and
    drawn by protomaps-leaflet. When the internet tiles fail, a note says "No internet: showing the
    farm map saved on this server". In rural Namibia OpenStreetMap holds mostly roads and tracks,
    so this map is plain; the cows, pastures and legend are the same.
  - **With internet**: Esri ArcGIS Online public tiles on top: "Satellite (internet)" (World
    Imagery with place names, default) or "Map (internet)" (World Street Map); "Farm map only"
    shows the offline map alone. Switch in the top-right corner; attribution in the map corner.
  - Checked 2026-12-30 in headless Edge with every internet host blocked (only the local server
    reachable): `/map/` and `/outbreak/` show the farm map, the cows and the note.
  - Since 2026-12-30 the CARTO basemap answers with "API KEY
  REQUIRED" tiles, and the volunteer-run tile.openstreetmap.org servers answer "Access blocked", so
  neither is used. Esri's terms apply: check them before commercial use (a Huawei Map Kit / Petal
  Maps layer would need an API key from a Huawei account).
- Checked: pages, APIs and static files return 200 with real simulator data (2026-12-24);
  JavaScript syntax checked with Node. `/3d/virus/` rendered in headless Chrome (software WebGL):
  both views, labels and the side panel display correctly. 2026-12-27: new pages checked live
  over HTTP as the `demo` vet (herd warning, fence alert, battery low, outbreak data, manifest,
  service worker). Later that day: home, phone (412 px wide), help and alert pages rendered in
  headless Edge as a farmer and as the vet. 2026-12-30: farmer check, cow guide and home rendered 390 px wide in headless Edge (part button
  clicked, one answer given). **Not checked yet**: real clicks in a browser (the
  welcome box and "are you sure?" prompts are only covered by reading the code), clicks on the 3D
  toolbar and legend, PWA install and offline mode on a phone.
