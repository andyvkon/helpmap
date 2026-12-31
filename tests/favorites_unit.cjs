const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
let writes=0;const storage=new Map(),handlers={},winHandlers={},elements=[];
function assertUnavailable(container){
  const [note,button]=container.children;
  assert.equal(container.children.length,2);
  assert.equal(note.attrs.role,"status");
  assert.equal(button.dataset.favoritePlaceholder,"true");
  assert.equal(button.disabled,true);
  assert.equal(button.events.click,undefined);
}
function el(tag='div') {const x={tag,children:[],attrs:{},dataset:{},classes:new Set(),events:{},isConnected:true,textContent:'',append(...nodes){this.children.push(...nodes)},appendChild(n){this.children.push(n)},setAttribute(k,v){this.attrs[k]=v},addEventListener(k,fn){this.events[k]=fn},classList:{toggle(k,on){if(on)x.classes.add(k);else x.classes.delete(k)}},click(){this.events.click?.()},replaceChildren(){this.children=[]},querySelector(){return null},querySelectorAll(){return[]},focus(){}};elements.push(x);return x;}
const window={location:{hostname:'myhelpmap.com'},HelpMapI18n:{language:'en'},addEventListener(k,fn){(winHandlers[k]??=[]).push(fn)}};
const document={documentElement:{lang:'en'},createElement:el,getElementById(){return null},addEventListener(k,fn){(handlers[k]??=[]).push(fn)},querySelectorAll(sel){return sel==='[data-favorite-key]'?elements.filter(e=>e.dataset.favoriteKey):sel==='[data-favorite-control],[data-favorite-placeholder]'?elements.filter(e=>e.dataset.favoriteControl):[]}};
const localStorage={getItem(k){return storage.get(k)||null},setItem(k,v){writes++;storage.set(k,v)},removeItem(k){writes++;storage.delete(k)}};
vm.runInNewContext(fs.readFileSync('web/helpmap/favorites.js','utf8'),{window,document,localStorage,navigator:{languages:['en']},URL,Set,Map});
const f=window.HelpMapFavorites,key='helpmap.favorites.jobcorps.v1',r={id:7,type:'food',status:'published',name:'Food Bank',address:'123 Private Way',lat:42.4,lng:-87.4,zip:'12345',phone:'5555551234'};
const c=el(),m=el(),l=el();f.decorate(m,r);f.decorate(l,r);const row=el();f.mountListAction(row,r,'name-7');const star=row.children[0];assert.equal(star.textContent,'☆');assert.equal(star.attrs['aria-describedby'],'name-7');f.mountAction(c,r);assert.equal(writes,0);const [button]=c.children;assert.equal(button.attrs['aria-pressed'],'false');star.click();assert.equal(star.textContent,'★');assert.equal(star.attrs['aria-pressed'],'true');assert.equal(button.attrs['aria-pressed'],'true');assert.equal(button.textContent,'★ Saved · Remove');assert.deepEqual(JSON.parse(storage.get(key)),[{id:7,name:'Food Bank'}]);assert.equal(m.classes.has('hm-is-favorite'),true);assert.equal(l.classes.has('hm-is-favorite'),true);const later=el();f.decorate(later,r);assert.equal(later.classes.has('hm-is-favorite'),true);button.click();assert.equal(star.textContent,'☆');assert.equal(star.attrs['aria-pressed'],'false');assert.equal(m.classes.has('hm-is-favorite'),false);assert.equal(storage.has(key),false);
for(const bad of [{...r,status:undefined},{...r,status:'draft'},{...r,type:'emergency-shelter'},{...r,type:'domestic_violence'},{...r,protected_address:true},{...r,name:r.address},{...r,id:'resource_2'}]){const q=el();f.mountAction(q,bad);assert.equal(q.children.length,0);}
const publicShelter=el();f.mountAction(publicShelter,{...r,type:'emergency-shelter',public_location:true});assert.equal(publicShelter.children.length,3);
for(const good of ['jobs','education','legal','affordable-housing','rental-assistance','medical','wic','tax-preparation','utility','clothing']){let q=el();f.mountAction(q,{...r,type:good});assert.equal(q.children.length,3);}
const old={name:'Sample Job Corps Center',url:'https://sample.jobcorps.gov/'};storage.set(key,JSON.stringify([old]));winHandlers.storage.forEach(fn=>fn({key}));const jc={...r,id:8,name:old.name,type:'jobs',source:'U.S. Department of Labor / Job Corps',sourceUrl:'https://www.jobcorps.gov/api/location-search?query_type=get_all',website:old.url};const q=el(),marker=el();f.mountAction(q,jc);f.decorate(marker,jc);assert.equal(q.children[0].attrs['aria-pressed'],'true');assert.equal(marker.classes.has('hm-is-favorite'),true);q.children[0].click();assert.equal(storage.has(key),false);
console.log('PASS: explicit generic save/remove; 10 category eligibility plus explicitly public shelter; 7 rejection cases; storage minimization; map/list synchronous highlights; future marker; legacy recognition/removal; zero passive writes.');

