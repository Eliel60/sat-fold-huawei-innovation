// Outbreak map: alerts of the period, coloured by what came of them.
(function () {
  "use strict";
  const el = document.getElementById("outbreak-map");
  if (!el || !window.L) return;
  const statusEl = document.getElementById("outbreak-status");
  const styles = getComputedStyle(document.documentElement);
  const token = (name) => styles.getPropertyValue(name).trim();
  const PASTURE_COLOR = token("--map-pasture");
  const COLORS = {
    confirmed: [token("--map-confirmed-ring"), token("--map-confirmed-fill"), 11],
    positive: [token("--map-positive-ring"), token("--map-positive-fill"), 9],
    open: [token("--map-open-ring"), token("--map-open-fill"), 9],
    resolved: [token("--map-resolved-ring"), token("--map-resolved-fill"), 7],
    false_alarm: [token("--map-false-ring"), token("--map-false-fill"), 6],
  };
  const FALLBACK_COLOR = [token("--map-false-ring"), token("--map-false-fill"), 7];
  const LABEL = { confirmed: "Confirmed by lab", positive: "Positive lab result", open: "Open alert",
    resolved: "Handled by vet", false_alarm: "False alarm" };
  const map = L.map(el, { scrollWheelZoom: false });
  L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
    maxZoom: 19, subdomains: "abcd", referrerPolicy: "strict-origin-when-cross-origin",
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors ' +
      '&copy; <a href="https://carto.com/attributions">CARTO</a>',
  }).addTo(map);
  map.setView([0, 0], 2);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  fetch(el.dataset.api, { headers: { Accept: "application/json" } })
    .then((r) => {
      if (!r.ok) throw new Error("HTTP " + r.status);
      if (r.redirected || !(r.headers.get("content-type") || "").includes("application/json")) {
        throw new Error("session expired — please log in again");
      }
      return r.json();
    })
    .then((data) => {
      const pts = [];
      for (const p of data.pastures) {
        L.polygon(p.polygon, { color: PASTURE_COLOR, weight: 1, fillOpacity: 0.05 }).bindTooltip(esc(p.name)).addTo(map);
        p.polygon.forEach((c) => pts.push(c));
      }
      // Draw the least important first, so confirmed cases stay on top.
      const order = ["false_alarm", "resolved", "open", "positive", "confirmed"];
      data.alerts.sort((a, b) => order.indexOf(a.outcome) - order.indexOf(b.outcome));
      for (const a of data.alerts) {
        const [ring, fill, r] = COLORS[a.outcome] || FALLBACK_COLOR;
        pts.push([a.lat, a.lon]);
        const url = el.dataset.alertUrl.replace("/0/", "/" + a.id + "/");
        L.circleMarker([a.lat, a.lon], { radius: r, color: ring, fillColor: fill, fillOpacity: 0.8, weight: 2 })
          .bindPopup(`<strong><a href="${url}">Alert #${a.id}</a></strong> · #${esc(a.tag)} ${esc(a.name)}` +
            (a.simulated ? ' <span class="chip sim">SIMULATED</span>' : "") +
            `<br>${esc(LABEL[a.outcome] || a.outcome)} (${esc(a.status)})` +
            `<br>Opened ${esc(a.opened_at.replace("T", " ").slice(0, 16))} UTC`)
          .addTo(map);
      }
      if (pts.length) map.fitBounds(pts, { padding: [30, 30], maxZoom: 15 });
      const n = data.alerts.length;
      statusEl.textContent = `· ${n} alert${n === 1 ? "" : "s"} with a position`;
    })
    .catch((err) => { statusEl.textContent = "· loading failed (" + err.message + ")"; });
})();
