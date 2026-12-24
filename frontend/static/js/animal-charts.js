// Curves of one animal: temperature, activity, heart rate. Alert openings as dashed lines.
(function () {
  "use strict";
  const root = document.getElementById("charts");
  const statusEl = document.getElementById("chart-status");
  if (!root || !window.Chart) return;

  // Dark theme: light text, faint grid.
  Chart.defaults.color = "#a7b6cb";
  Chart.defaults.borderColor = "rgba(143, 180, 230, 0.15)";

  const SERIES = [
    { key: "temp_c", color: "#f0b84d", digits: 1 },
    { key: "activity", color: "#4a8fe0", digits: 3 },
    { key: "heart_rate", color: "#e5534b", digits: 0 },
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
      ctx.strokeStyle = "#c46bff";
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
      return r.json();
    })
    .then((data) => {
      const pts = data.points;
      const multiDay = data.days > 1;
      for (const s of SERIES) {
        const values = pts.filter((p) => p[s.key] !== null).map((p) => ({ x: p.t, y: p[s.key] }));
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
                  label: (item) => item.parsed.y.toFixed(s.digits),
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
