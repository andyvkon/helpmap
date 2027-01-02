"use strict";
const token = document.getElementById("token");
const status = document.getElementById("status");
const list = document.getElementById("list");
const filter = document.getElementById("filter");
let loadGeneration = 0;

async function adminRequest(path, method = "GET", body, signal) {
  if (!token.value) {
    token.focus();
    throw new Error("Введите X-Admin-Token.");
  }
  const response = await fetch(path, {
    method,
    cache: "no-store",
    signal,
    headers: { "X-Admin-Token": token.value, "Accept": "application/json", ...(body ? {"Content-Type":"application/json"} : {}) },
    ...(body ? {body:JSON.stringify(body)} : {}),
  });
  if (!response.ok) {
    if (response.status === 401) token.focus();
    throw new Error(`Ошибка API: ${response.status}`);
  }
  return response.json();
}

const search = document.getElementById("resourceSearch");
const prevResources = document.getElementById("prevResources");
const nextResources = document.getElementById("nextResources");
let listAbort = null, before = null, nextBefore = null, previous = [];
const PAGE_SIZE = 50;
function resetResources() {
  ++loadGeneration;
  listAbort?.abort();
  before = nextBefore = null;
  previous = [];
  list.replaceChildren();
  status.textContent = "";
  prevResources.disabled = nextResources.disabled = true;
}
async function loadResources(restart = true, focus = false) {
  if (restart) resetResources();
  const generation = ++loadGeneration;
  listAbort?.abort();
  const controller = new AbortController();
  listAbort = controller;
  const state = filter.value === "published" ? "published" : "draft";
  const q = search.value;
  const cursor = before;
  list.replaceChildren();
  prevResources.disabled = nextResources.disabled = true;
  status.textContent = "Загрузка…";
  try {
    const params = new URLSearchParams({status: state, limit: String(PAGE_SIZE)});
    if (q) params.set("q", q);
    if (cursor !== null) params.set("before", cursor);
    const result = await adminRequest("/api/v2/admin/resources?" + params, "GET", undefined, controller.signal);
    if (generation !== loadGeneration) return;
    if (!result.items.length && previous.length) {
      before = previous.pop();
      return loadResources(false, focus);
    }
    nextBefore = result.next_before;
    for (const item of result.items) {
      const row = document.createElement("li");
      row.className = "list-group-item";
      const label = document.createElement("span");
      label.textContent = `${item.title || "Без названия"} (id=${item.id})`;
      label.append(document.createElement("br"), document.createTextNode([item.category,item.address,item.city,item.state,item.zip].filter(Boolean).join(" · ")));
      const publish = document.createElement("button");
      publish.type = "button";
      publish.className = "btn btn-outline-secondary btn-sm";
      const action = state === "published" ? "unpublish" : "publish";
      publish.textContent = action === "publish" ? "Опубликовать" : "В черновик";
      publish.addEventListener("click", async () => {
        publish.disabled = true;
        try {
          await adminRequest(`/api/v2/grants/${item.id}/${action}`, "PATCH");
          if (generation === loadGeneration) await loadResources(false, true);
        } catch (error) {
          if (generation === loadGeneration) {
            status.textContent = error.message;
            publish.disabled = false;
          }
        }
      });
      row.append(label, publish);
      list.append(row);
    }
    status.textContent = `Показано: ${result.items.length}. Всего записей: ${result.total}. Страница: ${previous.length + 1}.`;
    prevResources.disabled = previous.length === 0;
    nextResources.disabled = nextBefore === null;
    if (focus) status.focus();
  } catch (error) {
    if (generation === loadGeneration) {
      status.textContent = error.message;
      // Previous remains a recovery path after a failed page request.
      prevResources.disabled = previous.length === 0;
      if (focus) status.focus();
    }
  }
}
document.getElementById("loadResources").addEventListener("click", () => loadResources());
filter.addEventListener("change", () => loadResources());
nextResources.addEventListener("click", () => {
  if (nextBefore === null) return;
  previous.push(before);
  before = nextBefore;
  loadResources(false, true);
});
prevResources.addEventListener("click", () => {
  if (!previous.length) return;
  before = previous.pop();
  loadResources(false, true);
});
search.addEventListener("input", resetResources);
search.addEventListener("keydown", event => {
  if (event.key === "Enter") loadResources();
});
token.addEventListener("keydown", event => {
  if (event.key === "Enter") loadResources();
});
token.addEventListener("input", resetResources);


