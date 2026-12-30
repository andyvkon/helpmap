/* Local source fixture: actual I18n code, exact public footer and input bindings. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const base=path.join(__dirname,'../web/helpmap');
const map=fs.readFileSync(path.join(base,'index.html'),'utf8');
const html=fs.readFileSync(path.join(base,'about.html'),'utf8');
assert(map.includes('id="aboutHelpMap" href="./about.html"'));
assert(!map.includes('id="aboutHelpMap">'));
const js=fs.readFileSync(process.env.HM_I18N_PATH||path.join(base,'i18n.js'),'utf8');
const hrefs=['/community-reviews','/professional-reviews','/web/helpmap/impact.html','/web/helpmap/roadmap.html'];
const langs=['en','es','uk','ru'];
const expected=[
 ['Community reviews','Independent professional evaluation','Our mission','Development roadmap'],
 ['Reseñas de la comunidad','Evaluación profesional independiente','Nuestra misión','Hoja de ruta de desarrollo'],
 ['Відгуки громади','Незалежна професійна оцінка','Наша місія','План розвитку'],
 ['Отзывы сообщества','Независимая профессиональная оценка','Наша миссия','План развития']
];
const nodes=hrefs.map(href=>{
 const raw=html.match(new RegExp('<a href="'+href.replaceAll('.','\\.')+'" data-i18n="([^"]+)">([^<]+)</a>'));
 assert(raw,href);return {dataset:{i18n:raw[1]},textContent:raw[2],href};
});
let saved;
const document={documentElement:{lang:'en'},getElementById(){return null},querySelectorAll(sel){return sel==='[data-i18n]'?nodes:[]},dispatchEvent(){}};
const window={localStorage:{getItem(){return saved},setItem(k,v){saved=v}},addEventListener(){}};
vm.runInNewContext(js,{window,document,CustomEvent:function(){}});
for(let i=0;i<4;i++){
 window.HelpMapI18n.setLanguage(langs[i]);
 assert.equal(document.documentElement.lang,langs[i]);
 assert.deepEqual(nodes.map(n=>n.href),hrefs);
 assert.deepEqual([...nodes.map(n=>n.textContent)],expected[i]);
}
console.log('16 exact localized About navigation labels, 16 unchanged public destinations and four locale state checks passed');
