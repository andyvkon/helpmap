const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const root=path.join(__dirname,'..');
const html=fs.readFileSync(path.join(root,'web/helpmap/index.html'),'utf8');
const langsrc=fs.readFileSync(path.join(root,'web/helpmap/i18n.js'),'utf8');
const markup=html.match(/<details id="financialReferralLinks"[\s\S]*?<\/details>/)[0];
assert.match(markup,/class="hm-utility-referrals hm-financial-referrals" hidden/);
const keys=[...markup.matchAll(/data-i18n="(financial\w+)"/g)].map(x=>x[1]);
assert.equal(keys.length,21);assert.equal(new Set(keys).size,21);
assert(!/<(input|form|button|script)\b/.test(markup));assert(!/data-type=|aria-pressed=|role="alert"|aria-live=/.test(markup));
assert.equal((markup.match(/class="hm-financial-notice"/g)||[]).length,1);
assert.match(markup,/<li><h3 data-i18n="financialTanfTitle"[\s\S]*?<aside class="hm-financial-notice"[\s\S]*?<\/aside>[\s\S]*?<\/li>/);
const links=[...markup.matchAll(/<a href="([^"]+)" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer"/g)].map(x=>x[1]);
assert.deepEqual(links,['https://www.usa.gov/welfare-benefits','https://odphp.health.gov/foodismedicine/federal-resource-hub/acf-temporary-assistance-needy-families-tanf','https://www.uscis.gov/policy-manual/volume-8-part-g','https://www.uscis.gov/scams-fraud-and-misconduct/avoid-scams/find-legal-services','https://www.usa.gov/benefit-finder','https://www.usa.gov/emergency-pay-rent','https://www.consumerfinance.gov/ask-cfpb/what-is-credit-counseling-en-1451/','https://www.sba.gov/counseling/local-assistance/','https://cloudfront.careeronestop.org/LocalHelp/AmericanJobCenters/american-job-centers.aspx']);
const document={documentElement:{},getElementById:()=>null,querySelectorAll:()=>[],dispatchEvent:()=>{},addEventListener:()=>{}};
const window={localStorage:{getItem:()=>null,setItem:()=>{}},location:{},addEventListener:()=>{}};
vm.runInNewContext(langsrc,{document,window,URLSearchParams,Intl,CustomEvent:class{},navigator:{language:'en'}});
const i18n=window.HelpMapI18n;
const translations={};for(const locale of ['en','es','uk','ru']){i18n.setLanguage(locale);translations[locale]=keys.map(k=>i18n.t(k));assert(translations[locale].every((v,i)=>v&&v!==keys[i]));}
i18n.setLanguage('en');assert.match(i18n.t('financialPublicChargeNote'),/some immigration applications.*may consider applying for.*being approved for or receiving.*individual circumstances; exemptions exist.*does not automatically determine.*not legal advice/);
assert.match(i18n.t('financialTanfNote'),/State and tribal.*time limits and work rules, including exceptions/);assert.match(i18n.t('financialCrisisNote'),/do not delay urgent safety or medical help/);assert.match(i18n.t('financialWorkNote'),/Other benefits, including disability support, may be ongoing/);assert.match(i18n.t('financialCoachingNote'),/Some providers charge fees/);
const snippet=html.match(/const financial = \$\("financialReferralLinks"\);\s*if\(financial\)\{financial\.hidden=[^}]+\}/)[0];
for(const selectedCategories of [[],['financial'],['jobs','financial'],['medical'],['legal','jobs'],['tax-preparation']]){
 const financial={hidden:false,open:true};vm.runInNewContext(snippet,{selectedCategories,$:id=>{assert.equal(id,'financialReferralLinks');return financial;}});assert.equal(financial.hidden,!selectedCategories.includes('financial'));assert.equal(financial.open,selectedCategories.includes('financial'));
}
vm.runInNewContext(snippet,{selectedCategories:['financial'],$:()=>null});
assert.match(html,/\.hm-financial-notice \{[^}]*border-inline-start:[^}]+/);assert.match(html,/\.hm-financial-notice h3,\.hm-financial-notice p \{color:var\(--text\)/);assert.match(html,/\.hm-utility-referrals\[hidden\].*display:none!important/);assert.match(html,/i18n\.js\?v=20261230-public-about-hours-referrals1/);
assert.match(html,/financial: "catFinancial", "tax-preparation": "catTaxPreparation"/);assert(!/data-type="(?:tanf|crisis-assistance|financial-coaching)"/.test(html));
console.log('FINANCIAL_REFERRAL_CONTRACT: 21 localized strings x4, 9 explicit no-referrer links, strict TANF-scoped notice, 6 selection transitions, preserved parent taxonomy, no blocking/PII/requests, cache version PASS');
