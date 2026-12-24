// Herd map: latest position of each animal, red = to examine. Refreshes every 30 s.
(function () {
  "use strict";
  const el = document.getElementById("map");
  if (!el || !window.L) return;
  const statusEl = document.getElementById("map-status");
  const map = L.map(el, { scrollWheelZoom: false });
  // CARTO basemap (OpenStreetMap data). The volunteer-run tile.openstreetmap.org
  // servers block apps that do not meet their tile usage policy.
  L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {
    maxZoom: 19,
    subdomains: "abcd",
    referrerPolicy: "strict-origin-when-cross-origin",
    attribution:
      '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors ' +
      '&copy; <a href="https://carto.com/attributions">CARTO</a>',
  }).addTo(map);
  map.setView([0, 0], 2);
  const layer = L.layerGroup().addTo(map);
  let fitted = false;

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
      const data = await resp.json();
      layer.clearLayers();
      const points = [];
      for (const a of data.animals) {
        const p = a.last;
        if (p.lat === null || p.lon === null) continue;
        points.push([p.lat, p.lon]);
        const url = el.dataset.animalUrl.replace("TAG", encodeURIComponent(a.tag));
        L.circleMarker([p.lat, p.lon], {
          radius: a.has_open_alert ? 10 : 7,
          color: a.has_open_alert ? "#b42318" : "#1f6f43",
          fillColor: a.has_open_alert ? "#f04438" : "#32a467",
          fillOpacity: 0.85,
          weight: 2,
        })
          .bindTooltip("#" + esc(a.tag), { permanent: a.has_open_alert, direction: "top" })
          .bindPopup(
            `<strong><a href="${url}">#${esc(a.tag)} ${esc(a.name)}</a></strong>` +
              (a.simulated ? ' <span class="chip sim">SIMULATED</span>' : "") +
              (a.has_open_alert ? '<br><strong class="txt-alert">To examine</strong>' : "") +
              `<br>Last seen: ${esc(p.ts ? p.ts.replace("T", " ").slice(0, 16) + " UTC" : "never")}` +
              `<br>Temp: ${fmt(p.temp_c, 1, " °C")} · Activity: ${fmt(p.activity, 3, " g")}` +
              `<br>Heart rate: ${fmt(p.heart_rate, 0, " bpm")} · Battery: ${fmt(p.battery_pct, 0, " %")}` +
              `<br>Position: ${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}`
          )
          .addTo(layer);
      }
      if (points.length && !fitted) {
        map.fitBounds(points, { padding: [30, 30], maxZoom: 16 });
        fitted = true;
      }
      statusEl.textContent = points.length
        ? `· updated ${new Date().toLocaleTimeString()}`
        : "· no position received yet";
    } catch (err) {
      statusEl.textContent = "· update failed (" + err.message + ")";
    }
  }

  refresh();
  setInterval(refresh, 30000);
})();
