/* Local-only favorites for public resource records. No network requests or browse history. */
(() => {
  "use strict";
  // Preserve pilot key and old {name,url} rows without migration or loss.
  const key = "helpmap.favorites.jobcorps.v1";
  const cap = 400;
  const staging = window.location?.hostname === "staging.myhelpmap.com";
  // Drafts are only eligible for explicit staging-local saves in these non-sensitive
  // service categories, not a general permission to save protected records.
  const safeDraftKinds = new Set(["jobs","education","food","wic","snap","tax-preparation","utility","affordable-housing","rental-assistance","clothing","financial"]);
  const languages = ["en", "es", "uk", "ru"];
  const catalog = {
    resourceUnavailable:["Favorites unavailable for this listing","Favoritos no disponibles para esta ficha","Обране недоступне для цього запису","Избранное недоступно для этой записи"],
    backToSearch: ["Back to search", "Volver a la búsqueda", "Назад до пошуку", "Назад к поиску"],
    mapTitle: ["Favorites", "Favoritos", "Обране", "Избранное"],
    focusOnMap: ["Show {name} on map", "Mostrar {name} en el mapa", "Показати {name} на карті", "Показать {name} на карте"],
    focusAllOnMap: ["Show all {name} on map", "Ver los {name} en el mapa", "Показати всі {name} на карті", "Показать все {name} на карте"],
    focusMappedOnMap: ["Show {name} on map", "Ver {name} en el mapa", "Показати {name} на карті", "Показать {name} на карте"],
    noMappedFavorites: ["No saved places on map", "Sin lugares guardados en el mapa", "Немає збережених місць на карті", "Нет сохранённых мест на карте"],
    savedCount: ["{name} saved", "{name} guardados", "{name} збережено", "{name} сохранено"],
    mappedCount: ["{name} on map", "{name} en el mapa", "{name} на карті", "{name} на карте"],
    loadingMap: ["Loading saved places…", "Cargando lugares guardados…", "Завантаження збережених місць…", "Загрузка сохранённых мест…"],
    mapError: ["Saved places could not load. Try again.", "No se cargaron los lugares guardados. Inténtalo de nuevo.", "Не вдалося завантажити збережені місця. Спробуйте ще раз.", "Не удалось загрузить сохранённые места. Повторите попытку."],
    unavailablePlace: ["Current location unavailable", "Ubicación actual no disponible", "Поточне місце недоступне", "Текущее местоположение недоступно"],
    retryMap: ["Try again", "Reintentar", "Спробувати ще раз", "Повторить"],
    heading: ["Favorites on this device", "Favoritos en este dispositivo", "Обране на цьому пристрої", "Избранное на этом устройстве"],
    link: ["Favorites", "Favoritos", "Обране", "Избранное"],
    save: ["Save to favorites", "Guardar en favoritos", "Зберегти в обране", "Сохранить в избранное"],
    savedButton: ["Saved · Remove", "Guardado · Quitar", "Збережено · Видалити", "Сохранено · Удалить"],
    remove: ["Remove", "Quitar", "Видалити", "Удалить"],
    removeOne: ["Remove {name} from favorites", "Quitar {name} de favoritos", "Видалити {name} з обраного", "Удалить {name} из избранного"],
    clear: ["Clear all favorites", "Borrar todos los favoritos", "Очистити все обране", "Очистить всё избранное"],
    back: ["Back to HelpMap", "Volver a HelpMap", "Повернутися до HelpMap", "Вернуться в HelpMap"],
    scope: ["Save public resources from any supported category, without an account. Safeguarded locations are excluded.", "Guarda recursos públicos de cualquier categoría compatible, sin cuenta. Se excluyen las ubicaciones protegidas.", "Зберігайте публічні ресурси різних категорій без облікового запису. Захищені місця виключені.", "Сохраняйте публичные ресурсы разных категорий без аккаунта. Защищённые места исключены."],
    privacy: ["New favorites save only the resource name and ID, with a staging-only label for test records; no addresses or locations. Anyone using this browser profile can see your list. Clear it on shared devices.", "Los nuevos favoritos guardan solo el nombre y el identificador, con una etiqueta de pruebas para los registros de prueba; no guardan la dirección ni la ubicación. Otros usuarios de este perfil pueden ver la lista. Bórrala en dispositivos compartidos.", "Нове обране зберігає лише назву та ID, з позначкою тестових записів; адреси та місцезнаходження не зберігаються. Інші користувачі профілю можуть бачити список. Очистьте його на спільному пристрої.", "В новом избранном сохраняются только название и ID, с отметкой тестовых записей; адреса и местоположение не сохраняются. Другие пользователи профиля могут видеть список. Очистите его на общем устройстве."],
    mapNote: ["Return to HelpMap and search your area to see saved places highlighted with a gold star when they appear. Open a saved item to check its current public listing; the list never loads locations automatically.", "Vuelve al mapa y busca tu zona para ver los lugares guardados resaltados cuando aparezcan. Abre un elemento guardado para comprobar su ficha pública actual; la lista no carga ubicaciones automáticamente.", "Поверніться до карти та пошуку своєї місцевості: збережені місця підсвічуються, коли з’являються. Відкрийте обраний запис, щоб перевірити його поточну публічну сторінку; список не завантажує місця автоматично.", "Вернитесь на карту и выполните поиск в нужной области: сохранённые места подсвечиваются при появлении в результатах. Откройте сохранённую запись, чтобы проверить её актуальную публичную страницу; список не загружает координаты автоматически."],
    shortPrivacy: ["Saved locally in this browser profile. Others using this profile can see it.", "Se guarda en este perfil del navegador. Otras personas que lo usen pueden verlo.", "Зберігається в цьому профілі браузера. Інші користувачі профілю можуть це побачити.", "Сохраняется в этом профиле браузера. Это видно другим пользователям профиля."],
    stagingOnly: ["Pending review · Staging only", "Pendiente de revisión · Solo pruebas", "Очікує перевірки · Лише тестова версія", "Ожидает проверки · Только тестовая версия"],
    stagingNote: ["Pending review favorites can be saved on this test site, but have no public link. Search again to see the current record.", "Los favoritos pendientes pueden guardarse en este sitio de pruebas, pero no tienen enlace público. Busca de nuevo para ver el registro actual.", "Записи, що очікують перевірки, можна зберігати на тестовому сайті, але вони не мають публічного посилання. Повторіть пошук, щоб побачити актуальний запис.", "Записи, ожидающие проверки, можно сохранять на тестовом сайте, но публичной ссылки нет. Повторите поиск, чтобы увидеть актуальную запись."],
    empty: ["No favorites saved yet.", "Aún no tienes favoritos.", "В обраному ще нічого немає.", "В избранном пока ничего нет."],
    saved: ["Saved on this device.", "Guardado en este dispositivo.", "Збережено на цьому пристрої.", "Сохранено на этом устройстве."],
    addedToFavorites: ["Saved to favorites.", "Guardado en favoritos.", "Збережено в обраному.", "Сохранено в избранное."],
    removed: ["Removed from favorites.", "Eliminado de favoritos.", "Видалено з обраного.", "Удалено из избранного."],
    cleared: ["All favorites cleared.", "Se borraron todos los favoritos.", "Усе обране очищено.", "Всё избранное очищено."],
    unavailable: ["Favorites storage is unavailable in this browser.", "No se pueden guardar favoritos en este navegador.", "У цьому браузері не вдалося зберегти обране.", "В этом браузере не удалось сохранить избранное."],
    limit: ["You can save up to 400 favorites. Remove one before adding another.", "Puedes guardar hasta 400 favoritos. Quita uno antes de añadir otro.", "Можна зберегти до 400 записів. Видаліть один, щоб додати інший.", "Можно сохранить до 400 записей. Удалите один, чтобы добавить другой."]
  };
  const language = () => {
    const active = window.HelpMapI18n?.language ??
      document.documentElement.lang;
    return languages.includes(active) ? active : "en";
  };
  const translate = (key, name = "") => catalog[key][languages.indexOf(language())].replace("{name}", () => name);

  function center(item) {
    if (!item || typeof item.name !== "string" || typeof item.url !== "string") return null;
    const name = item.name.trim();
    if (name.length > 150 || !/\bJob Corps\b.*\bCenter\b/i.test(name) || /[<>\x00-\x1f]/.test(name)) return null;
    try {
      const url = new URL(item.url);
      if (url.protocol !== "https:" || url.port || url.username || url.password ||
          !/^(?!www\.)[a-z0-9-]+\.jobcorps\.gov$/i.test(url.hostname)) return null;
      return {name, url: url.origin + "/"};
    } catch { return null; }
  }

  // Generic records store only durable public DB ID and display label.
  function safeName(value, maxLength=150) {
    if (typeof value !== "string") return null;
    const name = value.trim();
    return name && name.length <= maxLength && !/[<>\x00-\x1f]/.test(name) ? name : null;
  }
  function stored(item) {
    const name = safeName(item?.name);
    if (name && Number.isSafeInteger(item.id) && item.id > 0) {
      if (item.scope === "staging") return staging ? {id:item.id,name,scope:"staging"} : null;
      return {id:item.id, name};
    }
    return center(item);
  }
  const identity = item => item.id ? "id:" + item.id : "legacy:" + item.url;
  function eligible(resource) {
    if (!resource || !Number.isSafeInteger(resource.id) || resource.id <= 0 ||
        !["published","draft"].includes(resource.status)) return null;
    const draft = resource.status === "draft";
    if (draft && !staging) return null;
    const kind = String(resource.type || resource.category || "").toLowerCase().replace(/_/g, "-");
    // Narrow staging-only EOIR public organization roster exception.
    if(!kind.includes("shelter") && window.HelpMapResourceLink?.protectedActions?.(resource))return null;
    const eoirSource=String(resource.source||resource.source_name||"").trim();
    const eoirUrl=String(resource.sourceUrl||resource.source_url||"").trim();
    const eoirId=String(resource.source_record_id||"");
    const publicShelter=draft&&resource.favorite_public_office===true&&window.HelpMapResourceLink?.publicPadsIdentity?.(resource)===true;
    const guardedOffice=publicShelter||resource.favorite_public_office===true && ["childcare","benefits","disability","medical","free-clinics","medical-financial-assistance","health-insurance-enrollment","dental","veterans","transportation","legal"].includes(kind);
    const eoirOffice=kind==="legal"&&
      ["U.S. DOJ EOIR Recognized Organizations Roster","U.S. DOJ Executive Office for Immigration Review"].includes(eoirSource)&&
      /^https:\/\/www\.justice\.gov\/eoir\/media\/1398081\/dl\?inline(?:=|#page=[0-9]{1,4})$/.test(eoirUrl)&&
      /^(?:office|eoir):[0-9a-f]{24}$/.test(eoirId)&&
      !/\b(?:confidential|safe house|domestic violence|shelter|battered|survivors?)\b/i.test(String(resource.name||""));
    if (!kind || (draft && !safeDraftKinds.has(kind) && !eoirOffice && !guardedOffice) || kind === "shelter" || /domestic.violence/.test(kind) ||
        resource.confidential || resource.is_confidential || resource.protected_address ||
        resource.is_protected || resource.address_hidden || resource.hide_address) return null;
    // Explicitly public emergency shelter only; unknown/legacy shelter fails closed.
    if (kind.includes("shelter") && !publicShelter && !(resource.is_public_location === true || resource.public_location === true ||
        resource.address_public === true || (resource.is_confidential === false && resource.protected_address === false))) return null;
    let name = safeName(resource.name, kind==="legal" ? 150 : 512);
    if (!name) return null;
    if(name.length>150 && /\b(?:confidential|undisclosed|withheld|safe house|domestic[- ]violence|shelter|battered|survivors?|private residence|home[- ]based|residential)\b/i.test(name)) return null;
    if (draft && kind==="legal" && /\b(?:confidential|undisclosed|withheld|safe house|domestic[- ]violence|shelter|battered|survivors?|private residence|home[- ]based|residential)\b/i.test(name) && !eoirOffice) return null;
    const address = String(resource.address || "").trim().toLowerCase();
    if (address.length > 3 && name.toLowerCase().includes(address)) {
      // The IDHS import uses an exact generated public-office label with a
      // redundant address suffix. Only this narrow Staging draft shape can
      // be saved without the address; never permit arbitrary personal titles.
      const city = String(resource.city || "").trim();
      const source = String(resource.source || resource.source_name || "").trim();
      let official = false;
      try {
        const u = new URL(resource.sourceUrl || resource.source_url || "");
        official = u.protocol === "https:" && !u.port && !u.username && !u.password &&
          ["www.dhs.state.il.us","dhs.state.il.us","dhs.illinois.gov","www.dhs.illinois.gov"].includes(u.hostname);
      } catch {}
      const label = "Illinois DHS SNAP application office — " + city;
      const cleanTitle = label + " (" + String(resource.address || "").trim() + ")";
      if (!draft || kind !== "snap" || String(resource.state).toUpperCase() !== "IL" ||
          source !== "Illinois Department of Human Services" || !official ||
          !/^[A-Za-z][A-Za-z .'-]{1,59}$/.test(city) || name.toLowerCase() !== cleanTitle.toLowerCase()) return null;
      name = label;
    }
    if ((draft || name.length>150) && (/@|\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}\b/.test(name) ||
        /\b\d{1,6}\s+[^,]{1,45}\b(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|way)\b/i.test(name))) return null;
    if(name.length>150){let label="";for(const ch of name){if(label.length+ch.length>149)break;label+=ch;}name=label+"…";}
    return draft ? {id:resource.id,name,scope:"staging"} : {id:resource.id, name};
  }
  function legacyIdentity(resource) {
    if (resource.status !== "published" || resource.type !== "jobs" ||
        resource.source !== "U.S. Department of Labor / Job Corps" ||
        resource.sourceUrl !== "https://www.jobcorps.gov/api/location-search?query_type=get_all") return "";
    const legacy = center({name:resource.name, url:resource.website});
    return legacy ? identity(legacy) : "";
  }
  function read() {
    try {
      const raw = JSON.parse(localStorage.getItem(key) || "[]");
      if (!Array.isArray(raw)) return [];
      return Array.from(new Map(raw.map(stored).filter(Boolean).map(row => [identity(row),row])).values());
    } catch { return []; }
  }
  function write(items) {
    // Only invoked by explicit Save/Remove/Clear controls.
    try {
      if (items.length) localStorage.setItem(key, JSON.stringify(items.map(stored).filter(Boolean)));
      else localStorage.removeItem(key);
    } catch { return false; }
    return true;
  }
  function match(item, resource) {
    const candidate = eligible(resource);
    return !!candidate && (identity(item) === identity(candidate) || identity(item) === legacyIdentity(resource));
  }
  let savedKeys = new Set(read().map(identity));
  function decorate(element, resource) {
    if (!element) return;
    delete element.dataset.favoriteKey;
    delete element.dataset.favoriteLegacyKey;
    const candidate = eligible(resource);
    if (candidate) {
      element.dataset.favoriteKey = identity(candidate);
      const legacy = legacyIdentity(resource);
      if (legacy) element.dataset.favoriteLegacyKey = legacy;
    }
    element.classList.toggle("hm-is-favorite", !!candidate && (savedKeys.has(element.dataset.favoriteKey) || savedKeys.has(element.dataset.favoriteLegacyKey)));
  }
  function refreshHighlights() {
    savedKeys = new Set(read().map(identity));
    document.querySelectorAll("[data-favorite-key]").forEach(el => {
      el.classList.toggle("hm-is-favorite", savedKeys.has(el.dataset.favoriteKey) || savedKeys.has(el.dataset.favoriteLegacyKey));
    });
  }
  function node(tag, text) {
    const e = document.createElement(tag);
    if (text != null) e.textContent = text;
    return e;
  }

  const controlStates = new WeakMap();
  function mountToggle(container, resource, compact=false, describedBy="", header=false, listStatus=null) {
    const item = eligible(resource);
    if(!container)return;
    if(!item){
      if(window.HelpMapResourceLink?.protectedActions?.(resource))return;
      if(header&&!container.querySelector("[data-favorite-placeholder]")){
        const unavailable=node("button","☆");
        unavailable.type="button";unavailable.disabled=true;unavailable.dataset.favoritePlaceholder="true";
        unavailable.className="hm-favorite-star hm-favorite-detail hm-detail-favorite-star hm-card-action-unavailable";
        const note=node("p");note.className="hm-favorite-note hm-card-action-note";note.dataset.favoritePlaceholderNote="true";note.setAttribute("role","status");
        const statusHost=container.closest?.(".detail-toolbar")?.querySelector(".detail-action-messages")||container;statusHost.append(note);
        const update=()=>{const label=translate("resourceUnavailable");unavailable.setAttribute("aria-label",label);unavailable.title=label;note.textContent=label;};
        controlStates.set(unavailable,update);update();container.append(unavailable);
      }
      return;
    }
    container.querySelector("[data-favorite-placeholder]")?.remove();
    (container.closest?.(".detail-toolbar")?.querySelector(".detail-action-messages")||container).querySelector("[data-favorite-placeholder-note]")?.remove();
    const button = node("button");
    button.type = "button";
    button.className = compact ? "hm-favorite-star" : header ?
      "hm-favorite-star hm-favorite-detail hm-detail-favorite-star" : "hm-favorite-button hm-favorite-detail";
    button.dataset.favoriteControl = "true";
    if (describedBy) button.setAttribute("aria-describedby", describedBy);
    const hint = compact ? null : node("p");
    const status = compact ? (listStatus || document.getElementById("favoriteListStatus")) : node("p");
    if (hint) {
      hint.className = "hm-favorite-note";
      status.className = "hm-favorite-note";
      status.setAttribute("role", "status");
      if (header) {
        hint.className += " hm-detail-favorite-privacy";
        hint.id = "detailFavoritePrivacy";
        button.setAttribute("aria-describedby", hint.id);
        status.className += " hm-detail-favorite-toast";
        status.setAttribute("aria-live", "polite");
      }
      container.append(button,hint);
      // Use the live detail toolbar's non-overlapping status row. Standalone
      // embedded/fixture controls retain their local status region.
      const statusHost=header?container.closest?.(".detail-toolbar")?.querySelector(".detail-action-messages"):null;
      (statusHost||container).append(status);
    } else container.append(button);
    let message, toastTimer;
    const update = () => {
      const saved = savedKeys.has(identity(item)) || savedKeys.has(legacyIdentity(resource));
      const label = translate(saved ? "savedButton" : "save");
      button.textContent = (saved ? "★" : "☆") + (compact || header ? "" : " " + label);
      button.setAttribute("aria-label", label);
      button.setAttribute("aria-pressed", String(saved));
      button.title = label;
      if (hint) hint.textContent = translate("shortPrivacy") + (resource.status==="draft" ? " "+translate("stagingOnly") : "");
      if (!compact && status) status.textContent = message ? translate(message) : "";
    };
    button.addEventListener("click", () => {
      const items = read();
      const found = items.some(row => match(row,resource));
      if (!found && items.length >= cap) message = "limit";
      else {
        const success = write(found ? items.filter(row => !match(row,resource)) : [...items, item]);
        message = !success ? "unavailable" : found ? "removed" : header ? "addedToFavorites" : "saved";
      }
      refresh();
      if(compact && status) status.textContent=translate(message);
      if (header) {
        clearTimeout(toastTimer);
        // Successful toggles are announced briefly; keep failure guidance.
        const transient = message === "addedToFavorites" || message === "removed";
        status.dataset.transient = String(transient);
        status.dataset.outcome = message;
        if (transient) {
          // An action during the previous fade must restart its own lifetime.
          status.getAnimations?.().forEach(animation => { animation.cancel(); animation.play(); });
          toastTimer = setTimeout(() => {
            message = undefined;
            status.textContent = "";
            delete status.dataset.transient;
            delete status.dataset.outcome;
          }, 2000);
        }
      }
    });
    controlStates.set(button,update);
    update();
  }
  function mountAction(container,resource,header=false) {mountToggle(container,resource,false,"",header);}
  function mountListAction(container,resource,describedBy,listStatus=null) {mountToggle(container,resource,true,describedBy,false,listStatus);}

  const listeners = new Set();
  function refresh() {
    const link = document.getElementById("helpmapFavoritesLink");
    if (link) link.textContent = translate("link");
    const shortcut=document.getElementById("helpmapFavoritesShortcut");
    if(shortcut){const count=read().length;shortcut.textContent=(count?"★ ":"☆ ")+translate("link")+" ("+count+")";}
    refreshHighlights();
    document.querySelectorAll("[data-favorite-control],[data-favorite-placeholder]").forEach(button=>controlStates.get(button)?.());
    listeners.forEach(listener=>listener());
  }
  function mountPage() {
    const page = document.getElementById("helpmapFavoritesPage");
    if (!page) return;
    const heading = document.getElementById("favoritesHeading");
    const list = document.getElementById("favoritesList");
    const status = document.getElementById("favoritesStatus");
    const clear = document.getElementById("clearFavorites");
    const empty = document.getElementById("favoritesEmpty");
    const render = () => {
      const items = read();
      const stagingNotice=document.getElementById("favoritesStagingNote");if(stagingNotice)stagingNotice.hidden=!staging;
      page.querySelectorAll("[data-favorites-text]").forEach(el => {
        el.textContent = translate(el.dataset.favoritesText);
      });
      document.title = translate("heading") + " | HelpMap";
      list.replaceChildren();
      empty.hidden = items.length !== 0;
      clear.disabled = !items.length;
      items.forEach((item, index) => {
        const row = node("li");
        const link = node(item.url || (item.id && item.scope !== "staging") ? "a" : "span", item.name);
        if (item.url) { link.href = item.url; link.rel = "noreferrer"; }
        else if(item.id && item.scope!=="staging")link.href="./resource.html?id="+item.id; // explicit click only, API rechecks current public scope
        if(item.scope==="staging"){
          const message=node("small",translate("stagingOnly"));message.className="hm-favorite-note";row.appendChild(message);
        }
        const remove = node("button", "★ " + translate("remove"));
        remove.type = "button";
        remove.className = "hm-favorite-button";
        remove.setAttribute("aria-label", translate("removeOne", item.name));
        remove.addEventListener("click", () => {
          const ok = write(read().filter(current => identity(current) !== identity(item)));
          render();
          status.textContent = translate(ok ? "removed" : "unavailable");
          (list.querySelectorAll("button")[Math.min(index, list.children.length - 1)] || heading).focus();
        });
        row.append(link, remove);
        list.appendChild(row);
      });
    };
    clear.addEventListener("click", () => {
      const ok = write([]);
      render();
      status.textContent = translate(ok ? "cleared" : "unavailable");
      if (ok) heading.focus();
    });
    document.addEventListener("helpmap:languagechange", render);
    window.addEventListener("storage", event => { if (event.key === key || event.key === null) render(); });
    render();
  }

  function removeSaved(item) {
    const ok=write(read().filter(saved=>identity(saved)!==identity(item)));
    if(ok)refresh();
    return ok;
  }
  window.HelpMapFavorites = Object.freeze({mountAction, mountListAction, decorate,
    readSaved:read, isMatch:match, removeSaved, translate,
    subscribe(listener){listeners.add(listener);return ()=>listeners.delete(listener);}
  });
  document.addEventListener("helpmap:languagechange", refresh);
  window.addEventListener("storage", event => { if (event.key === key || event.key === null) refresh(); });
  refresh();
  mountPage();
})();
