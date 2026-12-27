// Registers the service worker (offline reading of the last pages) and shows the network state.
(function () {
  "use strict";
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
  }
  const el = document.getElementById("net-state");
  function show() {
    if (el) el.textContent = navigator.onLine ? "online" : "OFFLINE — showing the last loaded page";
  }
  window.addEventListener("online", show);
  window.addEventListener("offline", show);
  show();
})();
