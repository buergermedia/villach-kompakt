/* Villach kompakt – Offline-Speicher.
   Immer zuerst aus dem Netz laden (damit Menüs & News aktuell sind); nur ohne Verbindung
   wird der zuletzt geladene Stand aus dem Zwischenspeicher gezeigt. */
const CACHE = "vik-v2";
const SHELL = ["./", "index.html", "style.css", "app.js", "thema.js", "icons.svg", "fonts/atkinson-next.woff2", "fonts/atkinson-next-ext.woff2", "impressum.html", "manifest.webmanifest", "icon.svg", "icon-180.png", "icon-192.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;   // fremde Seiten/Bilder nicht anfassen
  e.respondWith(
    fetch(req)
      .then((res) => {
        if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }
        return res;
      })
      .catch(() => caches.match(req, { ignoreSearch: true })
        .then((hit) => hit || (req.mode === "navigate" ? caches.match("index.html") : Response.error())))
  );
});
