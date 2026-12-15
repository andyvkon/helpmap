/* Enhances the public map only; unsupported browsers still use the website. */
if (window.isSecureContext && "serviceWorker" in navigator) {
  navigator.serviceWorker.register("./service-worker.js", {scope: "./"}).catch(() => {
    // An unavailable worker must never prevent online use of the map.
  });
}
