"use strict";
(() => {
  const by = id => document.getElementById(id);
  const notice = by("notice"), loginCard = by("login-card"), loginButton = by("login-button");
  const dashboard = by("dashboard"), logout = by("logout"), report = by("report"), refresh = by("refresh");
  const password = by("password"), period = by("window");
  const API = "/api/v2/owner-dashboard";
  const number = new Intl.NumberFormat("ru-RU", {maximumFractionDigits:1});
  const unavailable = "Нет данных";
  let generation = 0, csrf = null;
  const ids = ["overview","actions","categories","filters","arrival","regions","daily","health"];
  const labels = {
    map_view:"Открытия карты", search_click:"Нажатия поиска", category_select:"Выбор категории",
    resource_detail_open:"Открытия карточки ресурса",resource_website_click:"Переходы на сайт ресурса",
    resource_phone_click:"Нажатия на телефон",filter_use:"Применения фильтра",
    search_no_results:"Поиски без результатов",language_select:"Выбор языка",
    map:"Карта",resource:"Карточка ресурса",favorites:"Избранное",roadmap:"Roadmap",impact:"Impact",
    reviews:"Отзывы",services:"Услуги",statistics:"Статистика",partnership:"Партнёрство",
    search:"Поиск",review:"Отзывы",feedback:"Обратная связь",
    all:"Все ресурсы",free:"Бесплатные",food:"Продовольствие",jobs:"Работа",education:"Обучение",
    "tax-preparation":"Налоговая помощь",utility:"Коммунальная помощь",clothing:"Одежда",other:"Прочее",
    compact:"Компактный экран",medium:"Средний экран",large:"Большой экран",
    direct_unknown:"Прямой/неизвестный переход",internal:"Внутренний переход",search:"Поиск",
    social:"Социальные сети",external_other:"Прочие внешние каналы"
  };
  const label = key => Object.hasOwn(labels,key) ? labels[key] : key;
  const value = n => Number.isFinite(n) ? number.format(n) : unavailable;
  const suppressed = n => n === null ? "Скрыто (<5)" : value(n);
  function rows(id, items, empty="Нет измеренных данных за этот период") {
    const node=by(id);
    node.replaceChildren();
    if (!items.length) items=[["Статус",empty]];
    for (const [key,val] of items) {
      const box=document.createElement("div"), term=document.createElement("dt"), data=document.createElement("dd");
      term.textContent=String(key);data.textContent=String(val);
      box.append(term,data);node.append(box);
    }
  }
  function clearReport() {
    report.hidden=true;
    for (const id of ids) by(id).replaceChildren();
    by("visit-note").textContent="";
    by("health-note").textContent="";
  }
  function signedOut(message, disabled=false) {
    generation++;
    csrf=null;password.value="";clearReport();
    dashboard.hidden=true;logout.hidden=true;loginCard.hidden=disabled;loginButton.disabled=disabled;
    refresh.disabled=false;logout.disabled=false;notice.textContent=message;
  }
  function signedIn(token) {
    if (typeof token !== "string" || !/^[A-Za-z0-9_-]{43}$/.test(token)) throw Error("Invalid session");
    csrf=token;password.value="";loginCard.hidden=true;dashboard.hidden=false;logout.hidden=false;logout.disabled=false;
  }
  async function call(path, options={}) {
    return fetch(API+path,{...options,credentials:"same-origin",cache:"no-store",referrerPolicy:"no-referrer"});
  }
  const statusText = status => status==="enabled" ? "Включено" : status==="disabled" ? "Не настроено" : "Недоступно";
  const objectRows = (obj, sort=true) => Object.entries(obj||{}).sort((a,b)=>sort?b[1]-a[1]:a[0].localeCompare(b[0])).map(([k,v])=>[label(k),value(v)]);
  function render(data) {
    const visit=data.visit_metrics||{}, analytics=data.anonymous_event_analytics||{};
    const vEnabled=visit.status==="enabled", aEnabled=analytics.enabled===true;
    const events=aEnabled?analytics.event_counts||{}:{};
    const visitRows=vEnabled&&Array.isArray(visit.page_action_device)?visit.page_action_device:[];
    rows("overview",[
      ["Сессии (с согласия)",vEnabled?suppressed(visit.sessions):statusText(visit.status)],
      ["Активные минуты (оценка)",vEnabled?suppressed(visit.active_minutes):statusText(visit.status)],
      ["Открытия карты",aEnabled?value(events.map_view):statusText(analytics.status)],
      ["Активные вкладки (90 сек.)",vEnabled?suppressed(visit.recently_active_sessions):statusText(visit.status)],
      ["Уникальные посетители",unavailable],
      ["Выходы с сайта",unavailable]
    ]);
    by("visit-note").textContent="Отдельные вкладки, а не уникальные люди; время оценивается по интервалам активности. Активные вкладки: оценка по последним 90 секундам с согласия; выходы не измеряются. События не равны результатам помощи.";
    const eventKeys=["search_click","category_select","resource_detail_open","resource_website_click","resource_phone_click","filter_use","search_no_results","language_select"];
    const actionRows=eventKeys.filter(k=>Object.hasOwn(events,k)).map(k=>[label(k),value(events[k])]);
    for (const r of visitRows.filter(r=>r.event==="page_view"||r.event==="form_interaction")) actionRows.push([(r.event==="page_view"?"Страница: ":"Форма: ")+label(r.bucket),value(r.count)]);
    rows("actions",actionRows,"Аналитика отключена, недоступна или нет измеренных данных");
    rows("categories",aEnabled?objectRows(analytics.category_counts):[],"Нет доступных измеренных категорий");
    rows("filters",visitRows.filter(r=>r.event==="cost_filter").map(r=>[label(r.bucket),value(r.count)]),"Нет доступных измеренных фильтров");
    const arrivals=aEnabled?objectRows(analytics.arrival_counts).map(([k,v])=>["Канал: "+k,v]):[];
    const viewport=vEnabled?visitRows.filter(r=>r.event==="device_class").map(r=>[label(r.bucket),value(r.count)]):[];
    const coarse=aEnabled?objectRows(analytics.viewport_counts):[];
    rows("arrival",[...arrivals,...(viewport.length?viewport:coarse)]);
    rows("regions",aEnabled?objectRows(analytics.selected_state_counts):[]);
    rows("daily",aEnabled?(analytics.daily_activity_counts||[]).slice(-90).map(r=>[r.utc_date,suppressed(r.events)]):[]);
    const h=data.host_snapshot||{},worker=data.worker_process_health||{},lat=data.response_latency_bucket_upper_ms||{},classes=data.http_status_classes||{};
    const toMiB=n=>Number.isFinite(n)?value(n/1048576)+" MiB":unavailable;
    rows("health",[
      ["Ответы API",value(data.api_responses_observed)],
      ["Ошибки HTTP 5xx",value(classes["5xx"])],
      ["Исключения приложения",value(data.application_exceptions_observed)],
      ["Задержка p95 (верхняя граница)",Number.isFinite(lat.p95)?value(lat.p95)+" ms":unavailable],
      ["Память процесса",toMiB(worker.worker_current_rss_bytes)],
      ["Снимок AWS-хоста",h.status==="fresh"?"Свежий замер":statusText(h.status)],
      ["Статус приложения",data.measurement_window?"Доступно":unavailable]
    ]);
    by("health-note").textContent="API и память: текущий процесс с момента запуска, отдельно от выбранного периода посещений. Это не число людей.";
    report.hidden=false;
  }
  async function loadReport() {
    if (!csrf) return;
    const seq=++generation;
    clearReport();refresh.disabled=true;notice.textContent="Загрузка статистики…";
    try {
      const r=await call("/summary?hours="+encodeURIComponent(period.value),{method:"GET"});
      if (seq!==generation) return;
      if (r.status===401||r.status===503) {signedOut("Сессия истекла или вход недоступен. Войдите снова.",r.status===503);return;}
      if (!r.ok) throw Error("Unavailable");
      const data=await r.json();
      if (seq!==generation) return;
      render(data);
      notice.textContent="Последний успешный запрос: "+new Date().toLocaleString("ru-RU");
    } catch {
      if (seq===generation) notice.textContent="Не удалось получить статистику. Повторите позже.";
    } finally {
      if (seq===generation) refresh.disabled=false;
    }
  }
  async function initialize() {
    const seq=++generation;
    notice.textContent="Проверка защищённого входа…";
    try {
      const r=await call("/session",{method:"GET"});
      if (seq!==generation) return;
      if (r.status===503) {signedOut("Вход владельца ещё не настроен на сервере.",true);return;}
      if (!r.ok) throw Error("Unavailable");
      const result=await r.json();
      if (seq!==generation) return;
      if (result.status==="signed_in") {signedIn(result.csrf);await loadReport();}
      else signedOut("Введите пароль владельца.");
    } catch {if(seq===generation)signedOut("Проверка входа недоступна. Обновите страницу.",true);}
  }
  by("login-form").addEventListener("submit",async e=>{
    e.preventDefault();
    const seq=++generation, credential=password.value;password.value="";
    loginButton.disabled=true;notice.textContent="Проверка пароля…";
    try {
      const r=await call("/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({password:credential})});
      if(seq!==generation)return;
      if(r.status===429){signedOut("Слишком много попыток. Повторите через пять минут.");return;}
      if(r.status===401){signedOut("Неверный пароль.");return;}
      if(r.status===503){signedOut("Вход владельца ещё не настроен.",true);return;}
      if(!r.ok)throw Error("Unavailable");
      const data=await r.json();
      if(seq!==generation)return;
      signedIn(data.csrf);await loadReport();
    }catch{if(seq===generation)signedOut("Ошибка входа. Повторите позже.");}
    finally{if(seq===generation)loginButton.disabled=false;}
  });
  refresh.addEventListener("click",loadReport);
  period.addEventListener("change",loadReport);
  logout.addEventListener("click",async()=>{
    if(!csrf)return;
    const seq=++generation, key=csrf;
    clearReport();logout.disabled=true;refresh.disabled=true;notice.textContent="Завершение сессии…";
    try{
      const r=await call("/logout",{method:"POST",headers:{"X-Owner-CSRF":key}});
      if(seq!==generation)return;
      if(!r.ok)throw Error("Logout rejected");
      signedOut("Вы вышли из панели.");
    }catch{if(seq===generation){logout.disabled=false;refresh.disabled=false;notice.textContent="Не удалось завершить сессию. Повторите выход.";}}
  });
  window.addEventListener("pagehide",()=>{generation++;csrf=null;password.value="";clearReport();dashboard.hidden=true;logout.hidden=true;loginCard.hidden=true;});
  window.addEventListener("pageshow",e=>{if(e.persisted)initialize();});
  initialize();
})();
