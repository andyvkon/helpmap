const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const root=path.join(__dirname,'..');
const html=fs.readFileSync(path.join(root,'web/helpmap/index.html'),'utf8');
const langsrc=fs.readFileSync(path.join(root,'web/helpmap/i18n.js'),'utf8');
const markup=html.match(/<details id="legalReferralLinks" hidden>[\s\S]*?<\/details>/)[0];
const keys=[...markup.matchAll(/data-i18n="(legalAccess\w+)"/g)].map(x=>x[1]);
assert.equal(keys.length,8);assert.equal(new Set(keys).size,8);assert(!markup.includes('data-type='));assert(!markup.includes('aria-pressed='));
const links=[...markup.matchAll(/<a href="([^"]+)" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer"/g)].map(x=>x[1]);
assert.deepEqual(links,['https://www.lsc.gov/about-lsc/what-legal-aid/i-need-legal-help','https://www.justice.gov/eoir/recognition-accreditation-roster-reports','https://www.justice.gov/eoir/list-pro-bono-legal-service-providers']);
const document={documentElement:{},getElementById:()=>null,querySelectorAll:()=>[],dispatchEvent:()=>{},addEventListener:()=>{}};
const window={localStorage:{getItem:()=>null,setItem:()=>{}},location:{},addEventListener:()=>{}};
vm.runInNewContext(langsrc,{document,window,URLSearchParams,Intl,CustomEvent:class{},navigator:{language:'en'}});
const i18n=window.HelpMapI18n;
const translations={};for(const locale of ['en','es','uk','ru']){i18n.setLanguage(locale);translations[locale]=keys.map(k=>i18n.t(k));assert(translations[locale].every((v,i)=>v&&v!==keys[i]));}
for(let i=0;i<keys.length;i++)assert.equal(new Set(Object.values(translations).map(x=>x[i])).size,4);
assert.match(translations.en[3],/Free.*may be available.*not guaranteed/);assert.match(translations.en[5],/Fees may apply.*waivers/);assert.match(translations.en[7],/may be available if your case is accepted.*expenses may still apply/);
const snippet=html.match(/const legalAccess = \$\("legalReferralLinks"\);[\s\S]*?if \(legalAccess.hidden\) legalAccess.open = false;/)[0];
for(const selectedCategories of [[],['legal'],['jobs','legal'],['medical','jobs']]){
 const legal={hidden:false,open:true};vm.runInNewContext(snippet,{selectedCategories,$:id=>{assert.equal(id,'legalReferralLinks');return legal;}});assert.equal(legal.hidden,!selectedCategories.includes('legal'));assert.equal(legal.open,selectedCategories.includes('legal'));
}
assert.match(html,/#legalReferralLinks\[hidden\] \{display:none!important\}/);assert.match(html,/#legalReferralLinks summary \{min-height:44px/);assert.match(html,/#legalReferralLinks a \{[^}]*min-height:44px/);assert.match(html,/#legalReferralLinks :is\(summary,a\):focus-visible/);assert.match(html,/i18n\.js\?v=20261230-public-about-hours-referrals1/);
console.log('LEGAL_ACCESS_CONTRACT: 8 localized strings x4, official links, native disclosure states, cost caveats, hidden/focus/target/cache PASS');
