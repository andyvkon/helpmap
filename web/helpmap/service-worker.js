"use strict";

// A deliberately tiny offline shell. No map, API results, query-bearing requests,
// user data, geolocation, external assets, or admin routes enter this cache.
const CACHE_PREFIX = "helpmap-public-offline-";
const released = new URL(self.location.href).searchParams.get("v");
const CACHE_NAME = CACHE_PREFIX + (/^[a-f0-9]{40}$/i.test(released || "") ? released.toLowerCase() : "v2");
const local = path => new URL(path, self.registration.scope).href;
const OFFLINE_PAGE = local("./offline.html");
const MAP_PAGE = local("./index.html");
// Fetch UI scripts and styles from the network without storing them in Cache Storage.
const PUBLIC_SCOPE = new URL(self.registration.scope);
const isLocalUi = url => url.origin === PUBLIC_SCOPE.origin &&
  url.pathname.startsWith(PUBLIC_SCOPE.pathname) &&
  /^[A-Za-z0-9._-]+\.(?:js|css)$/.test(url.pathname.slice(PUBLIC_SCOPE.pathname.length));
// A reload can carry validators on the incoming Request itself. Remove only
// HTTP cache validators for public map/UI GETs; never revalidate stale bytes.
const networkFresh = async req => {
  const headers = new Headers(req.headers);
  headers.delete("if-none-match");
  headers.delete("if-modified-since");
  const response = await fetch(req, {cache:"no-store", headers});
  // A no-store upstream request alone does not forbid the browser from
  // storing the returned response. Keep its UI copy uncacheable, too.
  // Preserve already-fresh responses and redirect/error/opaque semantics;
  // never reconstruct a response from another origin or final redirect URL.
  if (response.status !== 200 || response.redirected ||
      !["basic","default"].includes(response.type) ||
      (response.url && new URL(response.url).origin !== PUBLIC_SCOPE.origin) ||
      /(?:^|,)\s*no-store\s*(?:,|$)/i.test(response.headers.get("cache-control") || "")) return response;
  const out = new Headers(response.headers);
  out.set("Cache-Control", "no-store, max-age=0");
  out.set("Pragma", "no-cache");
  out.set("Expires", "0");
  return new Response(response.body, {status:response.status,statusText:response.statusText,headers:out});
};
const STATIC_SHELL = new Set([
  OFFLINE_PAGE,
  local("./manifest.webmanifest"),
  local("./icons/helpmap-192.png"),
  local("./icons/helpmap-512.png")
]);

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(Array.from(STATIC_SHELL, url =>
      new Request(url, {cache: "reload", credentials: "omit", redirect: "error"})));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter(key => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
      .map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const req = event.request;
  // An exact match consequently rejects extra paths, query strings, cross-origin
  // URLs, and API traffic. Runtime fetches are never written to Cache Storage.
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  const isReleaseQuery = !url.search || /^\?v=[A-Za-z0-9._-]{1,64}$/.test(url.search);
  if (req.mode === "navigate" && req.url === MAP_PAGE) {
    event.respondWith((async () => {
      try {
        // Disable the browser HTTP cache for the map document as well.
        return await networkFresh(req);
      } catch {
        const cache = await caches.open(CACHE_NAME);
        return await cache.match(OFFLINE_PAGE) ?? Response.error();
      }
    })());
  } else if (isLocalUi(url) && isReleaseQuery) {
    event.respondWith(networkFresh(req));
  } else if (STATIC_SHELL.has(req.url)) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      // Fall through without putting runtime responses in the cache.
      return await cache.match(req.url) ?? fetch(req);
    })());
  }
});
