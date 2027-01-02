const CACHE_NAME = "kerala-transit-static-v10";
const STATIC_FILES = new Set([
  "",
  "index.html",
  "style.css",
  "app.js",
  "manifest.json",
  "saathi_transit_logo.png"
]);

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) =>
        cache.addAll([
          "./",
          "./index.html",
          "./style.css",
          "./app.js",
          "./manifest.json",
          "./saathi_transit_logo.png"
        ])
      )
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((cacheNames) =>
        Promise.all(
          cacheNames
            .filter(
              (cacheName) =>
                cacheName.startsWith("kerala-transit-static-") &&
                cacheName !== CACHE_NAME
            )
            .map((cacheName) => caches.delete(cacheName))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const requestUrl = new URL(request.url);
  const scopeUrl = new URL(self.registration.scope);
  if (request.method !== "GET" || requestUrl.origin !== scopeUrl.origin) {
    return;
  }

  const relativePath = requestUrl.pathname.startsWith(scopeUrl.pathname)
    ? requestUrl.pathname.slice(scopeUrl.pathname.length)
    : null;
  if (relativePath === null || !STATIC_FILES.has(relativePath)) {
    return;
  }

  event.respondWith(
    caches.match(request).then((cachedResponse) => {
      if (cachedResponse) {
        return cachedResponse;
      }
      return fetch(request).catch((error) => {
        if (request.mode === "navigate") {
          return caches.match("./index.html").then((fallback) => {
            if (fallback) {
              return fallback;
            }
            throw error;
          });
        }
        throw error;
      });
    })
  );
});
