const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const root=path.join(__dirname,'..');
const html=fs.readFileSync(path.join(root,'web/helpmap/index.html'),'utf8');
const langsrc=fs.readFileSync(path.join(root,'web/helpmap/i18n.js'),'utf8');
const markup=html.match(/<details id="employmentReferralLinks" hidden>[\s\S]*?<\/details>/)[0];
const keys=[...markup.matchAll(/data-i18n="(employmentAccess\w+)"/g)].map(x=>x[1]);
assert.equal(keys.length,12);assert.equal(new Set(keys).size,12);assert(!markup.includes('data-type='));assert(!markup.includes('aria-pressed='));
const links=[...markup.matchAll(/<a href="([^"]+)" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer"/g)].map(x=>x[1]);
assert.deepEqual(links,["https://www.dol.gov/general/topic/training/onestop", "https://www.dol.gov/agencies/eta/workforce-investment/adult", "https://www.jobcorps.gov/i-am-a/student", "https://www.apprenticeship.gov/apprenticeship-job-finder", "https://cloudfront.careeronestop.org/JobSearch/FindJobs/get-local-help-with-your-job-search.aspx"]);
const document={documentElement:{},getElementById:()=>null,querySelectorAll:()=>[],dispatchEvent:()=>{},addEventListener:()=>{}};
const window={localStorage:{getItem:()=>null,setItem:()=>{}},location:{},addEventListener:()=>{}};
vm.runInNewContext(langsrc,{document,window,URLSearchParams,Intl,CustomEvent:class{},navigator:{language:'en'}});
const i18n=window.HelpMapI18n;
const translations={};for(const locale of ['en','es','uk','ru']){i18n.setLanguage(locale);translations[locale]=keys.map(k=>i18n.t(k));assert(translations[locale].every((v,i)=>v&&v!==keys[i]));}
for(let i=0;i<keys.length;i++)assert.equal(new Set(Object.values(translations).map(x=>x[i])).size,4);
assert.match(translations.en[3],/free/);assert.match(translations.en[5],/not guaranteed/);assert.match(translations.en[7],/eligible enrolled/);assert.match(translations.en[11],/Confirm the date/);
const snippet=html.match(/const employmentAccess = \$\("employmentReferralLinks"\);[\s\S]*?if \(employmentAccess.hidden\) employmentAccess.open = false;/)[0];
for(const selectedCategories of [[],['jobs'],['jobs','legal'],['medical','legal']]){
 const employment={hidden:false,open:true};vm.runInNewContext(snippet,{selectedCategories,$:id=>{assert.equal(id,'employmentReferralLinks');return employment;}});assert.equal(employment.hidden,!selectedCategories.includes('jobs'));assert.equal(employment.open,selectedCategories.includes('jobs'));
}
assert.match(html,/#employmentReferralLinks\[hidden\] \{display:none!important\}/);assert.match(html,/#employmentReferralLinks summary \{min-height:44px/);assert.match(html,/#employmentReferralLinks a \{[^}]*min-height:44px/);assert.match(html,/#employmentReferralLinks :is\(summary,a\):focus-visible/);assert.match(html,/i18n\.js\?v=20261230-public-about-hours-referrals1/);
console.log('EMPLOYMENT_ACCESS_CONTRACT: 12 localized strings x4, official links, native disclosure states, cost caveats, hidden/focus/target/cache PASS');
