// Examination guide on the 3D cow (vet guide and farmer check): click a zone -> its checklist
// opens, the zone is highlighted and the camera zooms on it; ticking a sign (vet) or answering a
// question (farmer) refreshes the result from the server (same code as the recorded result).
// Works without JS: the form still records the examination.
(function () {
  "use strict";
  const form = document.getElementById("exam-form");
  const cow = document.getElementById("cow");
  const box = document.getElementById("assessment");
  if (!form || !box) return;

  const DIM = [0.42, 0.44, 0.5, 1];
  const orig = new WeakMap();
  let zoneMaterial = null;

  function highlight(material) {
    zoneMaterial = material;
    if (!cow || !cow.model) return;
    for (const m of cow.model.materials) {
      if (!orig.has(m)) orig.set(m, Array.from(m.pbrMetallicRoughness.baseColorFactor || [1, 1, 1, 1]));
      const on = !material || m.name === material;
      m.pbrMetallicRoughness.setBaseColorFactor(on ? orig.get(m) : DIM);
    }
  }

  function openZone(zone) {
    document.querySelectorAll(".zone-group").forEach((d) => { d.open = d.dataset.zone === zone; });
    document.querySelectorAll(".zone-spot").forEach((h) => h.classList.toggle("open", h.dataset.zone === zone));
    const group = document.getElementById("zone-" + zone);
    if (group) group.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  // Zoom: bring the camera close to a zone, looking at it from the side its label faces.
  const HOME = cow ? { orbit: cow.getAttribute("camera-orbit"), target: "auto auto auto" } : null;
  const nums = (s) => (s || "").split(/\s+/).map(parseFloat);
  function zoomTo(spot) {
    if (!cow) return;
    if (!spot) {
      cow.cameraTarget = HOME.target;
      cow.cameraOrbit = HOME.orbit;
    } else {
      const [x, y, z] = nums(spot.dataset.position);
      const [nx, ny, nz] = nums(spot.dataset.normal);
      const theta = Math.atan2(nx, nz) * 180 / Math.PI;
      const phi = Math.min(110, Math.max(35, Math.acos(Math.max(-1, Math.min(1, ny))) * 180 / Math.PI));
      cow.cameraTarget = `${x}m ${y}m ${z}m`;
      cow.cameraOrbit = `${theta.toFixed(1)}deg ${phi.toFixed(1)}deg 38%`;
    }
    const reset = document.getElementById("view-whole");
    if (reset) reset.hidden = !spot;
  }

  if (cow) {
    cow.querySelectorAll(".zone-spot").forEach((h) => {
      h.addEventListener("click", (e) => {
        e.preventDefault();
        e.stopPropagation();
        const same = h.classList.contains("open");
        openZone(same ? null : h.dataset.zone);
        highlight(same ? null : h.dataset.material);
        zoomTo(same ? null : h);
      });
    });
    const reset = document.getElementById("view-whole");
    if (reset) reset.addEventListener("click", () => { openZone(null); highlight(null); zoomTo(null); });
    cow.addEventListener("load", () => {
      highlight(zoneMaterial);
      const loading = cow.querySelector(".mv-loading");
      if (loading) loading.classList.add("done");
    });
    cow.addEventListener("progress", (e) => {
      const bar = document.getElementById("mv-progress");
      if (bar) bar.style.width = Math.round(e.detail.totalProgress * 100) + "%";
    });
    cow.addEventListener("error", () => {
      const t = cow.querySelector(".mv-loading-text");
      if (t) t.textContent = "The 3D cow could not be loaded (WebGL needed). The checklist still works.";
    });
  }
  document.querySelectorAll(".zone-group > summary").forEach((s) => {
    s.addEventListener("click", () => {
      const d = s.parentElement;
      if (!d.open) {   // about to open
        const spot = cow && cow.querySelector(`.zone-spot[data-zone="${d.dataset.zone}"]`);
        highlight(spot ? spot.dataset.material : null);
        zoomTo(spot);
      }
    });
  });

  // Number of ticked signs per zone, on the cow labels and the checklist headings.
  function counts() {
    const n = {};
    form.querySelectorAll(".zone-group").forEach((g) => {
      // vet: ticked signs; farmer: questions answered "yes"
      n[g.dataset.zone] = g.querySelectorAll("input[name=signs]:checked, input[type=radio][value=yes]:checked").length;
    });
    document.querySelectorAll("[data-count-for]").forEach((el) => {
      const k = n[el.dataset.countFor] || 0;
      el.textContent = k ? `${k} seen` : "";
    });
  }

  let pending = null;
  function refresh() {
    counts();
    clearTimeout(pending);
    pending = setTimeout(async () => {
      try {
        const resp = await fetch(form.dataset.assess, {
          method: "POST", body: new FormData(form), headers: { Accept: "application/json" },
        });
        if (!resp.ok || !(resp.headers.get("content-type") || "").includes("application/json")) {
          throw new Error("HTTP " + resp.status);
        }
        box.innerHTML = (await resp.json()).html;
      } catch (err) {
        box.querySelector("h2").insertAdjacentHTML("afterend",
          '<p class="error">Could not update the list (' + String(err.message).replace(/[<>&]/g, "") +
          "). Record the examination to see it.</p>");
      }
    }, 150);
  }
  form.addEventListener("change", (e) => {
    if (e.target.name === "signs" || e.target.name.startsWith("q_")) refresh();
  });
  counts();
})();
