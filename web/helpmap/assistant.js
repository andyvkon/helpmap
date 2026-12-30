/* HelpMap local navigation and FAQ. No network, storage, model API or personal data. */
(function(root){
  "use strict";
  const COPY={
    en:["Help assistant","Close","Ask about HelpMap or describe what type of help you need. Do not enter names, addresses or personal details.","Find help","Choose a category on the map","No matching topic. Choose a category or a question below.","Site help","Resource categories","Information only; confirm eligibility, hours and fees with the provider.","If you are in immediate danger or need urgent medical help, call 911. For suicide or mental health crisis support in the U.S., call or text 988.","This assistant works on your device and cannot determine eligibility or provide legal or medical advice."],
    es:["Asistente de ayuda","Cerrar","Pregunta sobre HelpMap o el tipo de ayuda que necesitas. No escribas nombres, direcciones ni datos personales.","Buscar ayuda","Elegir categoría en el mapa","No encontramos un tema. Elige una categoría o pregunta abajo.","Ayuda del sitio","Categorías","Información orientativa; confirma requisitos, horarios y costos con el proveedor.","Si hay peligro inmediato o una urgencia médica, llama al 911. En crisis de salud mental o suicidio en EE. UU., llama o envía un mensaje al 988.","El asistente funciona en tu dispositivo; no determina tu elegibilidad ni ofrece asesoramiento legal o médico."],
    uk:["Помічник","Закрити","Запитайте про HelpMap або вид потрібної допомоги. Не вводьте імена, адреси чи особисті дані.","Знайти допомогу","Вибрати категорію на карті","Тему не знайдено. Виберіть категорію або запитання нижче.","Допомога із сайтом","Категорії ресурсів","Довідкова інформація; уточніть вимоги, години та вартість у надавача.","За негайної небезпеки чи медичної невідкладної ситуації телефонуйте 911. Для підтримки під час суїцидальної або психічної кризи у США телефонуйте або пишіть 988.","Помічник працює на вашому пристрої; він не визначає право на допомогу й не надає юридичних чи медичних порад."],
    ru:["Помощник","Закрыть","Спросите о HelpMap или виде необходимой помощи. Не вводите имена, адреса и личные данные.","Найти помощь","Выбрать категорию на карте","Тема не найдена. Выберите категорию или вопрос ниже.","Помощь по сайту","Категории ресурсов","Справочная информация; уточните требования, часы и оплату у организации.","При непосредственной опасности или неотложной медицинской ситуации звоните 911. Для поддержки при суицидальном или психическом кризисе в США звоните или пишите 988.","Помощник работает на вашем устройстве; он не определяет право на помощь и не даёт юридических или медицинских советов."]
  };
  const CATS=[
    ["food",["Food","Alimentos","Їжа","Еда"],["food","hungry","pantry","comida","alimento","hambre","їжа","продукт","еда","голод"]],
    ["jobs",["Jobs","Empleo","Робота","Работа"],["job","employment","workforce","trabajo","empleo","робот","працевлаштуван","работ","трудоустрой"]],
    ["education",["Education / ESL","Educación / inglés","Освіта / англійська","Образование / английский"],["english","esl","education","training","inglés","educación","curso","англійськ","освіт","навчан","английск","образован","учеб"]],
    ["legal",["Legal aid","Ayuda legal","Правова допомога","Юридическая помощь"],["legal","lawyer","abogado","jurídic","юрист","правов","адвокат","юридич"]],
    ["utility",["Utility bills","Servicios públicos","Комунальні послуги","Коммунальные платежи"],["utility","liheap","electric","gas bill","factura","luz","комунальн","коммунальн","електрик","электрик"]],
    ["rental-assistance",["Rent help","Ayuda de alquiler","Допомога з орендою","Помощь с арендой"],["rent","eviction","alquiler","desalojo","оренд","аренд","выселен"]],
    ["emergency-shelter",["Shelter","Refugio","Притулок","Приют"],["homeless","shelter","refugio","sin hogar","бездом","притул","приют"]],
    ["wic",["WIC","WIC","WIC","WIC"],["wic","nutrition for babies","nutrición infantil","харчування дітей","питание детей"]],
    ["snap",["SNAP application","Solicitud SNAP","Заявка SNAP","Заявка SNAP"],["snap","food stamps","estampillas","талон","снэп"]],
    ["tax-preparation",["Tax help","Impuestos","Податки","Налоги"],["tax","taxes","taxpayer","taxation","vita","impuesto","подат","налог"]],
    ["financial",["Financial help","Ayuda financiera","Фінансова допомога","Финансовая помощь"],["financial","money","financiera","dinero","фінансов","грош","финансов","деньг"]],
    ["dental",["Dental","Dental","Стоматологія","Стоматология"],["dental","dentist","diente","стоматолог","зуб"]],
    ["medical",["Medical help","Ayuda médica","Медична допомога","Медицинская помощь"],["medical","doctor","clinic","médic","clínic","лікар","медич","врач","медицин"]],
    ["benefits",["Public benefits / Social Security","Beneficios públicos / Seguro Social","Державна допомога / Social Security","Государственные пособия / Social Security"],["social security","ssa","ssi","ssdi","benefit application","government benefits","seguro social","seguridad social","prestaciones públicas","соціальне забезпечення","державна допомога","социальное обеспечение","государственные пособия"]],
    ["health-insurance-enrollment",["Health insurance","Seguro médico","Медичне страхування","Медицинская страховка"],["insurance","obamacare","marketplace","seguro","страхуван","страхов"]],
    ["childcare",["Childcare","Cuidado infantil","Догляд за дітьми","Уход за детьми"],["childcare","daycare","cuidado infantil","садоч","детсад"]],
    ["transportation",["Transportation","Transporte","Транспорт","Транспорт"],["transport","bus fare","transporte","автобус","транспорт"]],
    ["clothing",["Clothing","Ropa","Одяг","Одежда"],["clothing","clothes","ropa","одяг","одежд"]],
    ["refugee",["Refugee assistance","Ayuda a refugiados","Допомога біженцям","Помощь беженцам"],["refugee","refugiado","біжен","бежен"]]
  ];

  const FAQ=[
    {id:"search",words:["how to search","how do i search","find resources","search map","zip code","cómo buscar","código postal","як шукати","поштовий індекс","как искать","почтовый индекс"],q:["How do I find help?","¿Cómo encuentro ayuda?","Як знайти допомогу?","Как найти помощь?"],a:["Choose a state or city, optionally select a ZIP code and radius, select categories, then use Find Resources. Coverage varies by location.","Elige un estado o ciudad, un código postal y radio si lo deseas, y categorías; pulsa Buscar recursos. La cobertura varía.","Виберіть штат або місто, за потреби індекс і радіус, категорії та натисніть пошук ресурсів. Покриття залежить від місця.","Выберите штат или город, при необходимости ZIP-код и радиус, категории и нажмите Find Resources. Покрытие зависит от места."]},
    {id:"cost",words:["free services","cost unknown","co-pay","copay","is it free","servicios gratis","costo","безкоштов","вартість","бесплат","стоимость","платно"],q:["What does Free mean?","¿Qué significa Gratis?","Що означає Безкоштовно?","Что значит Free?"],a:["Free refers to a confirmed no-fee service, not a guarantee that every benefit or related expense is covered. Other listings may have fees or unknown costs; confirm with the provider.","Gratis indica un servicio sin cuota confirmada; no garantiza que todos los beneficios o gastos estén cubiertos. Confirma otros costos con el proveedor.","Безкоштовно означає підтверджену відсутність плати за послугу, але не гарантує покриття всіх витрат. Інші витрати уточнюйте у надавача.","Free означает подтверждённую бесплатность сервиса, а не гарантию покрытия всех расходов. Другие расходы уточняйте у организации."]},
    {id:"review",words:["pending review","verified","verification","en revisión","verificado","перевір","провер","верифиц"],q:["What do review labels mean?","¿Qué significan las etiquetas?","Що означають позначки перевірки?","Что значат статусы проверки?"],a:["Pending Review means the listing still needs review. Even a reviewed listing may change; call or check the provider before visiting. HelpMap does not guarantee availability.","Pendiente de revisión significa que falta revisar el registro. Incluso una ficha revisada puede cambiar; confirma antes de ir.","Очікує перевірки означає, що запис ще потребує перевірки. Навіть перевірені дані можуть змінюватися; уточніть перед візитом.","Pending Review означает, что запись ещё требует проверки. Даже проверенные данные могут меняться; уточните перед визитом."]},
    {id:"favorites",words:["favorites","favorite","saved","bookmark","favorito","guardado","обран","збереж","избран","сохран"],q:["How do I save a resource?","¿Cómo guardo un recurso?","Як зберегти ресурс?","Как сохранить ресурс?"],a:["Use the star on a resource, then open Favorites to view saved locations. Use Share if you want to send a resource link.","Pulsa la estrella de un recurso y abre Favoritos. Usa Compartir para enviar un enlace.","Натисніть зірочку ресурсу й відкрийте Обране. Скористайтеся функцією Поділитися, щоб надіслати посилання.","Нажмите звёздочку ресурса и откройте Favorites. Используйте Share для отправки ссылки."]},
    {id:"privacy",words:["privacy","account","personal data","privacidad","cuenta","приватн","особист","конфиденц","аккаунт","личные данные"],q:["Do I need an account?","¿Necesito una cuenta?","Чи потрібен обліковий запис?","Нужен ли аккаунт?"],a:["You can search without an account. This local assistant does not send or save what you type. Choosing a category uses the map’s normal filters and may refresh your existing search. Optional analytics is described under About HelpMap.","Puedes buscar sin cuenta. Este asistente local no envía ni guarda lo que escribes. Elegir una categoría usa los filtros del mapa y puede actualizar tu búsqueda existente. La medición opcional se explica en Acerca de HelpMap.","Шукати можна без облікового запису. Помічник не надсилає й не зберігає введений текст. Вибір категорії застосовує фільтри карти й може оновити поточний пошук. Необов’язкову аналітику описано в розділі Про HelpMap.","Поиск доступен без аккаунта. Помощник не отправляет и не сохраняет введённый текст. Выбор категории применяет фильтры карты и может обновить текущий поиск. Необязательная аналитика описана в About HelpMap."]},
    {id:"feedback",words:["report error","wrong address","feedback","review site","corregir","error","помилк","відгук","ошибк","отзыв"],q:["How do I give feedback?","¿Cómo envío comentarios?","Як залишити відгук?","Как оставить отзыв?"],a:["Use Community feedback for site feedback or independent expert evaluation for a professional review. Do not share sensitive personal information.","Usa Comentarios de la comunidad o Evaluación de expertos. No compartas información personal sensible.","Скористайтеся відгуками спільноти або незалежною професійною оцінкою. Не передавайте чутливі особисті дані.","Используйте Community feedback или независимую профессиональную оценку. Не передавайте чувствительные личные данные."],link:"/community-reviews",linkLabel:["Community feedback","Comentarios de la comunidad","Відгуки спільноти","Отзывы сообщества"]}
  ];
  const EMERGENCY=/\b(911|988|suicide|kill myself|overdose|heart attack|not breathing|immediate danger|suicidio|sobredosis|no respira|peligro inmediato)\b|суїцид|самогуб|не диха|передоз|самоубий|не дыш|инфаркт|безпосередня небезпека/u;
  function classify(raw){
    const v=String(raw).slice(0,180).normalize("NFKC").toLowerCase();
    if(EMERGENCY.test(v))return {emergency:true,faqs:[],intents:[]};
    // Start on a word boundary, rather than routing "parent" to rent assistance.
    // Locale stems remain prefixes; English tax and program abbreviations are complete words (not taxi or snapshot).
    const wordChar=c=>c!==undefined&&/[\p{L}\p{N}]/u.test(c);
    function position(w){
      for(let i=v.indexOf(w);i>=0;i=v.indexOf(w,i+1)){
        if(i>0&&wordChar(v[i-1]))continue;
        if(["tax","snap","wic","vita","esl","ssa","ssi","ssdi"].includes(w)&&wordChar(v[i+w.length]))continue;
        return i;
      }
      return -1;
    }
    const hits=items=>items.map(([id,words])=>[id,Math.min(...words.map(position).filter(i=>i>=0))]).filter(x=>Number.isFinite(x[1])).sort((a,b)=>a[1]-b[1]).slice(0,3).map(x=>x[0]);
    return {emergency:false,faqs:hits(FAQ.map(x=>[x.id,x.words])),intents:hits(CATS.map(([id,,words])=>[id,words]))};
  }
  let dialog;
  function open(onCategory,opener){
    if(dialog?.open)return;
    const l=Object.hasOwn(COPY,document.documentElement.lang)?document.documentElement.lang:"en",t=COPY[l],li=["en","es","uk","ru"].indexOf(l);
    const node=(tag,text,attrs={})=>{const n=document.createElement(tag);if(text)n.textContent=text;for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);return n;};
    const own=node("dialog","",{"class":"hm-assistant-dialog","aria-labelledby":"hmAssistantHeading"});
    dialog=own;
    const header=node("div","",{"class":"hm-assistant-header"}), heading=node("h2",t[0],{id:"hmAssistantHeading"}),close=node("button","×",{type:"button","aria-label":t[1]});header.append(heading,close);
    const label=node("label",t[2],{for:"hmAssistantInput"}),input=node("textarea","",{id:"hmAssistantInput",rows:"2",maxlength:"180",autocomplete:"off",spellcheck:"false"});
    const go=node("button",t[3],{type:"button","class":"hm-assistant-primary"}),result=node("section","",{role:"status","aria-live":"polite","class":"hm-assistant-results"});
    const faqBox=node("section","",{"class":"hm-assistant-chips","aria-label":t[6]}),catBox=node("section","",{"class":"hm-assistant-chips","aria-label":t[7]});
    function showFAQ(f){const card=node("div","",{"class":"hm-assistant-faq"});card.append(node("strong",f.q[li]),node("p",f.a[li]));if(f.link)card.append(node("a",f.linkLabel[li],{href:f.link}));result.append(card);}
    function categoryButton(id,label){const b=node("button",label,{type:"button"});b.addEventListener("click",()=>{input.value="";own.close();onCategory(id);});return b;}
    for(const f of FAQ){const b=node("button",f.q[li],{type:"button"});b.addEventListener("click",()=>{input.value="";result.replaceChildren();showFAQ(f);});faqBox.append(b);}
    for(const [id,labels] of CATS)catBox.append(categoryButton(id,labels[li]));
    go.addEventListener("click",()=>{
      const c=classify(input.value);input.value="";result.replaceChildren();
      if(c.emergency){result.append(node("p",t[9],{role:"alert"}));return;}
      for(const id of c.faqs)showFAQ(FAQ.find(f=>f.id===id));
      if(c.intents.length){result.append(node("strong",t[4]));for(const id of c.intents)result.append(categoryButton(id,CATS.find(x=>x[0]===id)[1][li]));}
      if(!c.faqs.length&&!c.intents.length)result.append(node("p",t[5]));
    });
    own.append(header,label,input,go,result,node("h3",t[6]),faqBox,node("h3",t[7]),catBox,node("p",t[8],{"class":"hm-assistant-note"}),node("p",t[10],{"class":"hm-assistant-note"}));
    close.onclick=()=>own.close();
    own.addEventListener("close",()=>{input.value="";if(dialog===own)dialog=null;own.remove();opener?.focus({preventScroll:true});},{once:true});
    document.body.append(own);own.showModal();close.focus();
  }
  root.HelpMapAssistant={open,classify,COPY,CATS,FAQ};
})(typeof window!=="undefined"?window:globalThis);
