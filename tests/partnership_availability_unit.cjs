/* Actual partnership script, isolated synthetic DOM, no real network or PII. */
const {strict:assert}=require("node:assert"),fs=require("node:fs"),vm=require("node:vm");
const path=require("node:path");
const source=fs.readFileSync(path.join(__dirname,"../web/helpmap/partnership.js"),"utf8");
function element(dataset={}){return{dataset,textContent:"",hidden:false,disabled:false,handlers:{},addEventListener(type,fn){this.handlers[type]=fn;}};}
const submit=element(),retry=element({partner:"retry"}),availability=element({partner:"checking"}),status=element(),form=element();
form.querySelector=()=>submit;form.reportValidity=()=>true;form.reset=()=>{};
const ids={partnershipForm:form,"partner-status":status,"partner-availability":availability,"partner-retry":retry};
let calls=[],enabled=false,posts=0,languages="en";
const window={HelpMapI18n:{language:"en"}};
const document={getElementById:id=>ids[id],querySelectorAll:()=>[retry,availability],handlers:{},addEventListener(type,fn){this.handlers[type]=fn;}};
async function fetch(url,options){
 calls.push({url,cache:options.cache});
 if(url.endsWith("/status")){assert.equal(options.cache,"no-store");assert.ok(options.signal);return{ok:enabled,json:async()=>({available:enabled})};}
 posts++;return{ok:true};
}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
(async()=>{
 vm.runInNewContext(source,{window,document,fetch,AbortController,setTimeout,clearTimeout,FormData,crypto:require("node:crypto").webcrypto});
 assert.equal(form.hidden,true);assert.equal(submit.disabled,true);
 await flush();
 assert.equal(form.hidden,true);assert.equal(retry.hidden,false);assert.match(availability.textContent,/temporarily unavailable/);
 assert.equal(calls.length,1);
 await form.handlers.submit({preventDefault(){}});assert.equal(posts,0);
 window.HelpMapI18n.language="es";document.handlers["helpmap:languagechange"]();
 assert.match(availability.textContent,/no está disponible/);assert.equal(retry.textContent,"Comprobar de nuevo");
 assert.equal(calls.length,1);
 enabled=true;await retry.handlers.click();
 assert.equal(form.hidden,false);assert.equal(retry.hidden,true);assert.equal(availability.hidden,true);assert.equal(submit.disabled,false);
 assert.equal(calls.length,2);assert.equal(posts,0);
 console.log("PASS actual script: hidden by default / fail closed, no inactive POST, localized unavailable, explicit status retry, form only after readiness.");
})().catch(error=>{console.error(error);process.exitCode=1;});
