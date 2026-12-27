// Livestock Monitor service worker.
// - Pages: network first; if the network fails, the last copy of that page (offline reading).
//   Only the home page, phone view and alert pages are kept; caches are cleared on the login page.
// - Static files (CSS, JS, icons): cache first, refreshed in the background.
// - API calls, POSTs, admin, lab files: never cached.
const PAGES = "lm-pages-v1";
const STATIC = "lm-static-v1";
const KEEP_PAGES = [/^\/m\/$/, /^\/alerts\/\d+\/$/, /^\/$/];

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => ![PAGES, STATIC].includes(k)).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/static/")) {
    event.respondWith(
      caches.open(STATIC).then(async (cache) => {
        const hit = await cache.match(req);
        const fresh = fetch(req).then((resp) => {
          if (resp.ok) cache.put(req, resp.clone());
          return resp;
        }).catch(() => hit || new Response("Offline", { status: 503, statusText: "Offline" }));
        if (hit) {
          event.waitUntil(fresh);
          return hit;
        }
        return fresh;
      })
    );
    return;
  }
  if (req.mode === "navigate" && KEEP_PAGES.some((re) => re.test(url.pathname))) {
    event.respondWith(
      fetch(req).then((resp) => {
        // Keep only real pages (a redirect to the login page is not kept).
        if (resp.ok && !resp.redirected) {
          const copy = resp.clone();
          event.waitUntil(caches.open(PAGES).then((c) => c.put(req, copy)));
        }
        return resp;
      }).catch(async () => (await caches.match(req)) ||
        new Response("<h1>Offline</h1><p>This page was not loaded before. Reconnect and try again.</p>",
          { headers: { "Content-Type": "text/html; charset=utf-8" } }))
    );
  }
});
