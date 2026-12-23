/* Enhance the public map only. Revalidate releases without clearing user storage. */
if (window.isSecureContext && "serviceWorker" in navigator) {
  let hasController = Boolean(navigator.serviceWorker.controller);
  let refreshing = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    // A first installation does not interrupt the page. A subsequent release
    // refreshes the open document once with the new worker controlling it.
    if (hasController && !refreshing) { refreshing = true; window.location.reload(); }
    hasController = true;
  });
  navigator.serviceWorker.register("./service-worker.js", {scope:"./", updateViaCache:"none"})
    .then(reg => reg.update()).catch(() => {
      // Worker availability never prevents online use.
    });
}
