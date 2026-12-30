const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const txt=fs.readFileSync(path.join(__dirname,'../web/helpmap/index.html'),'utf8');
const fn=txt.slice(txt.indexOf('    function syncCompactDetail(open)'),txt.indexOf('    function showDetail(r, opener)'));
const el=inert=>({inert,dataset:{drawerPosition:'half'},scrollTop:0});
const nodes={skipToResults:el(false),stagingHistoryBadge:el(true),stagingToast:el(false),locateBtn:el(false),themeToggle:el(false)};
const resourceDrawer=el(false),map=el(false),wrapper=el(false),recovery=el(false),detailCardEl=el(false),detailBackground=new Map();
detailCardEl.parentElement={children:[resourceDrawer,map,wrapper,detailCardEl]};
const ctx={Boolean,detailCardEl,resourceDrawer,drawerContent:el(false),drawerCollapsed:false,
 compactDetailActive:false,compactDetailScroll:null,detailBackground,mobileDrawerQuery:{matches:true},
 innerWidth:390,innerHeight:844,$:id=>nodes[id],document:{querySelector:()=>recovery,body:{classList:{toggle(){}}}}};
vm.createContext(ctx);vm.runInContext(fn,ctx);
vm.runInContext('syncCompactDetail(true);syncCompactDetail(true)',ctx);
for(const node of [resourceDrawer,map,wrapper,recovery,...Object.values(nodes)])assert.equal(node.inert,true);
assert.equal(detailCardEl.inert,false);assert.equal(detailBackground.size,9);
vm.runInContext('syncCompactDetail(false)',ctx);
for(const node of [resourceDrawer,map,wrapper,recovery,nodes.locateBtn,nodes.themeToggle,nodes.skipToResults,nodes.stagingToast])assert.equal(node.inert,false);
assert.equal(nodes.stagingHistoryBadge.inert,true);assert.equal(detailBackground.size,0);
nodes.locateBtn.inert=true;
vm.runInContext('syncCompactDetail(true);syncCompactDetail(false)',ctx);
assert(nodes.locateBtn.inert,'restore previously inert child independently');
ctx.mobileDrawerQuery.matches=false;
vm.runInContext('syncCompactDetail(true)',ctx);
assert.equal(wrapper.inert,false);assert.equal(nodes.themeToggle.inert,false);
console.log('PASS: nested quick-controls wrapper and both direct controls inert; repeated open, exact restoration, previously inert child, desktop unaffected.');
