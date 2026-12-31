"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const H=require("../web/helpmap/opening-hours.js");
const at=s=>new Date(s);
const regular=()=>({
  basis:"source-confirmed",timezone:"America/Chicago",
  valid_from:"2026-01-01",valid_through:"2026-12-31",
  exceptions_confirmed_from:"2026-01-01",exceptions_confirmed_through:"2026-12-31",
  weekly:[[[540,1020]],[[540,1020]],[[540,1020]],[[540,1020]],[[540,1020]],[],[]],
  exceptions:{"2026-12-25":[]}
});
const open="hoursOpenScheduled",closed="hoursClosedScheduled",unknown="hoursStatusUnknown";
const expect=(s,date,status)=>assert.equal(H.scheduledStatus(s,at(date)),status,date);
expect(regular(),"2026-12-23T15:00:00Z",open); // 9am Central winter
expect(regular(),"2026-12-23T14:59:59Z",closed);
expect(regular(),"2026-12-23T23:00:00Z",closed); // end exclusive
expect(regular(),"2026-07-22T14:00:00Z",open); // Central daylight time
expect(regular(),"2026-07-22T13:59:59Z",closed);
expect(regular(),"2026-12-25T17:30:00Z",closed); // confirmed holiday exception
expect({...regular(),exceptions:{"2026-12-25":[[600,720]]}},"2026-12-25T16:00:00Z",open);
expect({...regular(),exceptions_confirmed_through:"2026-12-24"},"2026-12-25T17:00:00Z",unknown);
expect({...regular(),valid_through:"2026-12-22"},"2026-12-23T17:00:00Z",unknown);
expect({...regular(),valid_from:"2026-02-30"},"2026-12-23T17:00:00Z",unknown);
expect({...regular(),timezone:"UTC+06:00"},"2026-12-23T17:00:00Z",unknown);
expect({...regular(),timezone:"America/NotARealZone"},"2026-12-23T17:00:00Z",unknown);
expect({...regular(),timezone:"America/Los_Angeles"},"2026-12-23T15:00:00Z",closed);
expect({...regular(),timezone:"America/Los_Angeles"},"2026-12-23T17:00:00Z",open);
const overnight={...regular(),weekly:[[[1320,1440]],[[0,120]],[],[],[],[],[]],exceptions:{}};
expect(overnight,"2026-12-22T05:30:00Z",open); // Mon 23:30 CT
expect(overnight,"2026-12-22T06:00:00Z",open); // Tue midnight CT
expect(overnight,"2026-12-22T07:59:59Z",open);
expect(overnight,"2026-12-22T08:00:00Z",closed);
expect({...overnight,exceptions:{"2026-12-22":[]}},"2026-12-22T07:00:00Z",closed); // civil-day override
const fall={...regular(),weekly:[[],[],[],[],[],[],[[60,120]]],exceptions:{}};
expect(fall,"2026-11-01T06:30:00Z",open); // both repeated 1:30s
expect(fall,"2026-11-01T07:30:00Z",open);
expect(fall,"2026-11-01T08:00:00Z",closed);
const spring={...fall,weekly:[[],[],[],[],[],[],[[60,180]]]};
expect(spring,"2026-03-08T07:59:59Z",open);
expect(spring,"2026-03-08T08:00:00Z",closed); // nonexistent 2am no fabricated wall time
for(const s of [
 null,{}, {...regular(),basis:"inferred"}, {...regular(),weekly:[]}, {...regular(),weekly:[[[1380,120]],[],[],[],[],[],[]]},
 {...regular(),weekly:[[[540,1020],[900,1100]],[],[],[],[],[],[]]},
 {...regular(),weekly:[[[540,1441]],[],[],[],[],[],[]]}, {...regular(),weekly:[[["540",1020]],[],[],[],[],[],[]]},
 {...regular(),exceptions:{"2026-12-25":null}}, {...regular(),exceptions:{"2026-02-30":[]}}, {...regular(),exceptions:[]}
])expect(s,"2026-12-23T17:00:00Z",unknown);
assert.equal(H.scheduledStatus(regular(),new Date(NaN)),unknown);
for(const text of [
 "24 hours daily","By appointment","2nd & 4th Friday 2:00-3:00pm | Holiday notice: Closed: December 25",
 "Tue 2–6 pm; Thu 9 am–1 pm; closed Dec 24 and Dec 31, 2026","Sunday 1–3 pm or until supplies run out"
]){
 const p=H.profile({working_hours:text,weekly_service_hours:40},at("2026-12-25T17:00:00Z"));
 assert.equal(p.raw,text);assert.equal(p.status,unknown);
}
assert.equal(H.profile({weekly_service_hours:40}).raw,"");
assert.equal(H.profile({working_hours:"   "}).raw,"");
assert.equal(H.profile({working_hours:{text:"Monday"}}).raw,"");
assert.equal(H.profile({working_hours:"a".repeat(1001)}).raw,"");
const evidence={source_url:"https://example.org/hours",source_record_id:"id:123",operating_hours:regular()};
assert.equal(H.profile(evidence,at("2026-12-23T15:00:00Z")).status,open);
assert.equal(H.profile({...evidence,source_record_id:""},at("2026-12-23T15:00:00Z")).status,unknown);
for(const c of ["shelter","emergency-shelter","domestic-violence","domestic_violence"]){
 const p=H.profile({...evidence,category:c,working_hours:"unsafe contact details"},at("2026-12-23T15:00:00Z"));
 assert.deepEqual([p.raw,p.status],["",unknown]);
}
// Minimal DOM contract: mount uses textContent (never HTML), marks all labels
// for existing four-language updater and removes stale content when reopened.
class E{
 constructor(tag){this.tag=tag;this.dataset={};this.children=[];this.ownerDocument=doc;this.classList={toggle:()=>{}};this.textContent="";}
 appendChild(e){this.children.push(e);return e;}
 replaceChildren(){this.children=[];}
}
const doc={createElement:t=>new E(t)};
global.HelpMapI18n={t:k=>k};
const n=new E("div"), unsafe="<script>alert(1)</script>";
H.mount(n,{working_hours:unsafe});
assert.equal(n.children[2].textContent,unsafe);
assert.equal(n.children[3].dataset.i18n,"hoursHolidayNote");
assert.equal(n.children[0].children[1].dataset.i18n,"hoursReportedUnconfirmed");
assert.equal(H.profile({working_hours:"private",protected_address:true}).raw,"");
assert.equal(H.profile({working_hours:"private",title:"Confidential office"}).raw,"");
H.mount(n,{});assert.equal(n.children.length,0);assert.equal(n.hidden,true);H.mount(n,{working_hours:"Mon-Fri 9am-5pm"});assert.equal(n.hidden,false);assert.ok(n.children.length>0);
const index=fs.readFileSync(require.resolve("../web/helpmap/index.html"),"utf8");
const resource=fs.readFileSync(require.resolve("../web/helpmap/resource.html"),"utf8");
const rjs=fs.readFileSync(require.resolve("../web/helpmap/resource-page.js"),"utf8");
const i18n=fs.readFileSync(require.resolve("../web/helpmap/i18n.js"),"utf8");
const template=require("../web/helpmap/resource-link.js").cardTemplate;
assert.ok(index.includes("card.mount(r,i18n,rememberNavigation)"));
assert.ok(template().contact.includes('id="detailOpeningHours"'));
assert.ok(template({standalone:true}).contact.includes('id="resourceOpeningHours"'));
assert.ok(rjs.includes("card.mount("));
assert.ok(!rjs.includes('field(fields,"hours",r.working_hours)'));
for(const k of ["hoursStatusUnknown","hoursReportedUnconfirmed","hoursSourceReported","hoursOpenScheduled","hoursClosedScheduled","hoursHolidayNote"]){
 const line=i18n.split("\n").find(l=>l.trim().startsWith(k+":"));
 assert.ok(line&&JSON.parse(line.slice(line.indexOf("[")).replace(/,\s*$/,"")).length===4,k);
}
console.log("PASS: conservative existing raw source text, no fake status; confirmed local schedule/exception/DST/overnight and malformed input; protected-category guard; safe DOM and four locales.");
