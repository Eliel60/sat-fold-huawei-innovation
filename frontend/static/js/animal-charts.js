// Curves of one animal: temperature, activity, heart rate. Alert openings as dashed lines.
(function () {
  "use strict";
  const root = document.getElementById("charts");
  const statusEl = document.getElementById("chart-status");
  if (!root || !window.Chart) return;

  const styles = getComputedStyle(document.documentElement);
  const token = (name) => styles.getPropertyValue(name).trim();

  // Read chart colours from CSS tokens (single source of truth in app.css).
  Chart.defaults.color = token("--viz-text");
  Chart.defaults.borderColor = token("--viz-grid");
  const ALERT_LINE_COLOR = token("--viz-alert-line");

  const SERIES = [
    { key: "temp_c", color: token("--viz-temp"), digits: 1 },
    { key: "activity", color: token("--viz-activity"), digits: 3 },
    { key: "heart_rate", color: token("--viz-hr"), digits: 0 },
  ];

  function timeLabel(ms, withDate) {
    const d = new Date(ms);
    const hm = d.toISOString().slice(11, 16);
    return withDate ? d.toISOString().slice(5, 10) + " " + hm : hm;
  }

  // Draws a dashed vertical line at each alert opening.
  const alertLines = {
    id: "alertLines",
    afterDatasetsDraw(chart, _args, opts) {
      const { ctx, chartArea, scales } = chart;
      ctx.save();
      ctx.strokeStyle = ALERT_LINE_COLOR;
      ctx.setLineDash([6, 4]);
      ctx.lineWidth = 1.5;
      for (const t of opts.times || []) {
        const x = scales.x.getPixelForValue(t);
        if (x < chartArea.left || x > chartArea.right) continue;
        ctx.beginPath();
        ctx.moveTo(x, chartArea.top);
        ctx.lineTo(x, chartArea.bottom);
        ctx.stroke();
      }
      ctx.restore();
    },
  };

  fetch(root.dataset.api, { headers: { Accept: "application/json" } })
    .then((r) => {
      if (!r.ok) throw new Error("HTTP " + r.status);
      if (r.redirected || !(r.headers.get("content-type") || "").includes("application/json")) {
        throw new Error("session expired — please log in again");
      }
      return r.json();
    })
    .then((data) => {
      const pts = data.points;
      const multiDay = data.days > 1;
      for (const s of SERIES) {
        const values = pts.map((p) => ({ x: p.t, y: p[s.key] }));
        new Chart(document.getElementById("chart-" + s.key), {
          type: "line",
          data: {
            datasets: [{
              data: values,
              borderColor: s.color,
              backgroundColor: s.color,
              borderWidth: 1.5,
              pointRadius: values.length > 300 ? 0 : 2,
              spanGaps: false,
            }],
          },
          options: {
            animation: false,
            maintainAspectRatio: false,
            parsing: false,
            interaction: { mode: "nearest", intersect: false, axis: "x" },
            plugins: {
              legend: { display: false },
              alertLines: { times: data.alerts },
              tooltip: {
                callbacks: {
                  title: (items) => timeLabel(items[0].parsed.x, true) + " UTC",
                  label: (item) => (item.parsed.y == null ? "—" : item.parsed.y.toFixed(s.digits)),
                },
              },
            },
            scales: {
              x: {
                type: "linear",
                ticks: { maxTicksLimit: 8, callback: (v) => timeLabel(v, multiDay) },
              },
              y: { ticks: { maxTicksLimit: 6 } },
            },
          },
          plugins: [alertLines],
        });
      }
      const simulated = pts.some((p) => p.simulated);
      statusEl.textContent = pts.length
        ? `${pts.length} measurements over ${data.days} day(s), times in UTC` + (simulated ? " — SIMULATED data" : "")
        : "No measurement in this period.";
    })
    .catch((err) => {
      statusEl.textContent = "Could not load the measurements (" + err.message + ").";
    });
})();
