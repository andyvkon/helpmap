"use strict";
const assert=require("node:assert/strict"),H=require("../web/helpmap/opening-hours.js");
const base={category:"jobs",title:"Synthetic public office",source_url:"https://example.invalid",source_record_id:"synthetic"};
const placeholders=["Hours not confirmed"," HOURS   NOT CONFIRMED. ","Not confirmed","unknown","N/A","Not available","Hours not listed","—","Horario no confirmado","Години не підтверджено","Часы не подтверждены"];
const real=["Mon 9am-noon; call before visiting.","2nd & 4th Friday 2:00-3:00pm | Holiday notice: Closed: December 25","Hours not confirmed; call for appointment at 9 AM","Call for hours","Closed","By appointment only","Horario no confirmado; lunes 9–12","Години не підтверджено; понеділок 9–12","Часы не подтверждены; понедельник 9–12"];
global.HelpMapI18n={t:k=>k};
const doc={createElement:()=>({children:[],dataset:{},classList:{toggle(){}},appendChild(n){this.children.push(n)}})};
function host(){return {ownerDocument:doc,children:[],replaceChildren(){this.children=[]},appendChild(n){this.children.push(n)}}}
for(const raw of placeholders){const r={...base,working_hours:raw};assert.equal(H.profile(r).raw,"",raw);const n=host();H.mount(n,r);assert.equal(n.hidden,true,raw);assert.equal(n.children.length,0,raw);}
for(const raw of real){const r={...base,working_hours:raw};assert.equal(H.profile(r).raw,raw);const n=host();H.mount(n,r);assert.equal(n.hidden,false,raw);assert.equal(n.children.length,4,raw);assert.equal(H.profile(r).status,"hoursStatusUnknown");}
const schedule={basis:"source-confirmed",timezone:"America/Chicago",valid_from:"2026-12-01",valid_through:"2026-12-31",exceptions_confirmed_from:"2026-12-01",exceptions_confirmed_through:"2026-12-31",weekly:[[[540,1020]],[[540,1020]],[[540,1020]],[[540,1020]],[[540,1020]],[],[]],exceptions:{"2026-12-25":[]}};
const s={...base,working_hours:"Hours not confirmed",operating_hours:schedule};
for(const [day,status] of [["2026-12-24T16:00:00Z","hoursOpenScheduled"],["2026-12-25T16:00:00Z","hoursClosedScheduled"],["2026-12-26T16:00:00Z","hoursClosedScheduled"],["2027-01-01T16:00:00Z","hoursStatusUnknown"]]){
 const now=new Date(day),p=H.profile(s,now),n=host();H.mount(n,s,now);assert.equal(p.raw,"");assert.equal(p.status,status);assert.equal(n.hidden,status==="hoursStatusUnknown");
}
for(const r of [base,{...base,confidential:true,working_hours:"Mon 9–5",operating_hours:schedule},{...base,category:"emergency-shelter",working_hours:"Mon 9–5",operating_hours:schedule}]){
 const n=host();H.mount(n,r,new Date("2026-12-24T16:00:00Z"));assert.equal(n.hidden,true);
}
console.log("PASS: 11 exact placeholders hidden, 9 negatives retained as reported, 4 structured dates unaffected, 3 missing/protected hidden");
