/* Local-only favorites for public resource records. No network requests or browse history. */
(() => {
  "use strict";
  // Preserve pilot key and old {name,url} rows without migration or loss.
  const key = "helpmap.favorites.jobcorps.v1";
  const cap = 40;
  const languages = ["en", "es", "uk", "ru"];
  const catalog = {
    heading: ["Favorites on this device", "Favoritos en este dispositivo", "Обране на цьому пристрої", "Избранное на этом устройстве"],
    link: ["Favorites", "Favoritos", "Обране", "Избранное"],
    save: ["Save to favorites", "Guardar en favoritos", "Зберегти в обране", "Сохранить в избранное"],
    savedButton: ["Saved · Remove", "Guardado · Quitar", "Збережено · Видалити", "Сохранено · Удалить"],
    remove: ["Remove", "Quitar", "Видалити", "Удалить"],
    removeOne: ["Remove {name} from favorites", "Quitar {name} de favoritos", "Видалити {name} з обраного", "Удалить {name} из избранного"],
    clear: ["Clear all favorites", "Borrar todos los favoritos", "Очистити все обране", "Очистить всё избранное"],
    back: ["Back to HelpMap", "Volver a HelpMap", "Повернутися до HelpMap", "Вернуться в HelpMap"],
    scope: ["Save public resources from any supported category, without an account. Safeguarded locations are excluded.", "Guarda recursos públicos de cualquier categoría compatible, sin cuenta. Se excluyen las ubicaciones protegidas.", "Зберігайте публічні ресурси різних категорій без облікового запису. Захищені місця виключені.", "Сохраняйте публичные ресурсы разных категорий без аккаунта. Защищённые места исключены."],
    privacy: ["New favorites save only the public resource name and ID in this browser, not addresses or locations. Anyone using this browser profile can see your list. Clear it on shared devices.", "Los nuevos favoritos guardan solo el nombre público y el identificador, no la dirección ni la ubicación. Otros usuarios de este perfil pueden ver la lista. Bórrala en dispositivos compartidos.", "Нове обране зберігає лише публічну назву та ID, а не адреси чи місцезнаходження. Інші користувачі профілю можуть бачити список. Очистьте його на спільному пристрої.", "В новом избранном сохраняются только публичное название и ID, но не адреса или местоположение. Другие пользователи профиля могут видеть список. Очистите его на общем устройстве."],
    mapNote: ["Return to HelpMap and search your area to see saved places highlighted in gold when they appear. Open a saved item to check its current public listing; the list never loads locations automatically.", "Vuelve al mapa y busca tu zona para ver los lugares guardados resaltados cuando aparezcan. Abre un elemento guardado para comprobar su ficha pública actual; la lista no carga ubicaciones automáticamente.", "Поверніться до карти та пошуку своєї місцевості: збережені місця підсвічуються, коли з’являються. Відкрийте обраний запис, щоб перевірити його поточну публічну сторінку; список не завантажує місця автоматично.", "Вернитесь на карту и выполните поиск в нужной области: сохранённые места подсвечиваются при появлении в результатах. Откройте сохранённую запись, чтобы проверить её актуальную публичную страницу; список не загружает координаты автоматически."],
    shortPrivacy: ["Saved locally in this browser profile. Others using this profile can see it.", "Se guarda en este perfil del navegador. Otras personas que lo usen pueden verlo.", "Зберігається в цьому профілі браузера. Інші користувачі профілю можуть це побачити.", "Сохраняется в этом профиле браузера. Это видно другим пользователям профиля."],
    empty: ["No favorites saved yet.", "Aún no tienes favoritos.", "В обраному ще нічого немає.", "В избранном пока ничего нет."],
    saved: ["Saved on this device.", "Guardado en este dispositivo.", "Збережено на цьому пристрої.", "Сохранено на этом устройстве."],
    removed: ["Removed from favorites.", "Eliminado de favoritos.", "Видалено з обраного.", "Удалено из избранного."],
    cleared: ["All favorites cleared.", "Se borraron todos los favoritos.", "Усе обране очищено.", "Всё избранное очищено."],
    unavailable: ["Favorites storage is unavailable in this browser.", "No se pueden guardar favoritos en este navegador.", "У цьому браузері не вдалося зберегти обране.", "В этом браузере не удалось сохранить избранное."],
    limit: ["You can save up to 40 favorites. Remove one before adding another.", "Puedes guardar hasta 40 favoritos. Quita uno antes de añadir otro.", "Можна зберегти до 40 записів. Видаліть один, щоб додати інший.", "Можно сохранить до 40 записей. Удалите один, чтобы добавить другой."]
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
  function safeName(value) {
    if (typeof value !== "string") return null;
    const name = value.trim();
    return name && name.length <= 150 && !/[<>\x00-\x1f]/.test(name) ? name : null;
  }
  function stored(item) {
    const name = safeName(item?.name);
    if (name && Number.isSafeInteger(item.id) && item.id > 0) return {id:item.id, name};
    return center(item);
  }
  const identity = item => item.id ? "id:" + item.id : "legacy:" + item.url;
  function eligible(resource) {
    if (!resource || !Number.isSafeInteger(resource.id) || resource.id <= 0 ||
        resource.status !== "published") return null;
    const kind = String(resource.type || resource.category || "").toLowerCase().replace(/_/g, "-");
    if (!kind || kind === "shelter" || /domestic.violence/.test(kind) ||
        resource.confidential || resource.is_confidential || resource.protected_address ||
        resource.is_protected || resource.address_hidden || resource.hide_address) return null;
    // Explicitly public emergency shelter only; unknown/legacy shelter fails closed.
    if (kind.includes("shelter") && !(resource.is_public_location === true || resource.public_location === true ||
        resource.address_public === true || (resource.is_confidential === false && resource.protected_address === false))) return null;
    const name = safeName(resource.name);
    if (!name) return null;
    const address = String(resource.address || "").trim().toLowerCase();
    if (address.length > 3 && name.toLowerCase().includes(address)) return null;
    return {id:resource.id, name};
  }
  function legacyIdentity(resource) {
    if (resource.type !== "jobs" ||
        resource.source !== "U.S. Department of Labor / Job Corps" ||
        resource.sourceUrl !== "https://www.jobcorps.gov/api/location-search?query_type=get_all") return "";
    const legacy = center({name:resource.name, url:resource.website});
    return legacy ? identity(legacy) : "";
  }
  function read() {
    try {
      const raw = JSON.parse(localStorage.getItem(key) || "[]");
      if (!Array.isArray(raw)) return [];
      return Array.from(new Map(raw.slice(0, cap).map(stored).filter(Boolean).map(row => [identity(row),row])).values());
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

  let activeAction;
  function mountAction(container, resource) {
    activeAction = null;
    const item = eligible(resource);
    if (!container || !item) return;
    const button = node("button");
    button.type = "button";
    button.className = "hm-favorite-button";
    const hint = node("p");
    hint.className = "hm-favorite-note";
    const status = node("p");
    status.className = "hm-favorite-note";
    status.setAttribute("role", "status");
    container.append(button, hint, status);
    let message;
    const update = () => {
      const saved = read().some(row => match(row, resource));
      button.textContent = translate(saved ? "savedButton" : "save");
      button.setAttribute("aria-pressed", String(saved));
      hint.textContent = translate("shortPrivacy");
      status.textContent = message ? translate(message) : "";
    };
    button.addEventListener("click", () => {
      const items = read();
      const found = items.some(row => match(row,resource));
      if (!found && items.length >= cap) message = "limit";
      else {
        const success = write(found ? items.filter(row => !match(row,resource)) : [...items, item]);
        message = !success ? "unavailable" : found ? "removed" : "saved";
      }
      refresh();
    });
    update();
    activeAction = {container, update};
  }

  function refresh() {
    const link = document.getElementById("helpmapFavoritesLink");
    if (link) link.textContent = translate("link");
    const shortcut=document.getElementById("helpmapFavoritesShortcut");
    if(shortcut)shortcut.textContent="★ "+translate("link")+" ("+read().length+")";
    if (activeAction?.container.isConnected) activeAction.update();
    refreshHighlights();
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
      page.querySelectorAll("[data-favorites-text]").forEach(el => {
        el.textContent = translate(el.dataset.favoritesText);
      });
      document.title = translate("heading") + " | HelpMap";
      list.replaceChildren();
      empty.hidden = items.length !== 0;
      clear.disabled = !items.length;
      items.forEach((item, index) => {
        const row = node("li");
        const link = node(item.url || item.id ? "a" : "span", item.name);
        if (item.url) { link.href = item.url; link.rel = "noreferrer"; }
        else if(item.id)link.href="./resource.html?id="+item.id; // explicit click only, API rechecks current public scope
        const remove = node("button", translate("remove"));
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

  window.HelpMapFavorites = Object.freeze({mountAction, decorate});
  document.addEventListener("helpmap:languagechange", refresh);
  window.addEventListener("storage", event => { if (event.key === key || event.key === null) refresh(); });
  refresh();
  mountPage();
})();