// Same synthetic browser and storage; new JS module with staging-only hostname.
window.location.hostname='staging.myhelpmap.com';
const timers=new Map();let timerId=0;
const setTimeout=(fn,ms)=>{assert.equal(ms,2000);timers.set(++timerId,fn);return timerId;};
const clearTimeout=id=>timers.delete(id);
vm.runInNewContext(fs.readFileSync('web/helpmap/favorites.js','utf8'),{window,document,localStorage,URL,Set,Map,WeakMap,setTimeout,clearTimeout});
const stage=window.HelpMapFavorites;const draft={...r,status:'draft',type:'jobs',id:19,name:'Synthetic employment office'};
const stageRow=el(),stageDetail=el(),stageMarker=el();
stage.mountListAction(stageRow,draft,'draft-title');stage.mountAction(stageDetail,draft);stage.decorate(stageMarker,draft);
const stageStar=stageRow.children[0];assert.equal(stageStar.textContent,'☆');stageStar.click();
assert.deepEqual(JSON.parse(storage.get(key)),[{id:19,name:draft.name,scope:'staging'}]);
assert.equal(stageDetail.children[0].attrs['aria-pressed'],'true');assert.equal(stageMarker.classes.has('hm-is-favorite'),true);
stageDetail.children[0].click();assert.equal(stageStar.textContent,'☆');assert.equal(storage.has(key),false);
for(const bad of [{...draft,type:'emergency-shelter',public_location:true},{...draft,type:'domestic-violence'},{...draft,confidential:true},{...draft,name:'123 Private Way'},{...draft,name:'office 312-555-0100'},{...draft,name:'private@example.org'}]){const c=el();stage.mountListAction(c,bad);assert.equal(c.children.length,0);}
console.log('PASS staging draft local-only scope, synchronized row/detail/marker, protected and personal/contact-like title exclusions.');

// Synthetic IDHS imported office title contains an exact address suffix; only
// the strictly matched office label (not address/contact details) may be saved.
const snap={...draft,id:20,type:'snap',state:'IL',city:'Sample City',address:'123 Fixture Rd',
  name:'Illinois DHS SNAP application office — Sample City (123 Fixture Rd)',
  source:'Illinois Department of Human Services',sourceUrl:'https://www.dhs.state.il.us/page.aspx?item=42'};
const snapHeader=el();stage.mountAction(snapHeader,snap,true);
assert.equal(snapHeader.children.length,3);const [snapButton,privacy,snapStatus]=snapHeader.children;
assert.equal(snapButton.textContent,'☆');assert.equal(snapButton.attrs['aria-describedby'],'detailFavoritePrivacy');
assert.equal(snapButton.attrs['aria-pressed'],'false');assert.equal(snapStatus.attrs['aria-live'],'polite');
const localized=[
 ['en','Saved to favorites.','Removed from favorites.'],
 ['es','Guardado en favoritos.','Eliminado de favoritos.'],
 ['uk','Збережено в обраному.','Видалено з обраного.'],
 ['ru','Сохранено в избранное.','Удалено из избранного.']
];
for(const [lang,added,removed] of localized){
 window.HelpMapI18n.language=lang;
 snapButton.click();assert.equal(snapButton.textContent,'★');assert.equal(snapStatus.textContent,added);assert.equal(snapStatus.dataset.outcome,'addedToFavorites');
 assert.deepEqual(JSON.parse(storage.get(key)),[{id:20,name:'Illinois DHS SNAP application office — Sample City',scope:'staging'}]);
 snapButton.click();assert.equal(snapButton.textContent,'☆');assert.equal(snapStatus.textContent,removed);assert.equal(snapStatus.dataset.outcome,'removed');
 assert.equal(timers.size,1);for(const [id,fn] of timers){timers.delete(id);fn();}
 assert.equal(snapStatus.textContent,'');assert.equal(snapStatus.dataset.outcome,undefined);assert.equal(storage.has(key),false);
}
for(const bad of [{...snap,source:'Unverified directory'},{...snap,sourceUrl:'https://dhs.state.il.us.example.com/'},
 {...snap,name:'Personal Name (123 Fixture Rd)'},{...snap,name:'Illinois DHS SNAP application office — Other City (123 Fixture Rd)'},
 {...snap,name:'Illinois DHS SNAP application office — Sample City (123 Fixture Rd) 312-555-0100'},
 {...snap,protected_address:true},{...snap,type:'domestic-violence'},{...snap,state:'TX'},{...snap,city:'Sample City 123'}]){
 const c=el();stage.mountAction(c,bad,true);assertUnavailable(c);
}
const privatePublic=el();f.mountAction(privatePublic,snap,true);assertUnavailable(privatePublic);
console.log('PASS exact IDHS synthetic office suffix minimization, four localized add/remove status strings and 2000ms timer replacement, public denial and nine rejection cases.');

