/* Actual source load entrypoint, synthetic response and exact origin policy. */
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
const root=path.resolve(__dirname,'../web/helpmap');
const source=fs.readFileSync(path.join(root,'resource-page.js'),'utf8');
const markup=fs.readFileSync(path.join(root,'resource.html'),'utf8');
const L=require(path.join(root,'resource-link.js'));
async function options(origin,query='?id=7'){
 const calls=[],node={addEventListener:()=>{},dataset:{},textContent:'',hidden:true};
 const document={getElementById:()=>node,addEventListener:()=>{}};
 const location=new URL(origin+'/web/helpmap/resource.html'+query);
 const window={HelpMapI18n:{t:x=>x},HelpMapResourceLink:L};
 vm.runInNewContext(source,{window,document,location,URL,navigator:{},fetch:async (u,o)=>{calls.push({url:u,...o});return{ok:false,status:401}}});
 await new Promise(resolve=>setImmediate(resolve));return JSON.parse(JSON.stringify(calls));
}
(async()=>{
 for(const [origin,credentials] of [['https://staging.myhelpmap.com','same-origin'],['https://myhelpmap.com','omit'],['https://staging.myhelpmap.com:8443','omit'],['https://staging.myhelpmap.com.evil.invalid','omit'],['http://staging.myhelpmap.com','omit'],['http://127.0.0.1:8888','omit']]){
  assert.deepEqual(await options(origin),[{url:'/api/v2/resources/public-detail/7',cache:'no-store',credentials,referrerPolicy:'no-referrer'}]);
 }
 for(const q of ['?id=7&id=8','?id=0','?id=abc','?id=9007199254740993'])assert.deepEqual(await options('https://staging.myhelpmap.com',q),[]);
 assert.match(markup,/resource-page\.js\?v=20261230-staging-perimeter/);
 console.log('PASS exact public-card credentials: six origins, four invalid IDs, same-origin only and no explicit auth header, public production omit, cache marker.');
})().catch(e=>{console.error(e);process.exitCode=1});
