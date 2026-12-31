const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.join(__dirname,'../web/helpmap');
const pages=['index','resource','favorites','services','statistics','reviews','partnership','impact','roadmap','about'];
const index=fs.readFileSync(path.join(root,'index.html'),'utf8');
const i18nSrc=fs.readFileSync(path.join(root,'i18n.js'),'utf8');
const boot="(()=>{"+i18nSrc.slice(i18nSrc.indexOf("  // Public appearance uses"),i18nSrc.indexOf("  const supported = Object.freeze"))+"})();";
const preference='helpmap-basemap-v1',values=new Map(),events={},docEvents={},writes=[],tiles=[],colors=[];
const doc={documentElement:{dataset:{hmPage:'map'}},getElementById:id=>nodes[id],querySelector:()=>themeColor,
 addEventListener:(type,cb)=>docEvents[type]=cb};
const on=(id)=>({value:'',addEventListener(type,cb){this[type]=cb},setAttribute(k,v){this[k]=v}});
const nodes={themeToggle:on('themeToggle'),themeToggleText:on('themeToggleText'),mapBasemap:on('mapBasemap'),map:{dataset:{}}};
const themeColor={content:''},storage={getItem:k=>values.get(k)||null,setItem:(k,v)=>{values.set(k,v);writes.push([k,v]);}};
const ctx={document:doc,localStorage:storage,URL,URLSearchParams,location:{search:'',href:'https://fixture.invalid/?scenario=keep&mapStyle=light#spot'},
 history:{state:{keep:true},replaceState(state,_,url){assert.equal(state.keep,true);ctx.location.href=String(url);ctx.location.search=new URL(url).search;}},
 window:{addEventListener:(type,cb)=>events[type]=cb,localStorage:storage},
 map:{},t:k=>k,L:{tileLayer:(url)=>({addTo(){tiles.push(url);return this},setUrl(url){tiles.push(url);}})},
 searchFootprint:{eachLayer(cb){cb({options:{className:'hm-search-radius-outline'},setStyle(v){colors.push(v.color)}});}}
};
ctx.window.location=ctx.location;vm.createContext(ctx);
for(const name of pages){
 const source=fs.readFileSync(path.join(root,name+'.html'),'utf8');
 assert(source.includes('data-hm-page="'+(name==='index'?'map':name)+'"'));
 assert.equal(source.match(/public-nav\.css/g).length,1);
 assert(source.split('</head>')[0].match(/<link[^>]+rel="stylesheet"[^>]*>/g).at(-1).includes('public-nav.css')); // last head stylesheet
 const head=source.split("</head>")[0];
 assert.equal((source.match(/\/i18n\.js\?/g)||[]).length,1);
 assert(head.indexOf('/i18n.js?')<head.indexOf('rel="stylesheet"'));
 if(name!=='index')assert(!/<script(?![^>]*\bsrc=)[^>]*>\s*[^<]/i.test(source),'No inline public bootstrap');
 for(const [stored,query,expected] of [[null,'','dark'],['light','','light'],['dark','?mapStyle=light','light'],['light','?mapStyle=bad','light'],['bad','','dark']]){
  doc.documentElement.dataset.hmPage=name==='index'?'map':name; ctx.location.search=query;
  if(stored===null)values.delete(preference);else values.set(preference,stored);
  vm.runInContext(boot,ctx);assert.equal(doc.documentElement.dataset.hmTheme,expected);
 }
}
values.set(preference,'light');values.set('helpmap.favorites.jobcorps.v1','[{"id":1,"name":"Example"}]');values.set('test-language','es');
ctx.location.search='?mapStyle=light&scenario=keep';
vm.runInContext(boot,ctx);
const basemap=index.slice(index.indexOf('    const BASEMAP_DARK ='),index.indexOf('    // Keep clustering available'));
vm.runInContext(basemap,ctx);
assert.equal(doc.documentElement.dataset.hmTheme,'light');assert.equal(nodes.mapBasemap.value,'light');assert.equal(nodes.themeToggleText.textContent,'mapBasemapDark');assert.equal(tiles.length,1);
nodes.themeToggle.click();assert.equal(doc.documentElement.dataset.hmTheme,'dark');assert.equal(nodes.mapBasemap.value,'dark');assert.equal(nodes.themeToggle['aria-label'],'switchThemeLight');assert.equal(tiles.length,2);assert.equal(colors.length,1);assert.equal(values.get(preference),'dark');
assert.equal(new URL(ctx.location.href).searchParams.get('scenario'),'keep');assert.equal(new URL(ctx.location.href).hash,'#spot');assert.equal(new URL(ctx.location.href).searchParams.has('mapStyle'),false);
nodes.mapBasemap.value='light';nodes.mapBasemap.change();assert.equal(doc.documentElement.dataset.hmTheme,'light');assert.equal(tiles.length,3);
docEvents['helpmap:languagechange']();assert.equal(tiles.length,3);
events.storage({key:preference,newValue:'dark'});assert.equal(doc.documentElement.dataset.hmTheme,'dark');assert.equal(tiles.length,4);
events.storage({key:'test-language',newValue:'fr'});assert.equal(tiles.length,4);
assert.equal(values.get('helpmap.favorites.jobcorps.v1'),'[{"id":1,"name":"Example"}]');assert.equal(values.get('test-language'),'es');
assert.deepEqual(writes,[[preference,'dark'],[preference,'light']]);
const i18n=i18nSrc;
for(const key of ['mapBasemap','mapBasemapDark','mapBasemapLight','switchThemeDark','switchThemeLight'])assert.equal(JSON.parse(i18n.match(new RegExp(key+': (\\[[^\\n]+\\])'))[1]).length,4);
// Standalone About link replaces the overlay. Consent/appearance live in
// the normal map scroll flow; opening the exact settings anchor is explicit.
assert(index.includes('id="aboutHelpMap" href="./about.html"'));
assert(!index.includes('<details id="aboutHelpMap">'));
// Every literal map $() binding must refer to a real template ID. Catch
// detached controls before their startup exception can prevent loadCoverage.
const card=require(path.join(root,"resource-link.js")).cardTemplate();
const declaredIds=new Set([...(index+card.toolbar+card.contact).matchAll(/\bid=["']([^"']+)["']/g)].map(m=>m[1]));
const referencedIds=[...new Set([...index.matchAll(/\$\(["']([^"']+)["']\)/g)].map(m=>m[1]))];
assert.deepEqual(referencedIds.filter(id=>!declaredIds.has(id)),[]);
assert(index.includes('$("helpmapFavoritesShortcut").addEventListener("click",enterFavoritesMap);'));
assert(!index.includes('$("helpmapFavoritesLink")'));
const aboutSource=fs.readFileSync(path.join(root,'about.html'),'utf8');
assert(aboutSource.includes('href="/web/helpmap/favorites.html" id="helpmapFavoritesLink"'));
const anchorHook=index.slice(index.indexOf('    function openMapSettingsFromAnchor(){'),index.indexOf('    window.addEventListener("hashchange",openMapSettingsFromAnchor)'));
assert(anchorHook.includes('location.hash!=="#mapSettings"'));
let collapsed=0,focusCount=0,scrollCount=0;
const settings={open:false,querySelector:()=>({focus:()=>focusCount++}),scrollIntoView:()=>scrollCount++};
const privacy={open:false};
const anchorContext={location:{hash:"#other"},drawerCollapsed:true,setDrawerCollapsed:v=>{assert.equal(v,false);collapsed++;},$:id=>id==="mapSettings"?settings:privacy};
vm.createContext(anchorContext);vm.runInContext(anchorHook,anchorContext);
vm.runInContext('openMapSettingsFromAnchor()',anchorContext);assert(!settings.open&&!privacy.open);assert.equal(collapsed,0);
anchorContext.location.hash="#mapSettings";vm.runInContext('openMapSettingsFromAnchor()',anchorContext);
assert(settings.open&&!privacy.open);assert.equal(collapsed,1);assert.equal(focusCount,1);assert.equal(scrollCount,1);
anchorContext.drawerCollapsed=false;vm.runInContext('openMapSettingsFromAnchor()',anchorContext);assert.equal(collapsed,1);
console.log('PASS: 10 page bootstraps × 5 preference/query cases; exact map controls toggle/select/locale/storage, two preference-only writes, tile updates, search URL retention, 4-language keys, and standalone About and explicit normal-flow settings anchor/focus fixture.');
