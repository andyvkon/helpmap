/* Localized fixed UI; no user content or contacts stored in browser. */
(() => {
"use strict";
const dictionary={
 ways:["How we can collaborate","Cómo podemos colaborar","Як ми можемо співпрацювати","Как мы можем сотрудничать"],
 referralHeading:["Community referrals and data","Derivación y datos comunitarios","Направлення та дані громад","Направления и данные сообществ"],
 referral:["Public agencies, community organizations, libraries, educators and workforce partners can help improve listings with current official information and practical feedback on referrals.","Las entidades públicas, organizaciones comunitarias, bibliotecas, centros educativos y aliados laborales pueden ayudar a mejorar las fichas con información oficial actualizada y comentarios prácticos sobre derivaciones.","Державні установи, громадські організації, бібліотеки, освітні заклади та партнери з працевлаштування можуть допомогти покращити записи актуальними офіційними даними та практичними відгуками про направлення.","Государственные ведомства, общественные организации, библиотеки, учебные заведения и партнёры в сфере занятости могут помочь улучшить записи актуальными официальными данными и практическими отзывами о направлениях."],
 partnerSupportHeading:["Technical collaboration and sponsorship","Colaboración técnica y patrocinio","Технічна співпраця та спонсорство","Техническое сотрудничество и спонсорство"],
 partnerSupport:["Data providers, independent professionals and sponsors can propose data-sharing, accessibility testing, translations, technical collaboration or financial and in-kind support. We do not offer paid listings or preferential placement.","Los proveedores de datos, profesionales independientes y patrocinadores pueden proponer compartir datos, probar accesibilidad, hacer traducciones, colaborar técnicamente o aportar apoyo financiero o en especie. No ofrecemos fichas de pago ni posiciones preferentes.","Постачальники даних, незалежні фахівці та спонсори можуть запропонувати обмін даними, тестування доступності, переклади, технічну співпрацю або фінансову чи матеріальну підтримку. Ми не пропонуємо платних записів чи пріоритетного розміщення.","Поставщики данных, независимые специалисты и спонсоры могут предложить обмен данными, тестирование доступности, переводы, техническое сотрудничество или финансовую и материальную поддержку. Мы не предлагаем платные записи или приоритетное размещение."],
 partnerNext:["Describe your proposal below. If the private inbox is unavailable, please try again later.","Describe tu propuesta abajo. Si el buzón privado no está disponible, inténtalo más tarde.","Опишіть вашу пропозицію нижче. Якщо приватна скринька недоступна, спробуйте пізніше.","Опишите ваше предложение ниже. Если личный ящик недоступен, попробуйте позже."],
 back:["Back to HelpMap","Volver a HelpMap","Повернутися до HelpMap","Вернуться в HelpMap"],
 language:["Language","Idioma","Мова","Язык"],
 heading:["Partner with HelpMap","Colabora con HelpMap","Партнерство з HelpMap","Партнёрство с HelpMap"],
 intro:["Represent a nonprofit, public agency, employer, educator or other community partner? Tell us how we could work together.","¿Representas una organización sin fines de lucro, una entidad pública, una empresa, un centro educativo u otro aliado comunitario? Cuéntanos cómo podríamos colaborar.","Представляєте неприбуткову організацію, державну установу, роботодавця, заклад освіти чи іншого партнера громади? Розкажіть, як ми можемо співпрацювати.","Представляете некоммерческую организацию, госучреждение, работодателя, учебное заведение или другого партнёра сообщества? Расскажите, как мы можем сотрудничать."],
 privacy:["This optional form sends your name, organization, business email and proposal to the private HelpMap owner inbox. It is not published or used as a review. Entries expire after 90 days; backups must be deleted within the same retention period. Do not include immigration status, SSNs, medical information, case numbers, addresses, phone numbers or other sensitive information. No files or links are needed.","Este formulario opcional envía tu nombre, organización, correo profesional y propuesta al buzón privado del propietario de HelpMap. No se publica ni se utiliza como reseña. Los registros caducan tras 90 días; las copias de seguridad deben eliminarse dentro del mismo plazo. No incluyas estado migratorio, SSN, datos médicos, números de expediente, direcciones, teléfonos ni información sensible. No se necesitan archivos ni enlaces.","Ця необов’язкова форма передає ваше ім’я, організацію, робочу електронну адресу та пропозицію до приватної скриньки власника HelpMap. Запис не публікується та не використовується як відгук. Записи видаляються після 90 днів; резервні копії потрібно видаляти в той самий строк. Не зазначайте імміграційний статус, SSN, медичну інформацію, номери справ, адреси, телефони чи інші чутливі дані. Файли й посилання не потрібні.","Эта необязательная форма передаёт ваше имя, организацию, рабочий email и предложение в личный ящик владельца HelpMap. Запись не публикуется и не используется как отзыв. Срок хранения — 90 дней; резервные копии необходимо удалять в тот же срок. Не указывайте иммиграционный статус, SSN, медицинские сведения, номера дел, адреса, телефоны и другие чувствительные данные. Файлы и ссылки не нужны."],
 name:["Your name","Tu nombre","Ваше ім’я","Ваше имя"],organization:["Organization","Organización","Організація","Организация"],
 email:["Business contact email","Correo electrónico profesional","Робоча електронна адреса","Рабочий email"],
 proposal:["Brief partnership proposal (20–1000 characters)","Propuesta breve (20–1000 caracteres)","Коротка пропозиція (20–1000 символів)","Краткое предложение (20–1000 символов)"],
 consent:["I voluntarily agree to send these details to HelpMap for consideration of this partnership proposal and possible follow-up. I understand that this is not a public submission.","Acepto voluntariamente enviar estos datos a HelpMap para que considere esta propuesta de colaboración y, si procede, se ponga en contacto conmigo. Entiendo que no es un envío público.","Я добровільно погоджуюся на передачу цих даних HelpMap для розгляду пропозиції про партнерство та можливого подальшого зв’язку. Розумію, що запис не є публічним.","Я добровольно соглашаюсь передать эти данные HelpMap для рассмотрения предложения о партнёрстве и возможной последующей связи. Понимаю, что запись не является публичной."],
 canonical:["English original consent","Consentimiento original en inglés","Оригінал згоди англійською","Оригинал согласия на английском"],
 send:["Send proposal","Enviar propuesta","Надіслати пропозицію","Отправить предложение"],
 sending:["Sending…","Enviando…","Надсилання…","Отправка…"],
 success:["Thank you. Your proposal was received privately. No public review was created.","Gracias. Recibimos tu propuesta de forma privada. No se creó ninguna reseña pública.","Дякуємо. Вашу пропозицію отримано приватно. Публічного відгуку не створено.","Спасибо. Ваше предложение получено приватно. Публичный отзыв не создан."],
 duplicate:["A similar proposal was already received.","Ya se recibió una propuesta similar.","Подібну пропозицію вже отримано.","Похожее предложение уже получено."],
 invalid:["Check the fields and remove sensitive information or links.","Revisa los campos y elimina información sensible o enlaces.","Перевірте поля та вилучіть чутливі дані або посилання.","Проверьте поля и удалите чувствительные данные или ссылки."],
 unavailable:["The private inbox is temporarily unavailable. Try again later.","El buzón privado no está disponible temporalmente. Inténtalo más tarde.","Приватна скринька тимчасово недоступна. Спробуйте пізніше.","Личный ящик временно недоступен. Попробуйте позже."],
 checking:["Checking whether the private inbox is available…","Comprobando si el buzón privado está disponible…","Перевіряємо доступність приватної скриньки…","Проверяем доступность личного ящика…"],
 retry:["Check again","Comprobar de nuevo","Перевірити знову","Проверить снова"],
 rate:["Too many submissions; try later.","Demasiados envíos; inténtalo más tarde.","Забагато запитів; спробуйте пізніше.","Слишком много запросов; попробуйте позже."]
};
const languages=["en","es","uk","ru"],form=document.getElementById("partnershipForm"),status=document.getElementById("partner-status");
const submit=form.querySelector("button[type=submit]"),availability=document.getElementById("partner-availability"),retry=document.getElementById("partner-retry");
const t=key=>dictionary[key][Math.max(0,languages.indexOf(window.HelpMapI18n?.language || "en"))];
let message=null,retryId=null,signature=null,pending=false,stage="checking";
function render(){
 document.querySelectorAll("[data-partner]").forEach(el=>el.textContent=t(el.dataset.partner));
 document.title=t("heading");status.textContent=message?t(message):"";
 submit.disabled=pending||stage!=="available";submit.textContent=t(pending?"sending":"send");
 form.hidden=stage!=="available";
 availability.hidden=stage==="available";
 availability.textContent=stage==="checking"?t("checking"):stage==="unavailable"?t("unavailable"):"";
 retry.hidden=stage!=="unavailable";retry.disabled=stage==="checking";
}
// Readiness response contains only a boolean, never names, counts, or credentials.
async function checkAvailability(focusAfter=false){
 stage="checking";render();
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),8000);
 try{
   const response=await fetch("/api/v2/partnerships/status",{cache:"no-store",signal:controller.signal});
   const result=response.ok?await response.json():null;
   stage=result?.available===true?"available":"unavailable";
 }catch{stage="unavailable";}
 finally{clearTimeout(timer);}
 render();
 if(focusAfter===true&&stage==="available")document.getElementById("partner-heading")?.focus({preventScroll:true});
}
retry.addEventListener("click",()=>checkAvailability(true));
form.addEventListener("submit",async event=>{
 event.preventDefault();if(stage!=="available"||pending||!form.reportValidity())return;
 const fd=new FormData(form),payload={name:String(fd.get("name")||"").trim(),organization:String(fd.get("organization")||"").trim(),email:String(fd.get("email")||"").trim(),proposal:String(fd.get("proposal")||"").trim(),website:String(fd.get("website")||""),consent:fd.get("consent")!==null};
 const current=JSON.stringify(payload);
 if(current!==signature){signature=current;retryId=crypto.randomUUID();}
 pending=true;message=null;render();
 try{
   const response=await fetch("/api/v2/partnerships",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...payload,submission_id:retryId}),cache:"no-store"});
   if(response.ok){message="success";form.reset();retryId=null;signature=null;}
   else message=response.status===409?"duplicate":response.status===429?"rate":response.status===422||response.status===413?"invalid":"unavailable";
 }catch{message="unavailable";}
 finally{pending=false;render();}
});
document.addEventListener("helpmap:languagechange",render);render();checkAvailability();
})();