// Exact previous EOIR public organization roster source tuple only.
const eoir={...draft,id:81,type:'legal',name:'Synthetic legacy legal organization',address:'1 Fixture Rd',
  source:'U.S. DOJ Executive Office for Immigration Review',
  sourceUrl:'https://www.justice.gov/eoir/media/1398081/dl?inline#page=63',source_record_id:'eoir:'+'a'.repeat(24)};
const office={...eoir,id:82,source:'U.S. DOJ EOIR Recognized Organizations Roster',
  sourceUrl:'https://www.justice.gov/eoir/media/1398081/dl?inline=',source_record_id:'office:'+'b'.repeat(24)};
for(const legal of [eoir,office]){
  const c=el();stage.mountAction(c,legal,true);assert.equal(c.children.length,3);
  c.children[0].click();assert.deepEqual(JSON.parse(storage.get(key)),[{id:legal.id,name:legal.name,scope:'staging'}]);
  c.children[0].click();assert.equal(storage.has(key),false);
  const publicC=el();f.mountAction(publicC,legal,true);assertUnavailable(publicC);
}
for(const bad of [{...eoir,source:'Generic legal directory'},{...eoir,sourceUrl:'https://www.justice.gov.evil.invalid/eoir/media/1398081/dl?inline='},
 {...eoir,sourceUrl:'https://www.justice.gov/eoir/media/1398081/dl?inline#page=1x'},{...eoir,source_record_id:'fake'},
 {...eoir,name:'Confidential shelter'},{...eoir,name:'Office 312-555-0123'},{...eoir,protected_address:true}]){
 const c=el();stage.mountAction(c,bad,true);assertUnavailable(c);
}
console.log('PASS exact EOIR staging roster legacy/office ID saves, public pending denial, protected/contact/source spoof exclusions.');


// Non-EOIR public legal card is exposed only after a public-office flag from
// the guarded directions response / favorites-map. No generic legal bypass.
const publicLegal={...draft,id:91,type:'legal',name:'Kokomo Howard County Public Library - weekly free legal intake clinic; call first',
 address:'220 N UNION ST',source:'IMLS Public Libraries Survey FY24 (public domain); Indiana Legal Help recurring clinic',
 sourceUrl:'https://indianalegalhelp.org/event/howard-county-legal-intake-clinic/',source_record_id:'imls-pls-fy24-library-legal:IN0128-002',favorite_public_office:true};
const legalHeader=el();stage.mountAction(legalHeader,publicLegal,true);assert.equal(legalHeader.children.length,3);
legalHeader.children[0].click();assert.deepEqual(JSON.parse(storage.get(key)),[{id:91,name:publicLegal.name,scope:'staging'}]);
legalHeader.children[0].click();assert.equal(storage.has(key),false);
for(const bad of [{...publicLegal,favorite_public_office:false},{...publicLegal,protected_address:true},{...publicLegal,name:'Confidential legal office'},{...publicLegal,name:'Private residence legal clinic'},{...publicLegal,name:'Clinic 765-555-0111'},{...publicLegal,name:'220 N UNION ST'}]){
 const container=el();stage.mountAction(container,bad,true);assertUnavailable(container);
}
const noPublic=el();f.mountAction(noPublic,publicLegal,true);assertUnavailable(noPublic);
console.log('PASS public legal proof flag, staging-only storage, six protected or unproven negatives and production denial.');
