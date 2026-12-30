const assert=require('node:assert/strict');
require('../web/helpmap/owner-dark-preview.js');
const api=global.HelpMapOwnerDarkPreview;
const url=(txt)=>new URL(txt);
const opted=url('https://staging.myhelpmap.com/web/helpmap/?owner-dark-preview=1&mapStyle=dark');
for(const not of [url('https://myhelpmap.com/?owner-dark-preview=1&mapStyle=dark'),url('http://staging.myhelpmap.com/?owner-dark-preview=1&mapStyle=dark'),url('https://staging.myhelpmap.com/?mapStyle=dark'),url('https://staging.myhelpmap.com/?owner-dark-preview=1&mapStyle=light'),url('https://staging.myhelpmap.com/?owner-dark-preview=1&mapStyle=dark&mapStyle=dark')])assert.equal(api.eligible(not,'dark'),false);
assert(api.eligible(opted,'dark'));assert(!api.eligible(opted,'light'));
function fixture(opts={}){
 const location=opts.location||opted, events={}, layers=new Set(), calls=[], e={dataset:{}}, p={style:{}}, attr=new Map();let selected=opts.theme||'dark';
 const map={hasLayer:x=>layers.has(x),removeLayer:x=>{layers.delete(x);x.onRemove?.(map);},getPane:()=>p,createPane:()=>p,attributionControl:{addAttribution:a=>attr.set(a,(attr.get(a)||0)+1),removeAttribution:a=>attr.set(a,(attr.get(a)||0)-1)}};
 const raster={options:{attribution:'Stadia Maps OpenMapTiles OpenStreetMap'},addTo(){layers.add(this);map.attributionControl.addAttribution(this.options.attribution);},onRemove(){map.attributionControl.removeAttribution(this.options.attribution);}};raster.addTo(map);
 const gl={on:(ev,cb)=>events[ev]=cb,isStyleLoaded:()=>true,areTilesLoaded:()=>true};let params;
 const leaf={maplibreGL(options){params=options;return {addTo(){layers.add(this);if(opts.throwAdd)throw new Error('WebGL unsupported');},getMaplibreMap:()=>gl,onRemove:()=>{},getContainer:()=>({remove(){}})};}};
 const renderer=()=>({setWorkerUrl:x=>calls.push(x),supported:()=>!opts.noWebGL});
 const mgr=api.create({map,raster,mapElement:e,theme:()=>selected,location,load:async(...a)=>{calls.push(a[1]);if(opts.loadError)throw new Error('blocked');if(opts.delay)await opts.delay;},leaflet:leaf,renderer});
 return {mgr,events,calls,e,map,raster,attr,params:()=>params,theme:v=>selected=v};
}
(async()=>{
 let f=fixture({location:url('https://myhelpmap.com/?owner-dark-preview=1&mapStyle=dark')});assert.equal(await f.mgr.start(),false);assert.equal(f.calls.length,0);
 f=fixture();assert(await f.mgr.start());assert(f.map.hasLayer(f.raster));assert.equal(f.e.dataset.ownerDarkPreview,'loading');assert(f.params().style.endsWith('/style.json'));assert.equal(f.params().interactive,false);
 assert.equal(f.params().transformRequest('/web/helpmap/owner-dark-preview/style.json').credentials,'same-origin');assert.equal(f.params().transformRequest('https://tiles.stadiamaps.com/data/openmaptiles.json').credentials,'omit');assert.throws(()=>f.params().transformRequest('https://example.com/'));assert.throws(()=>f.params().transformRequest('https://tiles.stadiamaps.com/?api_key=bad'));
 f.events.idle();assert.equal(f.e.dataset.ownerDarkPreview,'active');assert(!f.map.hasLayer(f.raster));assert.equal(f.attr.get(f.raster.options.attribution),1);
 f.theme('light');f.mgr.stop();assert(f.map.hasLayer(f.raster));assert.equal(f.e.dataset.ownerDarkPreview,undefined);assert.equal(f.attr.get(f.raster.options.attribution),1);f.events.idle();assert.equal(f.e.dataset.ownerDarkPreview,undefined);assert.equal(await f.mgr.start(),false);
 f=fixture();await f.mgr.start();f.events.error();assert(f.map.hasLayer(f.raster));assert.equal(f.e.dataset.ownerDarkPreview,undefined);assert.equal(f.attr.get(f.raster.options.attribution),1);
 f=fixture({loadError:true});assert.equal(await f.mgr.start(),false);assert(f.map.hasLayer(f.raster));
 f=fixture({noWebGL:true});assert.equal(await f.mgr.start(),false);assert(f.map.hasLayer(f.raster));
 f=fixture({throwAdd:true});assert.equal(await f.mgr.start(),false);assert(f.map.hasLayer(f.raster));
 let release;let delay=new Promise(r=>release=r);f=fixture({delay});let pending=f.mgr.start();f.mgr.stop();release();assert.equal(await pending,false);assert.equal(f.calls.length,1);assert(f.map.hasLayer(f.raster));
 console.log('PASS 8 lifecycle groups, strict gate, fallback, cancellation, attribution, credential restrictions');
})().catch(err=>{console.error(err);process.exitCode=1;});