// Never store the token or the private CSV in browser storage.
if (location.hostname === "staging.myhelpmap.com") {
  const section = document.getElementById("reviewImport"), file = document.getElementById("reviewFile"),
      previewButton = document.getElementById("reviewPreview"), applyButton = document.getElementById("reviewApply"),
      message = document.getElementById("reviewStatus"), details = document.getElementById("reviewDetails"),
      outcomes = document.getElementById("reviewOutcomes");
  section.hidden = false;
  let prepared = null, running = false, generation = 0;
  function reset() { generation++; prepared = null; applyButton.disabled = true; details.hidden = true; message.textContent = ""; }
  file.addEventListener("change", reset);
  token.addEventListener("input", reset);
  async function submit(apply) {
    if (running) return;
    if (apply && !prepared) return;
    const current = ++generation, data = prepared;
    running = true; previewButton.disabled = applyButton.disabled = true; file.disabled = true;
    try {
      const chosen = file.files[0];
      if (!chosen || chosen.size > 2_000_000) throw new Error("Выберите CSV до 2 МБ.");
      const csv = apply ? data.csv : await chosen.text();
      const result = await adminRequest("/api/v2/staging/review-import/" + (apply ? "apply" : "preview"), "POST",
        {csv_text: csv, ...(apply ? {preview_digest:data.digest} : {})});
      if (current !== generation) return;
      message.textContent = `Строк: ${result.rows}; новые черновики: ${result.new_draft}; дубликаты: ${result.duplicate}; удержано: ${result.held}` +
        (apply ? `; реально добавлено: ${result.inserted}.` : ". Проверьте результат перед добавлением.");
      outcomes.textContent = result.outcomes.map(([line,state,reason]) => `${line}: ${state} ${reason}`).join("\n");
      details.hidden = false;
      prepared = apply ? null : {csv, digest:result.preview_digest, count:result.new_draft};
      if (apply) { filter.value="draft"; await loadResources(); }
    } catch(error) {
      prepared=null; message.textContent=error.message;
    } finally {
      running=false; file.disabled=false; previewButton.disabled=false; applyButton.disabled=!prepared?.count;
    }
  }
  previewButton.addEventListener("click",()=>submit(false));
  applyButton.addEventListener("click",()=>submit(true));
}


// Separate moderation queue; use textContent for all visitor-provided text.
{
  const queue = document.getElementById("feedbackList"), message = document.getElementById("feedbackStatus");
  const selector = document.getElementById("feedbackFilter"), load = document.getElementById("feedbackLoad");
  const next = document.getElementById("feedbackNext");
  let generation = 0, cursor = null;
  const reasons = {contact:"Адрес/контакты", services:"Услуги", cost_eligibility:"Стоимость/условия", closed:"Закрыто", hours:"Часы работы", other:"Другое"};
  function reset() { generation++; cursor = null; queue.replaceChildren(); message.textContent = ""; next.disabled = true; }
  async function loadFeedback(before = null) {
    const current = ++generation;
    queue.replaceChildren(); next.disabled = true;
    try {
      const params = new URLSearchParams({limit:"50", reviewed:String(selector.value==="reviewed")});
      if (before) params.set("before",String(before));
      const result = await adminRequest("/api/v2/admin/feedback?" + params);
      if (current !== generation) return;
      message.textContent = result.items.length ? `Показано: ${result.items.length}. В этой и следующих страницах: ${result.remaining}` : "Отзывов нет.";
      for (const item of result.items) {
        const li = document.createElement("li"), label = document.createElement("span");
        li.className = "list-group-item";
        label.textContent = `#${item.resource_id} · ${item.title || "Ресурс отсутствует"} · ${item.city || ""} ${item.state || ""} — ${item.accurate ? "Информация верна" : "Требуется проверка"}`;
        label.append(document.createElement("br"),document.createTextNode(item.reasons.map(key=>reasons[key]||key).join(" · ")));
        if (item.note) label.append(document.createElement("br"),document.createTextNode(item.note));
        label.append(document.createElement("br"),document.createTextNode(new Date(item.created_at*1000).toLocaleString()));
        li.append(label);
        if (!item.reviewed_at) {
          const done = document.createElement("button"); done.type="button"; done.textContent="Рассмотрено"; done.className="btn btn-outline-secondary btn-sm";
          done.addEventListener("click",async()=>{
            done.disabled=true;
            try { await adminRequest(`/api/v2/admin/feedback/${item.id}/reviewed`,"PATCH"); if(current===generation) await loadFeedback(before); }
            catch(error){ if(current===generation){message.textContent=error.message;done.disabled=false;} }
          });
          li.append(done);
        }
        queue.append(li);
      }
      cursor = result.items.at(-1)?.id || null;
      next.disabled = !cursor || result.remaining<=result.items.length;
    } catch(error){ if(current===generation) message.textContent=error.message; }
  }
  load.addEventListener("click",()=>loadFeedback());
  next.addEventListener("click",()=>loadFeedback(cursor));
  selector.addEventListener("change",()=>{reset();loadFeedback();});
  token.addEventListener("input",reset);
}
