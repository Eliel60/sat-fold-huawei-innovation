// Small helpers for the farmer pages: one-time welcome box, "are you sure?" on buttons that
// close an alert, and smart auto-refresh on the phone page. Works without JS too.
(function () {
  "use strict";
  const KEY = "lm-welcome-seen";

  function seen() {
    try { return localStorage.getItem(KEY) === "1"; } catch (e) { return true; }
  }
  function setSeen(value) {
    try { value ? localStorage.setItem(KEY, "1") : localStorage.removeItem(KEY); } catch (e) { /* private mode */ }
  }

  const box = document.getElementById("welcome");
  if (box && !seen()) box.hidden = false;
  document.addEventListener("click", function (ev) {
    const close = ev.target.closest("[data-welcome-close]");
    if (close) {
      setSeen(true);
      if (box) box.hidden = true;
      return;
    }
    const reset = ev.target.closest("[data-welcome-reset]");
    if (reset) {
      setSeen(false);
      reset.textContent = "Done: it will show on the home page";
      return;
    }
  });
  document.addEventListener("submit", function (ev) {
    const btn = ev.submitter && ev.submitter.closest("button[data-confirm]");
    if (btn && !window.confirm(btn.getAttribute("data-confirm"))) ev.preventDefault();
  });

  // Phone view refresh: skip while offline, hidden, or while a user is typing/opening a note.
  const refresher = document.querySelector("[data-auto-refresh]");
  const seconds = refresher ? Number(refresher.dataset.autoRefresh) : 0;
  if (seconds > 0) {
    setInterval(function () {
      if (document.hidden || navigator.onLine === false) return;
      const active = document.activeElement;
      if (active && /^(INPUT|TEXTAREA|SELECT)$/.test(active.tagName)) return;
      if (document.querySelector("details.add-note[open]")) return;
      window.location.reload();
    }, seconds * 1000);
  }
})();
