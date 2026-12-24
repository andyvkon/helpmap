// Exercise the exact live smoke predicate with inert synthetic DOM shapes.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(require('path').join(__dirname,'staging_live_smoke.py'),'utf8');
const match=source.match(/LIVE_BADGES_JS = """([\s\S]*?)"""/);
assert(match);
const slugs=['food','medical','legal','jobs','clothing','wic','emergency-shelter','affordable-housing','rental-assistance','mental-health','substance-use','dental','refugee','childcare','snap','utility','transportation','education','financial','tax-preparation','veterans','disability','domestic-violence','benefits'];
const subtypes=['free-clinics','medical-financial-assistance','health-insurance-enrollment'];
const rows=[{label:'medical',count:5},{label:'free-clinics',count:3},{label:'medical-financial-assistance',count:2},{label:'legacy health center',count:1},{label:'jobs',count:4}];
function button(type,count,hidden=false){return {dataset:{type},hidden,querySelector:()=>({textContent:String(count)})}}
const badges=['all',...slugs].map(s=>button(s,s==='all'?15:s==='medical'?11:s==='jobs'?4:0));
const models=subtypes.map((s,i)=>button(s,[3,2,0][i],i===2));
function run(){return vm.runInNewContext('('+match[1]+')()',{
 coverageSnapshot:{mapped_resources:15,mapped_breakdown:{category:rows}},
 document:{querySelectorAll:()=>badges,querySelector:s=>models.find(x=>s.includes('"'+x.dataset.type+'"'))||null}
})}
assert(run()===true);
const medical=badges.find(x=>x.dataset.type==='medical');medical.querySelector=()=>({textContent:'5'});assert(run()===false);medical.querySelector=()=>({textContent:'11'});
models[2].hidden=false;assert(run()===false);models[2].hidden=true;models[0].querySelector=()=>({textContent:'4'});assert(run()===false);models[0].querySelector=()=>({textContent:'3'});
badges.push(button('all',15));assert(run()===false);badges.pop();assert(run()===true);
console.log('PASS exact live badge predicate: 24 top categories, medical umbrella and 3 subtypes; mismatches and duplicate badges fail.');
