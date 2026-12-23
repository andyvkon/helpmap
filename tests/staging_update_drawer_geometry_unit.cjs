const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync(path.join(__dirname,"../web/helpmap/index.html"),"utf8");
const start=html.indexOf("      function syncDrawerLayer(){"),end=html.indexOf("      // ResizeObserver",start);
assert(start>=0&&end>start);
let drawerBox={top:700,bottom:822,left:10,right:380};let focus=0;
function node(box){const n={hidden:false,covered:false,getBoundingClientRect:()=>box,contains:a=>a===n,classList:{toggle(k,v){assert.equal(k,"is-drawer-covered");n.covered=v;}}};return n}
const toggle=node({top:110,bottom:154,left:12,right:134,height:44}),toast=node({top:110,bottom:450,left:12,right:350,height:340});
const document={activeElement:toggle};const compactDrawer={matches:true};
const ctx=vm.createContext({drawer:{getBoundingClientRect:()=>drawerBox},toggle,toast,document,compactDrawer,$:id=>({focus:()=>{focus++;document.activeElement=null}})});
vm.runInContext(html.slice(start,end),ctx);
const sync=()=>vm.runInContext("syncDrawerLayer()",ctx);
sync();assert(!toggle.covered&&!toast.covered);
drawerBox={...drawerBox,top:140};sync();assert(toggle.covered&&!toast.covered);assert.equal(focus,1);
drawerBox={...drawerBox,top:40};sync();assert(toggle.covered&&toast.covered);
drawerBox={...drawerBox,top:250};sync();assert(!toggle.covered&&!toast.covered);
drawerBox={...drawerBox,left:500,top:40};sync();assert(!toggle.covered&&!toast.covered);
drawerBox={...drawerBox,left:10,top:40};compactDrawer.matches=false;sync();assert(!toggle.covered&&!toast.covered);
compactDrawer.matches=true;toggle.hidden=true;sync();assert(!toggle.covered&&toast.covered);
console.log("PASS actual extracted drawer intersection function: peek, intermediate overlap, full, half, independent desktop/landscape, focus, hidden preference separation");
