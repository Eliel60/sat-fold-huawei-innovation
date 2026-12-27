// Image zoom viewer: wheel, pinch (two fingers), double-click / double-tap, +/- buttons, drag to pan.
// 3D models are handled by <model-viewer> (camera-controls: rotate with mouse or finger).
(function () {
  "use strict";
  const box = document.getElementById("zoom");
  if (!box) return;
  const img = document.getElementById("zoom-img");
  const title = document.getElementById("zoom-title");
  const stage = box.querySelector(".zoom-stage");
  const MIN = 1, MAX = 8;
  let scale = 1, tx = 0, ty = 0, opener = null;
  const pointers = new Map();
  let pinchStart = null, lastTap = 0;

  function apply() {
    img.style.transform = `translate(${tx}px, ${ty}px) scale(${scale})`;
  }
  function zoomAt(factor, cx, cy) {
    const rect = stage.getBoundingClientRect();
    const px = (cx ?? rect.left + rect.width / 2) - rect.left - rect.width / 2;
    const py = (cy ?? rect.top + rect.height / 2) - rect.top - rect.height / 2;
    const next = Math.min(MAX, Math.max(MIN, scale * factor));
    const k = next / scale;
    tx = px - (px - tx) * k;
    ty = py - (py - ty) * k;
    scale = next;
    if (scale === 1) tx = ty = 0;
    apply();
  }
  function reset() {
    scale = 1; tx = ty = 0; apply();
  }
  function open(btn) {
    opener = btn;
    img.src = btn.dataset.src;
    img.alt = btn.dataset.title;
    title.textContent = btn.dataset.title;
    reset();
    box.hidden = false;
    document.body.classList.add("no-scroll");
    box.querySelector('[data-zoom="close"]').focus();
  }
  function close() {
    box.hidden = true;
    document.body.classList.remove("no-scroll");
    if (opener) opener.focus();
  }

  document.querySelectorAll(".zoom-open").forEach((b) => b.addEventListener("click", () => open(b)));
  box.addEventListener("click", (e) => {
    const action = e.target.dataset && e.target.dataset.zoom;
    if (action === "in") zoomAt(1.5);
    else if (action === "out") zoomAt(1 / 1.5);
    else if (action === "reset") reset();
    else if (action === "close") close();
  });
  document.addEventListener("keydown", (e) => {
    if (box.hidden) return;
    if (e.key === "Escape") close();
    else if (e.key === "Tab") {
      const focusables = [...box.querySelectorAll("button:not([disabled])")];
      if (!focusables.length) return;
      const first = focusables[0], last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault(); last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault(); first.focus();
      }
    }
    else if (e.key === "+" || e.key === "=") zoomAt(1.5);
    else if (e.key === "-") zoomAt(1 / 1.5);
    else if (e.key === "0") reset();
  });
  stage.addEventListener("click", (e) => {
    if (e.target === stage && scale === 1) close();
  });
  stage.addEventListener("wheel", (e) => {
    e.preventDefault();
    zoomAt(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX, e.clientY);
  }, { passive: false });
  stage.addEventListener("dblclick", (e) => (scale > 1 ? reset() : zoomAt(2.5, e.clientX, e.clientY)));

  stage.addEventListener("pointerdown", (e) => {
    stage.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      pinchStart = { d: Math.hypot(a.x - b.x, a.y - b.y), scale };
    } else if (e.pointerType === "touch") {
      const now = Date.now();
      if (now - lastTap < 300) {
        e.preventDefault();
        if (scale > 1) reset(); else zoomAt(2.5, e.clientX, e.clientY);
        lastTap = 0;
      } else {
        lastTap = now;
      }
    }
  });
  stage.addEventListener("pointermove", (e) => {
    const prev = pointers.get(e.pointerId);
    if (!prev) return;
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 2 && pinchStart) {
      const [a, b] = [...pointers.values()];
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      if (pinchStart.d <= 0) {
        pinchStart.d = d;
        return;
      }
      zoomAt((pinchStart.scale * d) / pinchStart.d / scale, (a.x + b.x) / 2, (a.y + b.y) / 2);
    } else if (pointers.size === 1 && scale > 1) {
      tx += e.clientX - prev.x;
      ty += e.clientY - prev.y;
      apply();
    }
  });
  function up(e) {
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinchStart = null;
  }
  stage.addEventListener("pointerup", up);
  stage.addEventListener("pointercancel", up);
})();
