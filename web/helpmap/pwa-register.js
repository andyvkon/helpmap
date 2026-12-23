/* Revalidate the public map at startup, without clearing user settings. */
if (window.isSecureContext && "serviceWorker" in navigator) {
  (() => {
    const sw = navigator.serviceWorker;
    const original = sw.controller;
    const start = performance.now();
    const storageKey = "helpmap:pwa:reloaded-release";
    const validVersion = value => typeof value === "string" && /^[a-f0-9]{40}$/i.test(value);
    const versionOf = worker => {
      try {
        const url = new URL(worker?.scriptURL, location.href);
        const expected = new URL("./service-worker.js", location.href);
        const version = url.searchParams.get("v");
        return url.origin === expected.origin && url.pathname === expected.pathname && validVersion(version) ? version.toLowerCase() : null;
      } catch (_) { return null; }
    };
    let wanted = null, refreshing = false;
    let interacted = document.visibilityState !== "visible";
    const markInteraction = event => { if (event.isTrusted) interacted = true; };
    for (const type of ["pointerdown", "touchstart", "keydown", "input", "change", "submit", "wheel"]) {
      document.addEventListener(type, markInteraction, {capture:true, passive:true, once:true});
    }
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState !== "visible") interacted = true;
    });
    function maybeReload() {
      // Only this document's initial release adoption may reload. A worker
      // activated by another tab or after the user starts working must not.
      if (!original || !wanted || refreshing || interacted ||
          document.visibilityState !== "visible" || performance.now() - start > 8000 ||
          versionOf(original) === wanted || versionOf(sw.controller) !== wanted) return;
      try {
        if (sessionStorage.getItem(storageKey) === wanted) return;
        // Commit the guard before navigating; if storage is blocked, the normal
        // network-first refresh is already current, so never risk a reload loop.
        sessionStorage.setItem(storageKey, wanted);
      } catch (_) { return; }
      refreshing = true;
      location.reload();
    }
    sw.addEventListener("controllerchange", maybeReload);
    async function startWorker() {
      let version = null;
      try {
        const response = await fetch("./release-version.json", {cache:"no-store", credentials:"same-origin"});
        if (response.ok) {
          const marker = await response.json();
          if (validVersion(marker?.version)) version = marker.version.toLowerCase();
        }
      } catch (_) { /* Offline or older deployment: keep the current worker. */ }
      wanted = version;
      if (!version) {
        const existing = await sw.getRegistration("./");
        version = versionOf(sw.controller) || versionOf(existing?.active) ||
          versionOf(existing?.waiting) || versionOf(existing?.installing);
      }
      maybeReload();
      const script = "./service-worker.js" + (version ? "?v=" + version : "");
      const registration = await sw.register(script, {scope:"./", updateViaCache:"none"});
      // A new versioned script URL already starts the registration update.
      // Avoid racing that installation with a second explicit update call.
      // Older/no-marker deployments still need an ordinary update check.
      if (!wanted) await registration.update();
    }
    startWorker().catch(() => {
      // A worker or release-marker failure never prevents ordinary online use.
    });
  })();
}
