/* One private, in-memory exact served UI contract audit. No browser/DOM claim. */
'use strict';
const fs=require('node:fs'),vm=require('node:vm'),crypto=require('node:crypto'),path=require('node:path');
const app=process.argv[2];
function assert(ok){if(!ok)throw Error('audit contract mismatch')}
function digest(v){return crypto.createHash('sha256').update(v).digest('hex')}
function count(o,k){o[k]=(o[k]||0)+1}
function exactSlice(src,start,end){const a=src.indexOf(start),b=src.indexOf(end,a);assert(a>=0&&b>a);return src.slice(a,b)}
function main(){
 const packet=JSON.parse(fs.readFileSync(0,'utf8'));assert(packet.rows.length<=2000&&packet.rows.length===packet.expected);
 const web=path.join(app,'web','helpmap'),read=n=>fs.readFileSync(path.join(web,n),'utf8');
 for(const [name,sha] of Object.entries(packet.static)){assert(digest(read(name))===sha)}
 global.location={hostname:'staging.myhelpmap.com',origin:'https://staging.myhelpmap.com'};
 const links=require(path.join(web,'resource-link.js')),hours=require(path.join(web,'opening-hours.js'));
 const source=read('favorites.js'),index=read('index.html');
 const constants=index.match(/const CATEGORY_KEYS = Object\.freeze\(\{[\s\S]*?\}\);/);
 const types=exactSlice(index,'    function normalizeType(','    function flattenData(');
 const normalize=exactSlice(index,'    function normalizeResource(','    function isValidResource(');
 assert(constants&&source.match(/const safeDraftKinds = [^;]+;/));
 const normalizeFn=vm.runInNewContext(constants[0]+types+normalize+';normalizeResource;', {Number,String,Object,Array});
 const favorite=vm.runInNewContext('const staging=true;'+source.match(/const safeDraftKinds = [^;]+;/)[0]+exactSlice(source,'  function safeName(','  function legacyIdentity(')+';eligible;', {window:{HelpMapResourceLink:links},URL,Number,String,Set});
 // Pin the actual showDetail remount condition shape; fail closed if it changes
 // rather than silently applying old policy.
 const gateOld='if(window.HelpMapResourceLink?.navigation?.(r,null,proof)&&!$("favoriteAction")?.querySelector("button"))';
 const gateNew='if((r.type!=="legal"&&r.category!=="legal" || proof.favorite_public_office===true) &&';
 const old=index.includes(gateOld),fresh=index.includes(gateNew);assert(old!==fresh);
 const counts={audited:0,save_favorite:0,favorites_map:0,share:0,linked_address:0,google_maps:0,apple_maps:0,reported_hours:0,scheduled_hours_status:0,hidden_hours:0,unconfirmed_reported_hours:0}, causes={},by_category={},public_missing=[];
 const missingId=new Set();
 for(const item of packet.rows){
  const r=normalizeFn(item.row,0),proof=item.proof||null;
  assert(item.direction_status===200||item.direction_status===404||r.status==='published');
  const nav=links.navigation(r,null,proof);
  const initial=!!favorite(r);
  const remount=!!nav&&(!fresh||r.type!=='legal'&&r.category!=='legal'||proof?.favorite_public_office===true);
  const saved=initial||(remount&&!!favorite({...r,favorite_public_office:true}));
  const share=r.status==='published'?!!links.publicUrl(r,global.location.origin):!!links.draftProviderUrl(r,proof);
  const hp=hours.profile(r,new Date(packet.now));const raw=!!hp.raw,scheduled=hp.status!=='hoursStatusUnknown';
  const map=!!item.map_ok;
  let reasons=[];if(!nav)reasons.push(item.direction_status===404?'SERVER_DIRECTION_DENIED':'CLIENT_NAV_OR_ADDRESS_FORMAT');
  if(!share)reasons.push(nav?'SHARE_PROVIDER_URL_DENIED':'SHARE_NO_DIRECTION_PROOF');
  if(!saved)reasons.push(nav&&r.category==='legal'?'LEGAL_FAVORITE_NOT_AUTHORIZED':'FAVORITE_CLIENT_DENIED');
  if(!map)reasons.push('FAVORITES_MAP_DENIED');
  if(item.map_identity_mismatch)reasons.push('FAVORITES_MAP_IDENTITY_CHANGED');
  if(r.status==='draft'&&item.direction_status===200&&!nav&&r.category==='legal')reasons.push('PUBLIC_LEGAL_NAVIGATION_CLIENT_MISMATCH');
  const x=by_category[r.type]??={count:0,missing_favorite:0,missing_favorites_map:0,missing_share:0,missing_navigation:0};x.count++;x.missing_favorite+=!saved;x.missing_favorites_map+=!map;x.missing_share+=!share;x.missing_navigation+=!nav;
  counts.audited++;counts.save_favorite+=saved;counts.favorites_map+=map;counts.share+=share;counts.linked_address+=!!nav;counts.google_maps+=!!nav;counts.apple_maps+=!!nav;
  counts.reported_hours+=raw;counts.scheduled_hours_status+=scheduled;counts.hidden_hours+=!raw&&!scheduled;counts.unconfirmed_reported_hours+=raw&&!scheduled;
  for(const code of reasons)count(causes,code);
  // Denied/protected addresses never leave the process. Only produce opaque
  // stable digest for a proven public navigable identity where controls fail.
  if(nav&&reasons.length){
   const hash=digest(JSON.stringify([r.id,r.category,r.source_name,r.source_record_id]));
   assert(!missingId.has(hash));missingId.add(hash);public_missing.push({identity_sha256:hash,category:r.type,reasons});
  }
 }
 assert(counts.audited===packet.expected);
 process.stdout.write(JSON.stringify({contract_audited:true,client_contract:'exact served JS, no actual DOM/browser measurement',counts,by_category,causes,public_missing}));
}
try{main()}catch{process.stderr.write('FREE_CARD_CONTRACT_FAILED\n');process.exitCode=1}
