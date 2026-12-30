// Herd map: latest position of each animal, red = needs a check. Refreshes every 30 s.
(function () {
  "use strict";
  const el = document.getElementById("map");
  if (!el || !window.L) return;
  const statusEl = document.getElementById("map-status");
  const styles = getComputedStyle(document.documentElement);
  const token = (name) => styles.getPropertyValue(name).trim();
  const PALETTE = {
    pasture: token("--map-pasture"),
    alert: [token("--map-alert-ring"), token("--map-alert-fill")],
    fence: [token("--map-fence-ring"), token("--map-fence-fill")],
    collar: [token("--map-collar-ring"), token("--map-collar-fill")],
    ok: [token("--map-ok-ring"), token("--map-ok-fill")],
  };
  const map = L.map(el, { scrollWheelZoom: false });
  // CARTO basemap (OpenStreetMap data). The volunteer-run tile.openstreetmap.org
  // servers block apps that do not meet their tile usage policy.
  L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
    maxZoom: 19,
    subdomains: "abcd",
    referrerPolicy: "strict-origin-when-cross-origin",
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors ' +
      '&copy; <a href="https://carto.com/attributions">CARTO</a>',
  }).addTo(map);
  map.setView([0, 0], 2);
  const pastureLayer = L.layerGroup().addTo(map);
  const layer = L.layerGroup().addTo(map);
  let fitted = false;
  const markers = {};     // tag -> marker, for "Where is she?"
  let pending = null;     // a tag asked before the first positions arrived

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }
  function fmt(v, digits, unit) {
    return v === null || v === undefined ? "—" : Number(v).toFixed(digits) + (unit || "");
  }

  async function refresh() {
    try {
      const resp = await fetch(el.dataset.api, { headers: { Accept: "application/json" } });
      if (!resp.ok) throw new Error("HTTP " + resp.status);
      if (resp.redirected || !(resp.headers.get("content-type") || "").includes("application/json")) {
        throw new Error("session expired — please log in again");
      }
      const data = await resp.json();
      const openTag = Object.keys(markers).find((t) => markers[t].isPopupOpen());
      layer.clearLayers();
      for (const t in markers) delete markers[t];
      pastureLayer.clearLayers();
      const points = [];
      const outside = new Set(data.fence_breaches || []);
      for (const p of data.pastures || []) {
        L.polygon(p.polygon, { color: PALETTE.pasture, weight: 1.5, dashArray: "6 4", fillOpacity: 0.06 })
          .bindTooltip(esc(p.name)).addTo(pastureLayer);
        p.polygon.forEach((c) => points.push(c));
      }
      for (const a of data.animals) {
        const p = a.last;
        if (p.lat === null || p.lon === null) continue;
        points.push([p.lat, p.lon]);
        const url = el.dataset.animalUrl.replace("TAG", encodeURIComponent(a.tag));
        const isOut = outside.has(a.tag);
        const collar = (a.collar_problems || []).length > 0;
        // Priority: health alert > outside pasture > collar problem > normal.
        const [ring, fill] = a.has_open_alert ? PALETTE.alert
          : isOut ? PALETTE.fence : collar ? PALETTE.collar : PALETTE.ok;
        markers[a.tag] = L.circleMarker([p.lat, p.lon], {
          radius: a.has_open_alert || isOut ? 10 : 7,
          color: ring,
          fillColor: fill,
          fillOpacity: 0.85,
          weight: 2,
        })
          .bindTooltip("#" + esc(a.tag), { permanent: a.has_open_alert || isOut, direction: "top" })
          .bindPopup(
            `<strong><a href="${url}">#${esc(a.tag)} ${esc(a.name)}</a></strong>` +
              (a.simulated ? ' <span class="chip sim">SIMULATED</span>' : "") +
              (a.has_open_alert ? '<br><strong class="txt-alert">Needs a check</strong>' : "") +
              (isOut ? "<br><strong>Outside the pasture</strong>" : "") +
              (collar ? "<br>Collar: " + esc(a.collar_problems.join(", ")) : "") +
              `<br>Last seen: ${esc(p.ts ? p.ts.replace("T", " ").slice(0, 16) + " UTC" : "never")}` +
              `<br>Temp: ${fmt(p.temp_c, 1, " °C")} · Activity: ${fmt(p.activity, 3, " g")}` +
              `<br>Heart rate: ${fmt(p.heart_rate, 0, " bpm")} · Battery: ${fmt(p.battery_pct, 0, " %")}` +
              `<br>Position: ${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}`
          )
          .addTo(layer);
      }
      if (openTag && markers[openTag]) markers[openTag].openPopup();
      if (points.length && !fitted) {
        map.fitBounds(points, { padding: [30, 30], maxZoom: 16 });
        fitted = true;
      }
      statusEl.textContent = points.length
        ? `· updated ${new Date().toLocaleTimeString()}`
        : "· no position received yet";
      if (pending) { locate(pending); pending = null; }
    } catch (err) {
      statusEl.textContent = "· update failed (" + err.message + ")";
    }
  }

  // "Where is she?" on the cow rows: go to the map, centre on her, open her details
  function locate(tag) {
    const m = markers[tag];
    if (!m) { pending = tag; return; }
    map.setView(m.getLatLng(), Math.max(map.getZoom(), 17));
    m.openPopup();
  }
  document.addEventListener("click", (ev) => {
    const btn = ev.target.closest("[data-locate]");
    if (!btn) return;
    ev.preventDefault();
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    locate(btn.dataset.locate);
  });

  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, 30000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
})();
