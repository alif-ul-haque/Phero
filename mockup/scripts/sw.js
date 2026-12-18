/* Keeps the app itself on the phone, so it opens with a weak signal or none (FE-09,
   NFR-PERF-05). The build fills in the list of files. Drop-offs, photos and money are never kept
   here: they always come from the server. */

const FILES = __FILES__;
const CACHE = "phero-__VERSION__";
const kept = (what) => caches.match(what, { ignoreVary: true });

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(["/", ...FILES])));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((names) => Promise.all(names.filter((n) => n.startsWith("phero-") && n !== CACHE).map((n) => caches.delete(n)))),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return; // API, map, fonts elsewhere
  if (request.mode === "navigate") {
    // Always the newest version when there is a connection
    event.respondWith(fetch(request).catch(() => kept("/")));
  } else if (url.pathname.startsWith("/assets/")) {
    // The name of these files changes with their content, so a kept copy is never old
    event.respondWith(kept(request).then((copy) => copy ?? fetch(request)));
  } else {
    event.respondWith(fetch(request).catch(async () => (await kept(request)) ?? Response.error()));
  }
});
