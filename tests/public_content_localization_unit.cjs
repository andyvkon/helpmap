const assert=require('node:assert/strict'), fs=require("node:fs"), vm=require("node:vm");
const i18n=fs.readFileSync("web/helpmap/i18n.js","utf8"), content=fs.readFileSync("web/helpmap/public-content-i18n.js","utf8");
const rows=Object.values(JSON.parse(content.match(/const dictionaries = (\{[\s\S]*?\});\n  const locales/)[1]));
assert.ok(rows.length>=200);
assert.ok(rows.every(r=>r.length===4&&r.every(x=>typeof x==="string"&&x.trim())));
const nodes=rows.map(([key])=>({dataset:{pageText:key},textContent:key}));
const storage=new Map(),events={};
const document={
 documentElement:{lang:"en"},
 querySelectorAll(sel){return sel==="[data-page-text]"?nodes:[]},
 getElementById(){return null},
 addEventListener(event,cb){(events[event]??=[]).push(cb)},
 dispatchEvent(event){for(const cb of events[event.type]||[])cb(event)}
};
const localStorage={getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)};
const window={localStorage};
const ctx=vm.createContext({window,document,Intl,CustomEvent:class{constructor(type,init){this.type=type;this.detail=init.detail}}});
vm.runInContext(i18n,ctx);vm.runInContext(content,ctx);
assert.equal(document.documentElement.lang,"en");
for (const [i,lang] of ["en","es","uk","ru"].entries()){
 window.HelpMapI18n.setLanguage(lang);
 assert.equal(document.documentElement.lang,lang);
 assert.equal(storage.get("helpmap.language"),lang);
 for(const [j,row] of rows.entries()){
  const expected=row[i].replace(/\{\w+\}/g,"");
  assert.equal(nodes[j].textContent,expected,row[0]);
 }
}
assert.equal(window.HelpMapPublicContent.t("{n} mapped points",{n:"1 234"}),"Точек на карте: 1 234");
assert.equal(window.HelpMapPublicContent.t("Official source unchanged"),"Official source unchanged");
for(const file of ["impact.html","roadmap.html","services.html","statistics.html"]){
 const markup=fs.readFileSync("web/helpmap/"+file,"utf8");
 assert.ok(markup.includes("public-content-i18n.js"),file);
 assert.ok(markup.includes('id="helpmapLanguage"'),file);
 assert.ok(!markup.includes("Mission and evaluation notes are in English"),file);
 assert.ok(!markup.includes("Technical milestone notes are in English"),file);
 // Every authored marker references a real dictionary entry, resolving HTML escapes.
 for (const m of markup.matchAll(/data-page-(?:text|label)="([^"]+)"/g)){
  const key=m[1].replace(/&amp;/g,"&").replace(/&quot;/g,'"').replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&#39;/g,"'");
  assert.ok(rows.some(r=>r[0]===key),file+": "+key);
 }
}
console.log("PASS public content "+rows.length*4+" locale strings, all authored markers, language selection, parameter and unknown-key safety.");
