/*
 * Browser-page magnification is distinct from Leaflet map zoom. Keep a
 * recovery action in the actual visible viewport without disabling pinch zoom.
 * No geolocation, analytics, network or storage is used here.
 */
(function (root) {
  "use strict";
  const finite = (value, fallback = 0) => Number.isFinite(value) ? value : fallback;
  function geometry(vv, layoutWidth, state = "half", dragHeight = null, panelHeight = 88) {
    if (!vv || !Number.isFinite(vv.width) || !Number.isFinite(vv.height) ||
        vv.width <= 0 || vv.height <= 0) return null;
    const scale = finite(vv.scale, 1);
    const x = finite(vv.offsetLeft), y = finite(vv.offsetTop);
    // Keyboard/address-bar resizing alone must not summon this control.
    const zoomed = scale > 1.045 || (Math.abs(x) > 4 && layoutWidth - vv.width > 8);
    if (!zoomed) return null;
    const safeScale = Math.max(1, scale);
    const gap = 8 / safeScale;
    const reserve = Math.max(44, finite(panelHeight, 88)) / safeScale; // Room for the persistent recovery action.
    const available = Math.max(1, vv.height - reserve - gap * 2);
    const desired = dragHeight !== null && Number.isFinite(dragHeight) && dragHeight > 0
      ? dragHeight : state === "full" ? available
      : state === "peek" ? Math.max(84, vv.height * .12)
      : vv.height * .70;
    const paneHeight = Math.min(available, desired);
    return {
      buttonX:x+gap, buttonY:y+gap, buttonScale:1/safeScale,
      buttonWidth:Math.max(1, Math.min(250, vv.width * safeScale - 16)),
      paneX:x+gap, paneY:y+vv.height-gap-paneHeight,
      paneWidth:Math.max(1, vv.width-gap*2), paneHeight
    };
  }
  const labels = {
    en: "Show map & menu", es: "Mostrar mapa y menú",
    uk: "Показати карту й меню", ru: "Показать карту и меню"
  };
  const instructions = {
    en: "Pinch two fingers together to reduce page zoom.",
    es: "Junta dos dedos para reducir el zoom de la página.",
    uk: "Зведіть два пальці, щоб зменшити масштаб сторінки.",
    ru: "Сведите два пальца, чтобы уменьшить масштаб страницы."
  };
  function install({drawer, recover, language = () => "en", compact = () => true} = {}) {
    if (!drawer || typeof recover !== "function" || !root.document || !root.visualViewport ||
        !root.requestAnimationFrame) return null;
    const doc = root.document, vv = root.visualViewport;
    const panel = doc.createElement("div");
    panel.className = "hm-vv-recovery";
    panel.hidden = true;
    const button = doc.createElement("button");
    button.type = "button";
    button.className = "hm-vv-recovery-button";
    const note = doc.createElement("span");
    note.id = "hmViewportRecoveryNote";
    note.className = "hm-vv-recovery-note";
    button.setAttribute("aria-describedby", note.id);
    panel.append(button, note);
    doc.body.append(panel);
    let docked = false, frame = 0;
    const vars = ["--hm-vv-pane-x","--hm-vv-pane-y","--hm-vv-pane-width","--hm-vv-pane-height"];
    function undock() {
      if(drawer.classList.contains("hm-vv-docked"))drawer.classList.remove("hm-vv-docked");
      if(drawer.classList.contains("hm-vv-narrow"))drawer.classList.remove("hm-vv-narrow");
      for (const prop of vars) doc.documentElement.style.removeProperty(prop);
      docked = false;
    }
    function relabel() {
      const lang = language();
      button.textContent = labels[lang] || labels.en;
      note.textContent = instructions[lang] || instructions.en;
    }
    function update() {
      frame = 0;
      const dragHeight = drawer.classList.contains("is-dragging")
        ? parseFloat(drawer.style.height) : null;
      let g = compact() ? geometry(vv, root.innerWidth, drawer.dataset.drawerPosition, dragHeight) : null;
      panel.hidden = !g;
      if (!g) {
        undock();
        return;
      }
      panel.style.width = g.buttonWidth + "px";
      panel.style.transform = "translate3d("+g.buttonX+"px,"+g.buttonY+"px,0) scale("+g.buttonScale+")";
      if (docked) {
        // Measure the actual wrapped text, not an assumed recovery panel height.
        g = geometry(vv,root.innerWidth,drawer.dataset.drawerPosition,dragHeight,panel.offsetHeight+8);
        const style = doc.documentElement.style;
        [g.paneX,g.paneY,g.paneWidth,g.paneHeight].forEach((n,i)=>style.setProperty(vars[i],n+"px"));
        if(!drawer.classList.contains("hm-vv-docked"))drawer.classList.add("hm-vv-docked");
        const narrow=g.paneWidth<245;
        if(drawer.classList.contains("hm-vv-narrow")!==narrow)drawer.classList.toggle("hm-vv-narrow",narrow);
      }
    }
    function schedule() {
      if (!frame) frame = root.requestAnimationFrame(update);
    }
    button.addEventListener("click", () => {
      // Recovery is an explicit action. Keep the current browser magnification.
      docked = true;
      recover();
      update();
    });
    vv.addEventListener("resize", schedule, {passive:true});
    vv.addEventListener("scroll", schedule, {passive:true});
    root.addEventListener("resize", schedule, {passive:true});
    root.addEventListener("orientationchange", schedule, {passive:true});
    root.addEventListener("scroll", schedule, {passive:true});
    doc.addEventListener("helpmap:languagechange", relabel);
    // The existing drag handler changes inline height and snap classes.
    // Observe only the drawer; our positioning variables belong to <html>.
    const observer = typeof root.MutationObserver === "function"
      ? new root.MutationObserver(schedule) : null;
    observer?.observe(drawer,{attributes:true,attributeFilter:["class","style","data-drawer-position"]});
    relabel();
    update();
    return {refresh:schedule, dispose() {
      vv.removeEventListener("resize",schedule); vv.removeEventListener("scroll",schedule);
      root.removeEventListener("resize",schedule); root.removeEventListener("orientationchange",schedule);
      root.removeEventListener("scroll",schedule); doc.removeEventListener("helpmap:languagechange",relabel);
      if(frame)root.cancelAnimationFrame(frame);
      observer?.disconnect(); undock(); panel.remove();
    }};
  }
  const api = {geometry, install};
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.HelpMapViewportRecovery = api;
})(typeof window !== "undefined" ? window : globalThis);
