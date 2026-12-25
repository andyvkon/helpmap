'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
class El {
 constructor(id){this.id=id;this.children=[];this.handlers={};this.disabled=false;this.value="";this.textContent="";}
 addEventListener(event,fn){(this.handlers[event]??=[]).push(fn)}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(...nodes){this.children=nodes}
 get childElementCount(){return this.children.length}
 focus(){focused=this.id}
 fire(event,params={}){return Promise.all((this.handlers[event]||[]).map(fn=>fn(params)))}
}
let focused='', requests=[], sequence=0;
const ids=new Map(), get=id=>{if(!ids.has(id))ids.set(id,new El(id));return ids.get(id)};
get("filter").value="draft";get("status");get("prevResources").disabled=true;get("nextResources").disabled=true;
let fixtures=Array.from({length:121},(_,i)=>({id:String(i+1),title:"Fixture "+(i+1),status:"draft",category:"jobs",city:"Test"}));fixtures[120].id="9223372036854775807";
const pending=[];
async function fetch(url,opts){
 requests.push({url,opts});let path=new URL(url,"https://local.test");
 if(opts.headers["X-Admin-Token"]!=="test")return {ok:false,status:401};
 if(opts.method==="PATCH"){
  const item=fixtures.find(x=>x.id===path.pathname.split("/")[4]); if(item)item.status=path.pathname.endsWith("/publish")?"published":"draft";
  return {ok:true,json:async()=>({ok:true})};
 }
 assert.equal(path.pathname,"/api/v2/admin/resources");
 const p=path.searchParams;let all=fixtures.filter(x=>x.status===p.get("status")&&(!p.get("q")||x.title.includes(p.get("q")))).sort((a,b)=>BigInt(a.id)>BigInt(b.id)?-1:1);
 let page=all.filter(x=>!p.has("before")||BigInt(x.id)<BigInt(p.get("before")));
 const result={items:page.slice(0,50),total:all.length,next_before:page.length>50?page[49].id:null};
 if(sequence===1){return await new Promise(resolve=>pending.push(()=>resolve({ok:true,json:async()=>result})))}
 return {ok:true,json:async()=>result}
}
const ctx={document:{getElementById:get,createElement:tag=>new El(tag),createTextNode:txt=>txt},location:{hostname:"local.test"},fetch,URLSearchParams,AbortController,console};
vm.createContext(ctx);vm.runInContext(fs.readFileSync('web/helpmap-admin.js','utf8'),ctx);
const tick=()=>new Promise(resolve=>setImmediate(resolve));async function fire(id,event='click'){get(id).fire(event);await tick()}
(async()=>{
 await fire('loadResources');assert.match(get('status').textContent,/Введите/);get('token').value='bad';await fire('loadResources');assert.match(get('status').textContent,/401/);
 get('token').value='test';await fire('loadResources');assert.equal(get('list').children.length,50);assert.match(get('status').textContent,/121/);assert.match(get('list').children[0].children[0].textContent,/9223372036854775807/);
 await fire('nextResources');assert.match(get('status').textContent,/Страница: 2/);assert.equal(get('list').children.length,50);assert.equal(focused,'status');
 await fire('nextResources');assert.equal(get('list').children.length,21);assert.equal(get('nextResources').disabled,true);
 await fire('prevResources');assert.equal(get('list').children.length,50);
 await get('list').children[0].children[1].fire('click');assert.match(get('status').textContent,/120/);assert.match(get('status').textContent,/Страница: 2/);
 get('filter').value='published';await fire('filter','change');assert.equal(get('list').children.length,1);
 get('filter').value='draft';get('resourceSearch').value='Fixture 12';await fire('resourceSearch','input');assert.equal(get('list').children.length,0);await fire('loadResources');assert.equal(get('list').children.length,3);
 // Pending old search is aborted and its stale completion cannot repopulate the list.
 sequence=1;get('resourceSearch').value='';get('loadResources').fire('click');await tick();assert.equal(pending.length,1);sequence=0;get('token').value='';await fire('token','input');assert.equal(requests.at(-1).opts.signal.aborted,true);pending[0]();await tick();assert.equal(get('list').children.length,0);assert.equal(get('status').textContent,'');
 assert.ok(requests.every(x=>x.opts.cache==='no-store'));
 console.log('Actual admin JS in simulated DOM: token denial; 3-page navigation; high ID; same-page moderation; search; pending-request cancellation and stale suppression passed. Not a physical browser.');
})().catch(e=>{console.error(e);process.exitCode=1});
