// The production build supplies revision and shell. No runtime cache writes.
const prefix = "omniflow-public-v1-";
const current = prefix + revision;
const paths = new Set(shell.map(([path]) => path));

self.addEventListener("install", (event) => {
  // One atomic batch. A changed, redirected or missing asset rejects the update.
  event.waitUntil(
    (async () => {
      const cache = await caches.open(current);
      try {
        await cache.addAll(
          shell.map(
            ([path, integrity]) =>
              new Request(path, {
                credentials: "omit",
                cache: "no-store",
                redirect: "error",
                integrity,
              }),
          ),
        );
      } catch (error) {
        await caches.delete(current);
        throw error;
      }
    })(),
  );
});

// Let the browser wait for existing workspaces to close. Never force a reload.
self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      for (const name of await caches.keys()) {
        if (name.startsWith(prefix) && name !== current) await caches.delete(name);
      }
      await self.clients.claim();
    })(),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (
    request.method !== "GET" ||
    url.origin !== self.location.origin ||
    url.search ||
    !paths.has(url.pathname) ||
    request.headers.has("authorization") ||
    request.headers.has("range")
  )
    return;
  if (url.pathname === "/" && request.mode !== "navigate") return;
  event.respondWith(
    (async () => {
      const response = await caches.match(request, { cacheName: current });
      return response || fetch(request);
    })(),
  );
});
