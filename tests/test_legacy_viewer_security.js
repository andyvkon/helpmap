"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const source = fs.readFileSync(path.join(__dirname,"../web/viewer.html"),"utf8");
const script = source.split("<script>")[1].split("</script>")[0];
const elements = new Map();
class Element {
  constructor(tag) { this.tag = tag; this.children = []; }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  set innerHTML(_) { throw new Error("unsafe HTML assignment"); }
}
const context = vm.createContext({
  URL, Date, console,
  document:{createElement: tag=>new Element(tag),getElementById:id=>{
    if(!elements.has(id)) elements.set(id,new Element("div")); return elements.get(id);
  }},
  localStorage:{getItem:()=>null,setItem:()=>{}}
});
vm.runInContext(script.slice(0,script.indexOf('document.getElementById(\'reload\').addEventListener')),context);
const bad = '<img src=x onerror="fixture">'; // inert test fixture
context.fixture = {title:bad,description:bad,deadline:bad,location:bad,link:"javascript:void(0)"};
context.cols = [{key:"title",label:"Title"},{key:"deadline",label:"Date"},{key:"link",label:"Link"}];
vm.runInContext("table('grants',[fixture],cols)",context);
const walk = node=>[node,...node.children.flatMap(walk)];
let all=walk(elements.get("grants"));
assert.ok(all.some(n=>n.textContent===bad));
assert.ok(!all.some(n=>n.tag==="a"));
assert.ok(!all.some(n=>n.tag==="img"));
vm.runInContext("cardMode=true;table('grants',[fixture],cols)", context);
all=walk(elements.get("grants"));
assert.equal(all.filter(n=>n.textContent===bad).length,4);
assert.ok(!all.some(n=>n.tag==="a"));
for (const link of ["javascript:void(0)","data:text/html,fixture","//other.example", "https://name:password@other.example/"]){
  context.link=link;
  assert.equal(vm.runInContext("safeLink(link)",context),null);
}
context.fixture.link="https://example.test/resource";
vm.runInContext("table('grants',[fixture],cols)",context);
const a=walk(elements.get("grants")).find(n=>n.tag==="a");
assert.equal(a.href,"https://example.test/resource");
assert.equal(a.rel,"noopener noreferrer");
assert.ok(!script.includes(".innerHTML"));
console.log("PASS: legacy viewer table/card literal rendering, unsafe scheme/credentials blocked, external HTTPS navigates safely, no HTML assignment.");
