const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync(path.join(__dirname,"../web/helpmap/index.html"),"utf8");
const start=html.indexOf("      function intersects("),end=html.indexOf("      // ResizeObserver",start);
assert(start>=0&&end>start);
let drawerBox={top:700,bottom:822,left:10,right:380,width:370,height:122};let focus=0,collapse=0;
function node(box){const n={hidden:false,tabIndex:0,getBoundingClientRect:()=>box,contains:a=>a===n};return n}
const toggle=node({top:110,bottom:154,left:12,right:134,height:44,width:122}),dismissButton=node({top:110,bottom:154,left:138,right:182,height:44,width:44}),toast=node({top:110,bottom:450,left:12,right:350,height:340,width:338}),badge={hidden:false};
const document={activeElement:toggle};const compactDrawer={matches:true};toast.hidden=true;
const ctx=vm.createContext({drawer:{getBoundingClientRect:()=>drawerBox},toggle,dismissButton,badge,toast,document,compactDrawer,safeFocus:()=>{focus++;document.activeElement=null},setExpanded:open=>{assert(!open);collapse++;toast.hidden=true;badge.hidden=false}});
vm.runInContext(html.slice(start,end),ctx);
const sync=()=>vm.runInContext("syncDrawerLayer()",ctx);
sync();assert.equal(toggle.tabIndex,0);
drawerBox={...drawerBox,top:140};sync();assert.equal(toggle.tabIndex,-1);assert.equal(dismissButton.tabIndex,-1);assert.equal(focus,1);assert.equal(collapse,0);assert(!badge.hidden);
drawerBox={...drawerBox,top:250};sync();assert.equal(toggle.tabIndex,0);assert.equal(dismissButton.tabIndex,0);
toast.hidden=false;badge.hidden=true;document.activeElement=toast;sync();assert.equal(collapse,1);assert.equal(focus,2);
drawerBox={...drawerBox,top:40,left:500};sync();assert.equal(toggle.tabIndex,0);
drawerBox={...drawerBox,left:10,top:40};compactDrawer.matches=false;sync();assert.equal(toggle.tabIndex,0);
console.log("PASS actual extracted drawer intersection function: gradual cover, focus removal, independent dismiss control, safe panel collapse, desktop independence");
