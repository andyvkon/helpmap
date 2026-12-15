"use strict";
const categories = document.getElementById("directory-category");
const results = document.getElementById("directory-links");
const status = document.getElementById("directory-status");

function render(data) {
  const filtered = data.directories.filter((row) => !categories.value || row.category === categories.value);
  results.replaceChildren();
  for (const entry of filtered) {
    const url = new URL(entry.url);
    if (url.protocol !== "https:") continue;
    const li = document.createElement("li");
    const link = document.createElement("a");
    link.href = url.href;
    link.referrerPolicy = "no-referrer";
    link.textContent = entry.title;
    link.style.display = "inline-flex";
    link.style.minHeight = "44px";
    link.style.alignItems = "center";
    li.append(link);
    results.append(li);
  }
  status.textContent = results.childElementCount + " public directory links";
}

async function init() {
  try {
    const response = await fetch("data/directories.json");
    if (!response.ok) throw new Error("Unable to load directory.");
    const data = await response.json();
    for (const [key, label] of Object.entries(data.categories)) {
      const option = new Option(label, key);
      categories.append(option);
    }
    categories.addEventListener("change", () => render(data));
    render(data);
  } catch {
    status.textContent = "Directory temporarily unavailable. You can still search the map.";
  }
}

init();
