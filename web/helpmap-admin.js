"use strict";
const token = document.getElementById("token");
const status = document.getElementById("status");
const list = document.getElementById("list");
const filter = document.getElementById("filter");
let loadGeneration = 0;

async function adminRequest(path, method = "GET", body) {
  if (!token.value) {
    token.focus();
    throw new Error("Введите X-Admin-Token.");
  }
  const response = await fetch(path, {
    method,
    cache: "no-store",
    headers: { "X-Admin-Token": token.value, "Accept": "application/json", ...(body ? {"Content-Type":"application/json"} : {}) },
    ...(body ? {body:JSON.stringify(body)} : {}),
  });
  if (!response.ok) {
    if (response.status === 401) token.focus();
    throw new Error(`Ошибка API: ${response.status}`);
  }
  return response.json();
}

async function loadResources() {
  const generation = ++loadGeneration;
  list.replaceChildren();
  status.textContent = "";
  try {
    const state = filter.value === "published" ? "published" : "draft";
    const items = await adminRequest(`/api/v2/grants/?include_status=${state}`);
    if (generation !== loadGeneration) return;
    for (const item of items) {
      if (!Number.isSafeInteger(item.id)) continue;
      const row = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = `${item.title || "Без названия"} (id=${item.id})`;
      label.append(document.createElement("br"), document.createTextNode([item.category,item.address,item.city,item.state,item.zip].filter(Boolean).join(" · ")));
      const publish = document.createElement("button");
      publish.type = "button";
      const action = state === "published" ? "unpublish" : "publish";
      publish.textContent = action === "publish" ? "Опубликовать" : "В черновик";
      publish.addEventListener("click", async () => {
        publish.disabled = true;
        try {
          await adminRequest(`/api/v2/grants/${item.id}/${action}`, "PATCH");
          await loadResources();
        } catch (error) {
          status.textContent = error.message;
          publish.disabled = false;
        }
      });
      row.append(label, publish);
      list.append(row);
    }
    status.textContent = list.childElementCount ? `Записей: ${list.childElementCount}` : "Записей нет.";
  } catch (error) {
    if (generation === loadGeneration) status.textContent = error.message;
  }
}

document.getElementById("loadResources").addEventListener("click", loadResources);
filter.addEventListener("change", loadResources);
token.addEventListener("keydown", event => {
  if (event.key === "Enter") loadResources();
});
token.addEventListener("input", () => {
  ++loadGeneration;
  list.replaceChildren();
  status.textContent = "";
});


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
        label.textContent = `#${item.resource_id} · ${item.title || "Ресурс отсутствует"} · ${item.city || ""} ${item.state || ""} — ${item.accurate ? "Информация верна" : "Требуется проверка"}`;
        label.append(document.createElement("br"),document.createTextNode(item.reasons.map(key=>reasons[key]||key).join(" · ")));
        if (item.note) label.append(document.createElement("br"),document.createTextNode(item.note));
        label.append(document.createElement("br"),document.createTextNode(new Date(item.created_at*1000).toLocaleString()));
        li.append(label);
        if (!item.reviewed_at) {
          const done = document.createElement("button"); done.type="button"; done.textContent="Рассмотрено";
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
