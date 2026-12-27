// Main 3D structure viewer on /3d/: view variants (full / cut-away), protein highlight,
// labels (hotspots), auto-rotate, reset, snapshot, full screen, loading progress.
(function () {
  "use strict";
  const mv = document.getElementById("mv");
  const stage = document.getElementById("stage");
  if (!mv || !stage) return;

  const DIM = [0.22, 0.24, 0.3, 1];   // other proteins when one is highlighted
  const origColors = new WeakMap();
  const initialOrbit = mv.getAttribute("camera-orbit");
  const initialFov = mv.getAttribute("field-of-view");
  let highlighted = null;
  let variant = (document.querySelector(".segmented [aria-checked='true']") || {}).dataset?.variant
    || mv.dataset.variant
    || (mv.querySelector(".hotspot") || {}).dataset?.variant;
  let labelsOn = true;

  // --- Protein highlight -------------------------------------------------------------
  function applyHighlight() {
    if (!mv.model) return;
    for (const m of mv.model.materials) {
      if (!origColors.has(m)) {
        origColors.set(m, Array.from(m.pbrMetallicRoughness.baseColorFactor || [1, 1, 1, 1]));
      }
      const on = !highlighted || m.name === highlighted;
      m.pbrMetallicRoughness.setBaseColorFactor(on ? origColors.get(m) : DIM);
    }
    document.querySelectorAll(".legend-item").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.material === highlighted));
    });
  }
  document.querySelectorAll(".legend-item").forEach((b) => {
    b.addEventListener("click", () => {
      highlighted = highlighted === b.dataset.material ? null : b.dataset.material;
      applyHighlight();
    });
  });

  // --- Labels ----------------------------------------------------------------------
  function applyLabels() {
    mv.querySelectorAll(".hotspot").forEach((h) => {
      h.hidden = !labelsOn || h.dataset.variant !== variant;
    });
  }
  mv.querySelectorAll(".hotspot").forEach((h) => {
    h.addEventListener("click", (e) => {
      e.stopPropagation();
      const open = h.classList.toggle("open");
      mv.querySelectorAll(".hotspot.open").forEach((o) => { if (o !== h) o.classList.remove("open"); });
      if (open) {
        mv.autoRotate = false;
        setPressed("rotate", false);
      }
    });
  });

  // Labels on the right part of the view open to the left, so they are never cut off.
  let flipQueued = false;
  function flipLabels() {
    flipQueued = false;
    const box = stage.getBoundingClientRect();
    mv.querySelectorAll(".hotspot:not([hidden])").forEach((h) => {
      const r = h.getBoundingClientRect();
      h.classList.toggle("flip", r.left - box.left > box.width * 0.58);
    });
  }
  mv.addEventListener("camera-change", () => {
    if (!flipQueued) { flipQueued = true; requestAnimationFrame(flipLabels); }
  });

  // --- Variants (full / cut-away) --------------------------------------------------
  const radios = [...document.querySelectorAll(".segmented [role='radio']")];
  function syncRadioTabindex() {
    radios.forEach((x) => { x.tabIndex = x.getAttribute("aria-checked") === "true" ? 0 : -1; });
  }
  syncRadioTabindex();
  radios.forEach((b) => {
    b.addEventListener("click", () => {
      if (b.disabled || b.dataset.variant === variant) return;
      variant = b.dataset.variant;
      radios.forEach((x) => {
        x.setAttribute("aria-checked", String(x === b));
      });
      syncRadioTabindex();
      mv.querySelectorAll(".hotspot.open").forEach((o) => o.classList.remove("open"));
      mv.src = b.dataset.src;  // the camera stays where it is
      applyLabels();
      requestAnimationFrame(flipLabels);
      const url = new URL(location.href);
      url.searchParams.set("view", variant);
      history.replaceState(null, "", url);
    });
    b.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) return;
      const enabled = radios.filter((x) => !x.disabled);
      const idx = enabled.indexOf(b);
      if (idx < 0 || enabled.length < 2) return;
      e.preventDefault();
      const dir = (e.key === "ArrowRight" || e.key === "ArrowDown") ? 1 : -1;
      const next = enabled[(idx + dir + enabled.length) % enabled.length];
      next.focus();
      next.click();
    });
  });

  // Shareable link: /3d/?view=cutaway opens that view.
  const wanted = new URLSearchParams(location.search).get("view");
  const start = wanted && document.querySelector(`.segmented [data-variant="${CSS.escape(wanted)}"]`);
  if (start) start.click();
  // /3d/?rotate=0 or prefers-reduced-motion starts without auto-rotation.
  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (new URLSearchParams(location.search).get("rotate") === "0" || reducedMotion) {
    mv.autoRotate = false;
    mv.removeAttribute("auto-rotate");
    setPressed("rotate", false);
  }

  // --- Toolbar ----------------------------------------------------------------------
  function setPressed(action, value) {
    const b = stage.querySelector(`[data-action="${action}"]`);
    if (b) b.setAttribute("aria-pressed", String(value));
  }
  stage.querySelector(".stage-toolbar").addEventListener("click", (e) => {
    const b = e.target.closest("[data-action]");
    if (!b) return;
    const action = b.dataset.action;
    if (action === "rotate") {
      mv.autoRotate = !mv.autoRotate;
      setPressed("rotate", mv.autoRotate);
    } else if (action === "labels") {
      labelsOn = !labelsOn;
      setPressed("labels", labelsOn);
      applyLabels();
    } else if (action === "reset") {
      mv.cameraOrbit = initialOrbit;
      mv.cameraTarget = "auto auto auto";
      mv.fieldOfView = initialFov;
      highlighted = null;
      applyHighlight();
    } else if (action === "snapshot") {
      mv.toBlob({ idealAspect: false }).then((blob) => {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${mv.dataset.modelId || "model"}-${variant || "view"}.png`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      });
    } else if (action === "fullscreen") {
      if (document.fullscreenElement) document.exitFullscreen();
      else if (stage.requestFullscreen) stage.requestFullscreen();
    }
  });
  document.addEventListener("fullscreenchange", () => {
    setPressed("fullscreen", document.fullscreenElement === stage);
  });
  // Stop auto-rotation once the user takes the camera.
  mv.addEventListener("camera-change", (e) => {
    if (e.detail && e.detail.source === "user-interaction" && mv.autoRotate) {
      mv.autoRotate = false;
      setPressed("rotate", false);
    }
  });

  // --- Loading ----------------------------------------------------------------------
  const bar = document.getElementById("mv-progress");
  const loading = mv.querySelector(".mv-loading");
  mv.addEventListener("progress", (e) => {
    const p = e.detail.totalProgress;
    if (bar) bar.style.width = `${Math.round(p * 100)}%`;
    if (loading && p < 1) loading.classList.remove("done");
  });
  mv.addEventListener("load", () => {
    if (loading) loading.classList.add("done");
    applyHighlight();
    applyLabels();
    requestAnimationFrame(flipLabels);
    stage.classList.add("ready");
  });
  mv.addEventListener("error", () => {
    if (loading) {
      loading.classList.remove("done");
      loading.querySelector(".mv-loading-text").textContent =
        "The 3D model could not be loaded (WebGL needed).";
    }
  });
})();
