// Small helpers for the farmer pages: one-time welcome box, and "are you sure?" on buttons
// that close an alert. Works without it: the page is still usable, just with no confirmation.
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
    const btn = ev.target.closest("button[data-confirm]");
    if (btn && !window.confirm(btn.getAttribute("data-confirm"))) ev.preventDefault();
  });
})();
