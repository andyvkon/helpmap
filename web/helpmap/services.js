"use strict";
const categories = document.getElementById("directory-category");
const results = document.getElementById("directory-links");
const status = document.getElementById("directory-status");

const t=(key,params)=>window.HelpMapPublicContent.t(key,params);
let directoryData=null, failed=false;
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
    link.textContent = t(entry.title);
    link.style.display = "inline-flex";
    link.style.minHeight = "44px";
    link.style.alignItems = "center";
    li.append(link);
    results.append(li);
  }
  status.removeAttribute("data-page-text");
  status.textContent = t("{n} public directory links",{n:window.HelpMapI18n.number(results.childElementCount)});
}

async function init() {
  try {
    const response = await fetch("data/directories.json");
    if (!response.ok) throw new Error("Unable to load directory.");
    const data = await response.json();
    directoryData=data;
    for (const [key, label] of Object.entries(data.categories)) {
      const option = new Option(t(label), key);
      categories.append(option);
    }
    categories.addEventListener("change", () => render(data));
    render(data);
  } catch {
    status.removeAttribute("data-page-text");
  failed=true;status.textContent = t("Directory temporarily unavailable. You can still search the map.");
  }
}

document.addEventListener("helpmap:languagechange",()=>{
 if(directoryData){for(const option of categories.options){if(option.value)option.textContent=t(directoryData.categories[option.value]);}render(directoryData);}
 else if(failed)status.textContent=t("Directory temporarily unavailable. You can still search the map.");
});
init();
