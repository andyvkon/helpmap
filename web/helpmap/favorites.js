/* Local-only pilot for public Job Corps centers. No network requests or browse history. */
(() => {
  "use strict";
  const key = "helpmap.favorites.jobcorps.v1";
  const cap = 40;
  const languages = ["en", "es", "uk", "ru"];
  const catalog = {
    heading: ["Favorites on this device", "Favoritos en este dispositivo", "Обране на цьому пристрої", "Избранное на этом устройстве"],
    link: ["Favorites", "Favoritos", "Обране", "Избранное"],
    save: ["Save to favorites", "Guardar en favoritos", "Зберегти в обране", "Сохранить в избранное"],
    remove: ["Remove", "Quitar", "Видалити", "Удалить"],
    removeOne: ["Remove {name} from favorites", "Quitar {name} de favoritos", "Видалити {name} з обраного", "Удалить {name} из избранного"],
    clear: ["Clear all favorites", "Borrar todos los favoritos", "Очистити все обране", "Очистить всё избранное"],
    back: ["Back to HelpMap", "Volver a HelpMap", "Повернутися до HelpMap", "Вернуться в HelpMap"],
    scope: ["Pilot: only public Job Corps centers can be saved. No account is needed.", "Prueba inicial: solo se pueden guardar centros públicos de Job Corps. No necesitas una cuenta.", "Пілотна функція: можна зберігати лише публічні центри Job Corps. Обліковий запис не потрібен.", "Пилотная функция: можно сохранять только публичные центры Job Corps. Аккаунт не нужен."],
    privacy: ["Only the public center name and official website are saved in this browser. Anyone using this browser profile can see your list. Clear it on shared devices.", "Solo se guardan el nombre público y el sitio oficial del centro en este navegador. Cualquiera que use este perfil puede ver la lista. Bórrala en dispositivos compartidos.", "У цьому браузері зберігаються лише публічна назва центру й офіційний сайт. Список доступний іншим користувачам цього профілю. Очистьте його на спільному пристрої.", "В этом браузере сохраняются только публичное название центра и официальный сайт. Список виден другим пользователям этого профиля. Очистите его на общем устройстве."],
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
      [document.documentElement.lang, ...navigator.languages].find(code => languages.includes(code.split("-")[0]));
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

  function eligible(resource) {
    // Invoked only by the published public map. Explicit status, when present, must be published.
    if (!resource || !Number.isSafeInteger(resource.id) || resource.id <= 0 ||
        (resource.status != null && resource.status !== "published") || resource.type !== "jobs" ||
        resource.source !== "U.S. Department of Labor / Job Corps" ||
        resource.sourceUrl !== "https://www.jobcorps.gov/api/location-search?query_type=get_all") return null;
    return center({name: resource.name, url: resource.website});
  }

  function read() {
    try {
      const raw = JSON.parse(localStorage.getItem(key) || "[]");
      if (!Array.isArray(raw)) return [];
      const values = Array.from(new Map(raw.slice(0, cap).map(center).filter(Boolean).map(row => [row.url,row])).values());
      return values;
    } catch { return []; }
  }

  function write(items) {
    // Only called by explicit Save/Remove/Clear controls, never when searching or opening a resource.
    try {
      if (items.length) localStorage.setItem(key, JSON.stringify(items.map(center).filter(Boolean)));
      else localStorage.removeItem(key);
    } catch { return false; }
    return true;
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
      button.textContent = translate("save");
      button.setAttribute("aria-pressed", String(read().some(row => row.url === item.url)));
      hint.textContent = translate("shortPrivacy");
      status.textContent = message ? translate(message) : "";
    };
    button.addEventListener("click", () => {
      const items = read();
      const found = items.some(row => row.url === item.url);
      if (!found && items.length >= cap) message = "limit";
      else {
        const success = write(found ? items.filter(row => row.url !== item.url) : [...items, item]);
        message = !success ? "unavailable" : found ? "removed" : "saved";
      }
      update();
    });
    update();
    activeAction = {container, update};
  }

  function refresh() {
    const link = document.getElementById("helpmapFavoritesLink");
    if (link) link.textContent = translate("link");
    if (activeAction?.container.isConnected) activeAction.update();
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
        const link = node("a", item.name);
        link.href = item.url;
        link.rel = "noreferrer";
        const remove = node("button", translate("remove"));
        remove.type = "button";
        remove.className = "hm-favorite-button";
        remove.setAttribute("aria-label", translate("removeOne", item.name));
        remove.addEventListener("click", () => {
          const ok = write(read().filter(current => current.url !== item.url));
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

  window.HelpMapFavorites = Object.freeze({mountAction});
  document.addEventListener("helpmap:languagechange", refresh);
  window.addEventListener("storage", event => { if (event.key === key || event.key === null) refresh(); });
  refresh();
  mountPage();
})();
