"use strict";
const token = document.getElementById("token");
const status = document.getElementById("status");
const list = document.getElementById("list");
const filter = document.getElementById("filter");
let loadGeneration = 0;

async function adminRequest(path, method = "GET") {
  if (!token.value) {
    token.focus();
    throw new Error("Введите X-Admin-Token.");
  }
  const response = await fetch(path, {
    method,
    cache: "no-store",
    headers: { "X-Admin-Token": token.value, "Accept": "application/json" },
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
    if (!list.childElementCount) status.textContent = "Записей нет.";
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
