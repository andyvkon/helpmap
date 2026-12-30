"use strict";
(() => {
  const dictionaries = {
  "From Assistance to Independence": [
    "From Assistance to Independence",
    "De la asistencia a la independencia",
    "Від допомоги до самостійності",
    "От помощи к самостоятельности"
  ],
  "From Assistance to Independence | HelpMap": [
    "From Assistance to Independence | HelpMap",
    "De la asistencia a la independencia | HelpMap",
    "Від допомоги до самостійності | HelpMap",
    "От помощи к самостоятельности | HelpMap"
  ],
  "HelpMap is designed to make it easier to find existing community services in the United States. Use the map to find a provider, then check with that provider about eligibility, cost, hours and availability.": [
    "HelpMap is designed to make it easier to find existing community services in the United States. Use the map to find a provider, then check with that provider about eligibility, cost, hours and availability.",
    "HelpMap facilita encontrar servicios comunitarios existentes en Estados Unidos. Usa el mapa para encontrar un proveedor y confirma con él los requisitos, costos, horarios y disponibilidad.",
    "HelpMap допомагає знаходити наявні громадські послуги в США. Знайдіть надавача на карті та уточніть у нього вимоги, вартість, години роботи й доступність.",
    "HelpMap помогает находить существующие общественные услуги в США. Найдите организацию на карте и уточните у неё условия, стоимость, часы работы и доступность."
  ],
  "Find your next step": [
    "Find your next step",
    "Encuentra tu próximo paso",
    "Знайдіть наступний крок",
    "Найдите свой следующий шаг"
  ],
  "Meet immediate needs": [
    "Meet immediate needs",
    "Atiende tus necesidades inmediatas",
    "Задовольніть нагальні потреби",
    "Решите срочные проблемы"
  ],
  "Look for food, rental assistance or a place to stay.": [
    "Look for food, rental assistance or a place to stay.",
    "Busca alimentos, ayuda con el alquiler o un lugar donde alojarte.",
    "Шукайте їжу, допомогу з орендою або місце для ночівлі.",
    "Найдите питание, помощь с арендой или место для ночлега."
  ],
  "Build skills and find work": [
    "Build skills and find work",
    "Desarrolla habilidades y encuentra trabajo",
    "Розвивайте навички та знаходьте роботу",
    "Развивайте навыки и найдите работу"
  ],
  "Look for English classes, career centers and workforce training. Funding and enrollment are not guaranteed.": [
    "Look for English classes, career centers and workforce training. Funding and enrollment are not guaranteed.",
    "Busca clases de inglés, centros de empleo y formación profesional. No se garantizan la financiación ni la inscripción.",
    "Шукайте курси англійської, центри кар'єри та професійне навчання. Фінансування й зарахування не гарантовані.",
    "Найдите курсы английского, центры занятости и профессиональное обучение. Финансирование и зачисление не гарантированы."
  ],
  "Build financial stability": [
    "Build financial stability",
    "Logra estabilidad financiera",
    "Досягайте фінансової стабільності",
    "Достигайте финансовой стабильности"
  ],
  "Explore tax preparation, legal aid and other services that may be free or subsidized.": [
    "Explore tax preparation, legal aid and other services that may be free or subsidized.",
    "Explora la preparación de impuestos, la asistencia legal y otros servicios que pueden ser gratuitos o subvencionados.",
    "Дізнайтеся про підготовку податкових декларацій, правову допомогу та інші послуги, які можуть бути безкоштовними або субсидованими.",
    "Узнайте о подготовке налоговых деклараций, правовой помощи и других услугах, которые могут быть бесплатными или субсидируемыми."
  ],
  "Coverage and outcomes are different": [
    "Coverage and outcomes are different",
    "La cobertura y los resultados son diferentes",
    "Охоплення та результати — різні поняття",
    "Охват и результаты — разные понятия"
  ],
  "A mapped location does not establish that anyone received help.": [
    "A mapped location does not establish that anyone received help.",
    "Una ubicación en el mapa no demuestra que alguien haya recibido ayuda.",
    "Наявність точки на карті не доводить, що хтось отримав допомогу.",
    "Наличие точки на карте не доказывает, что кто-то получил помощь."
  ],
  "View HelpMap coverage statistics": [
    "View HelpMap coverage statistics",
    "Consulta las estadísticas de cobertura de HelpMap",
    "Перегляньте статистику охоплення HelpMap",
    "Посмотрите статистику охвата HelpMap"
  ],
  "for the directory’s reported reach.": [
    "for the directory’s reported reach.",
    "para conocer el alcance registrado del directorio.",
    "щоб дізнатися про зафіксоване охоплення каталогу.",
    "чтобы узнать о зафиксированном охвате каталога."
  ],
  "Easier referrals may reduce repeat searches and administrative work. HelpMap has not independently established public savings or employment outcomes here.": [
    "Easier referrals may reduce repeat searches and administrative work. HelpMap has not independently established public savings or employment outcomes here.",
    "Facilitar las derivaciones puede reducir las búsquedas repetidas y el trabajo administrativo. HelpMap no ha demostrado aquí de forma independiente ahorros públicos ni resultados de empleo.",
    "Простіше перенаправлення може зменшити повторні пошуки й адміністративну роботу. HelpMap не підтвердив тут незалежно економію державних коштів або результати працевлаштування.",
    "Более простые направления могут сократить повторные поиски и административную работу. HelpMap не подтвердил здесь независимо экономию государственных средств или результаты трудоустройства."
  ],
  "Voluntary anonymous outcomes": [
    "Voluntary anonymous outcomes",
    "Resultados anónimos voluntarios",
    "Добровільні анонімні результати",
    "Добровольные анонимные результаты"
  ],
  "Share whether HelpMap helped you find training, obtain assistance or find employment. These are optional self-reports, not verified results, unique people, or proof that HelpMap caused the outcome. Do not include your name, employer, address, case details or exact location; the form cannot collect them.": [
    "Share whether HelpMap helped you find training, obtain assistance or find employment. These are optional self-reports, not verified results, unique people, or proof that HelpMap caused the outcome. Do not include your name, employer, address, case details or exact location; the form cannot collect them.",
    "Indica si HelpMap te ayudó a encontrar formación, obtener asistencia o conseguir empleo. Son informes personales voluntarios, no resultados verificados, personas únicas ni prueba de que HelpMap causó el resultado. No incluyas tu nombre, empleador, dirección, detalles de tu caso ni ubicación exacta; el formulario no puede recopilarlos.",
    "Повідомте, чи HelpMap допоміг вам знайти навчання, отримати допомогу або роботу. Це добровільні самозвіти, а не перевірені результати, унікальні особи чи доказ причинного зв'язку з HelpMap. Не вказуйте ім'я, роботодавця, адресу, деталі справи або точне місцезнаходження; форма не може збирати ці дані.",
    "Сообщите, помог ли HelpMap найти обучение, получить помощь или трудоустроиться. Это добровольные самоотчёты, а не проверенные результаты, уникальные люди или доказательство того, что результат вызван HelpMap. Не указывайте имя, работодателя, адрес, детали дела или точное местоположение; форма не может собирать эти данные."
  ],
  "Outcome summary not loaded.": [
    "Outcome summary not loaded.",
    "Resumen de resultados no cargado.",
    "Підсумок результатів не завантажено.",
    "Сводка результатов не загружена."
  ],
  "Answer any question you wish": [
    "Answer any question you wish",
    "Responde las preguntas que desees",
    "Дайте відповіді на бажані запитання",
    "Ответьте на любые вопросы по желанию"
  ],
  "Did you receive assistance after looking for help?": [
    "Did you receive assistance after looking for help?",
    "¿Recibiste asistencia después de buscar ayuda?",
    "Чи отримали ви допомогу після пошуку?",
    "Получили ли вы помощь после поиска?"
  ],
  "Did you find a training or education opportunity?": [
    "Did you find a training or education opportunity?",
    "¿Encontraste una oportunidad de formación o educación?",
    "Чи знайшли ви можливість навчання або освіти?",
    "Нашли ли вы возможность обучения или образования?"
  ],
  "Did you obtain employment after using HelpMap?": [
    "Did you obtain employment after using HelpMap?",
    "¿Conseguiste empleo después de usar HelpMap?",
    "Чи працевлаштувалися ви після використання HelpMap?",
    "Трудоустроились ли вы после использования HelpMap?"
  ],
  "Prefer not to answer": [
    "Prefer not to answer",
    "Prefiero no responder",
    "Не хочу відповідати",
    "Предпочитаю не отвечать"
  ],
  "Yes": [
    "Yes",
    "Sí",
    "Так",
    "Да"
  ],
  "No": [
    "No",
    "No",
    "Ні",
    "Нет"
  ],
  "I voluntarily consent to anonymous moderation and aggregate reporting of these answers. Individual answers will not be published. This does not affect access to assistance.": [
    "I voluntarily consent to anonymous moderation and aggregate reporting of these answers. Individual answers will not be published. This does not affect access to assistance.",
    "Doy mi consentimiento voluntario a la moderación anónima y publicación de resultados agregados de estas respuestas. Las respuestas individuales no se publicarán. Esto no afecta el acceso a la asistencia.",
    "Добровільно погоджуюся на анонімну модерацію та узагальнене звітування щодо цих відповідей. Окремі відповіді не публікуватимуться. Це не впливає на доступ до допомоги.",
    "Добровольно соглашаюсь на анонимную модерацию и агрегированную отчётность по этим ответам. Индивидуальные ответы не будут опубликованы. Это не влияет на доступ к помощи."
  ],
  "Submit anonymous report": [
    "Submit anonymous report",
    "Enviar informe anónimo",
    "Надіслати анонімний звіт",
    "Отправить анонимный отчёт"
  ],
  "How we would measure impact": [
    "How we would measure impact",
    "Cómo mediríamos el impacto",
    "Як ми оцінювали б вплив",
    "Как мы могли бы измерить влияние"
  ],
  "Measure time to find an eligible referral using the same scenarios before and after changes. Report sample size, median times and limitations.": [
    "Measure time to find an eligible referral using the same scenarios before and after changes. Report sample size, median times and limitations.",
    "Mide el tiempo para encontrar una derivación adecuada con los mismos escenarios antes y después de los cambios. Informa el tamaño de la muestra, las medianas de tiempo y las limitaciones.",
    "Вимірювати час пошуку відповідного направлення за однаковими сценаріями до та після змін. Звітувати про розмір вибірки, медіанний час і обмеження.",
    "Измерять время поиска подходящего направления в одинаковых сценариях до и после изменений. Указывать размер выборки, медианное время и ограничения."
  ],
  "Invite voluntary, minimal follow-up about whether a resource was useful. Report the response rate and keep self-reported outcomes separate from independently confirmed cases.": [
    "Invite voluntary, minimal follow-up about whether a resource was useful. Report the response rate and keep self-reported outcomes separate from independently confirmed cases.",
    "Solicita un seguimiento voluntario y mínimo sobre la utilidad del recurso. Informa la tasa de respuesta y separa los resultados autodeclarados de los casos confirmados independientemente.",
    "Запропонувати добровільний мінімальний зворотний зв'язок про корисність ресурсу. Звітувати про частку відповідей та відокремлювати самозвіти від незалежно підтверджених випадків.",
    "Предлагать добровольную минимальную обратную связь о пользе ресурса. Указывать долю ответов и отделять самостоятельные отчёты от независимо подтверждённых случаев."
  ],
  "Compare aggregate referral completion and repeated contacts only where a willing partner can provide a baseline and comparable anonymous counts. Report uncertainty and do not treat correlation as causation.": [
    "Compare aggregate referral completion and repeated contacts only where a willing partner can provide a baseline and comparable anonymous counts. Report uncertainty and do not treat correlation as causation.",
    "Compara derivaciones completadas y contactos repetidos en conjunto solo cuando un socio voluntario pueda proporcionar una referencia inicial y recuentos anónimos comparables. Informa la incertidumbre y no confundas correlación con causalidad.",
    "Порівнювати сукупні завершені направлення й повторні звернення лише тоді, коли добровільний партнер може надати базові та зіставні анонімні показники. Звітувати про невизначеність і не вважати кореляцію причинністю.",
    "Сравнивать суммарные завершённые направления и повторные обращения только если партнёр добровольно предоставит исходные и сопоставимые анонимные показатели. Указывать неопределённость и не считать корреляцию причинностью."
  ],
  "No immigration status, case numbers or medical details are needed to evaluate these measures.": [
    "No immigration status, case numbers or medical details are needed to evaluate these measures.",
    "No se necesita el estatus migratorio, números de expediente ni información médica para evaluar estas medidas.",
    "Для оцінювання цих показників не потрібні імміграційний статус, номери справ або медичні відомості.",
    "Для оценки этих показателей не нужны иммиграционный статус, номера дел или медицинские сведения."
  ],
  "Return to HelpMap": [
    "Return to HelpMap",
    "Volver a HelpMap",
    "Повернутися до HelpMap",
    "Вернуться в HelpMap"
  ],
  "HelpMap Development Roadmap | HelpMap": [
    "HelpMap Development Roadmap | HelpMap",
    "Hoja de ruta de desarrollo de HelpMap | HelpMap",
    "План розвитку HelpMap | HelpMap",
    "План развития HelpMap | HelpMap"
  ],
  "Links to the repository may require access.": [
    "Links to the repository may require access.",
    "Los enlaces al repositorio pueden requerir acceso.",
    "Посилання на репозиторій можуть вимагати доступу.",
    "Ссылки на репозиторий могут требовать доступа."
  ],
  "Match counts to the search area": [
    "Match counts to the search area",
    "Ajustar los recuentos al área de búsqueda",
    "Узгодити лічильники з областю пошуку",
    "Согласовать счётчики с областью поиска"
  ],
  "Automated Staging checks covered area-specific counts.": [
    "Automated Staging checks covered area-specific counts.",
    "Las pruebas automáticas en Staging cubrieron los recuentos por área.",
    "Автоматизовані перевірки на Staging охопили лічильники за областями.",
    "Автоматизированные проверки на Staging охватили счётчики по областям."
  ],
  "Test evidence": [
    "Test evidence",
    "Evidencia de pruebas",
    "Докази тестування",
    "Результаты тестирования"
  ],
  "Lightweight asset releases": [
    "Lightweight asset releases",
    "Actualizaciones de archivos ligeras",
    "Легкі оновлення файлів",
    "Легковесные обновления файлов"
  ],
  "Static-only Staging changes gained served-asset checks without unnecessary restart.": [
    "Static-only Staging changes gained served-asset checks without unnecessary restart.",
    "Los cambios exclusivamente estáticos en Staging incorporaron comprobaciones de los archivos servidos sin reinicios innecesarios.",
    "Статичні зміни на Staging отримали перевірки файлів, які обслуговує сервер, без зайвого перезапуску.",
    "Статические изменения на Staging получили проверки обслуживаемых файлов без лишнего перезапуска."
  ],
  "Independent housing filters and public feedback": [
    "Independent housing filters and public feedback",
    "Filtros de vivienda independientes y opiniones públicas",
    "Окремі житлові фільтри та публічні відгуки",
    "Раздельные жилищные фильтры и публичные отзывы"
  ],
  "Separate homeless shelter, affordable housing and rental-assistance counts; moderated community and professional feedback, life-situation searches and an impact pilot.": [
    "Separate homeless shelter, affordable housing and rental-assistance counts; moderated community and professional feedback, life-situation searches and an impact pilot.",
    "Recuentos separados de refugios, vivienda asequible y ayuda con el alquiler; opiniones moderadas de la comunidad y profesionales, búsquedas por situación vital y una prueba piloto de impacto.",
    "Окремі лічильники притулків, доступного житла та допомоги з орендою; модеровані громадські й професійні відгуки, пошук за життєвими ситуаціями та пілот оцінювання впливу.",
    "Отдельные счётчики приютов, доступного жилья и помощи с арендой; модерируемые отзывы сообщества и специалистов, поиск по жизненным ситуациям и пилот оценки влияния."
  ],
  "Release test evidence": [
    "Release test evidence",
    "Evidencia de pruebas de la versión",
    "Докази тестування випуску",
    "Результаты тестирования выпуска"
  ],
  ". No verified public outcomes claimed.": [
    ". No verified public outcomes claimed.",
    ". No se afirman resultados públicos verificados.",
    ". Перевірені суспільні результати не заявлені.",
    ". Подтверждённые общественные результаты не заявлены."
  ],
  "Mobile drawer and local favorites": [
    "Mobile drawer and local favorites",
    "Panel móvil y favoritos locales",
    "Мобільна панель і локальне обране",
    "Мобильная панель и локальное избранное"
  ],
  "Continuous three-position gesture, accessible fixed control, local favorite storage and clear map-area versus location search.": [
    "Continuous three-position gesture, accessible fixed control, local favorite storage and clear map-area versus location search.",
    "Gesto continuo de tres posiciones, control fijo accesible, almacenamiento local de favoritos y distinción clara entre búsqueda por área del mapa y ubicación.",
    "Безперервний жест із трьома положеннями, доступний фіксований елемент керування, локальне збереження обраного й чітке розмежування пошуку за областю карти та місцезнаходженням.",
    "Плавный жест с тремя положениями, доступный фиксированный элемент управления, локальное хранение избранного и чёткое различие поиска по области карты и местоположению."
  ],
  "Responsive test evidence": [
    "Responsive test evidence",
    "Evidencia de pruebas de adaptación",
    "Докази адаптивного тестування",
    "Результаты адаптивного тестирования"
  ],
  ". Physical-device acceptance remains separate.": [
    ". Physical-device acceptance remains separate.",
    ". La aceptación en dispositivos físicos sigue siendo independiente.",
    ". Приймання на фізичних пристроях залишається окремим етапом.",
    ". Приёмка на физических устройствах остаётся отдельным этапом."
  ],
  "Bounded map queries and exact counts": [
    "Bounded map queries and exact counts",
    "Consultas de mapa limitadas y recuentos exactos",
    "Обмежені запити карти й точні лічильники",
    "Ограниченные запросы карты и точные счётчики"
  ],
  "Bounded radius payload and draft-scope scan preserve exact results and withdrawal precedence.": [
    "Bounded radius payload and draft-scope scan preserve exact results and withdrawal precedence.",
    "La carga limitada por radio y la revisión de borradores conservan resultados exactos y la prioridad de las retiradas.",
    "Обмежений обсяг даних за радіусом і сканування чернеток зберігають точні результати та пріоритет відкликання.",
    "Ограниченный объём данных по радиусу и сканирование черновиков сохраняют точные результаты и приоритет отзыва."
  ],
  ". Synthetic load improvements are not measured AWS capacity.": [
    ". Synthetic load improvements are not measured AWS capacity.",
    ". Las mejoras con cargas sintéticas no representan capacidad de AWS medida.",
    ". Покращення синтетичного навантаження не є виміряною потужністю AWS.",
    ". Улучшения при синтетической нагрузке не являются измеренной мощностью AWS."
  ],
  "Privacy-conscious analytics and role guards": [
    "Privacy-conscious analytics and role guards",
    "Análisis respetuoso con la privacidad y protección de roles",
    "Аналітика з повагою до приватності та захист ролей",
    "Аналитика с учётом приватности и разграничение ролей"
  ],
  "Explicit consent for coarse aggregate context, minimized data, restricted review access and defensive header validation.": [
    "Explicit consent for coarse aggregate context, minimized data, restricted review access and defensive header validation.",
    "Consentimiento explícito para contexto agregado general, minimización de datos, acceso restringido a opiniones y validación defensiva de encabezados.",
    "Явна згода на узагальнений контекст, мінімізація даних, обмежений доступ до відгуків і захисна валідація заголовків.",
    "Явное согласие на обобщённый контекст, минимизация данных, ограниченный доступ к отзывам и защитная проверка заголовков."
  ],
  ". Real traffic and public outcomes are not established.": [
    ". Real traffic and public outcomes are not established.",
    ". No se han establecido el tráfico real ni los resultados públicos.",
    ". Реальний трафік і суспільні результати не встановлені.",
    ". Реальный трафик и общественные результаты не установлены."
  ],
  "Clear cost and eligibility guidance": [
    "Clear cost and eligibility guidance",
    "Orientación clara sobre costos y requisitos",
    "Зрозумілі пояснення вартості та вимог",
    "Понятные пояснения стоимости и условий"
  ],
  "Source-specific program guidance labels confirmed general policy separately from unknown individual prices and the review status.": [
    "Source-specific program guidance labels confirmed general policy separately from unknown individual prices and the review status.",
    "La orientación específica de cada programa distingue la política general confirmada de los precios individuales desconocidos y del estado de revisión.",
    "Пояснення за джерелами програм відокремлюють підтверджені загальні правила від невідомих індивідуальних цін та статусу перевірки.",
    "Пояснения по источникам программ отделяют подтверждённые общие правила от неизвестных индивидуальных цен и статуса проверки."
  ],
  ". The service-level cost filter is not yet released.": [
    ". The service-level cost filter is not yet released.",
    ". El filtro de costo por servicio aún no se ha publicado.",
    ". Фільтр вартості послуг ще не випущено.",
    ". Фильтр стоимости услуг ещё не выпущен."
  ],
  "Shareable public resource details": [
    "Shareable public resource details",
    "Detalles públicos de recursos para compartir",
    "Публічні картки ресурсів для поширення",
    "Публичные карточки ресурсов для обмена"
  ],
  "Separate public resource page with explicit copy, share and print, current-public-status recheck and conservative safeguarded-category exclusions.": [
    "Separate public resource page with explicit copy, share and print, current-public-status recheck and conservative safeguarded-category exclusions.",
    "Página pública separada del recurso con opciones explícitas de copiar, compartir e imprimir, nueva comprobación del estado público y exclusiones conservadoras de categorías protegidas.",
    "Окрема публічна сторінка ресурсу з явними діями копіювання, поширення й друку, повторною перевіркою публічного статусу та консервативними виключеннями захищених категорій.",
    "Отдельная публичная страница ресурса с явными действиями копирования, обмена и печати, повторной проверкой публичного статуса и осторожным исключением защищённых категорий."
  ],
  ". No automatic sharing or location tracking.": [
    ". No automatic sharing or location tracking.",
    ". Sin intercambio automático ni seguimiento de ubicación.",
    ". Без автоматичного поширення або відстеження місцезнаходження.",
    ". Без автоматической отправки или отслеживания местоположения."
  ],
  "Service offerings and geographic data quality": [
    "Service offerings and geographic data quality",
    "Servicios ofrecidos y calidad de datos geográficos",
    "Пропозиції послуг та якість географічних даних",
    "Предложения услуг и качество географических данных"
  ],
  "Reconcile source records and map locations; design evidence-gated cost and program facets without treating pending or duplicate records as verified. Separate migration review remains required.": [
    "Reconcile source records and map locations; design evidence-gated cost and program facets without treating pending or duplicate records as verified. Separate migration review remains required.",
    "Concilia registros de origen y ubicaciones del mapa; diseña filtros de costo y programas basados en evidencia sin considerar verificados registros pendientes o duplicados. Sigue siendo necesaria una revisión de migración separada.",
    "Узгодити записи джерел та точки карти; розробити фільтри вартості й програм на основі доказів, не вважаючи неперевірені чи дубльовані записи підтвердженими. Окрема перевірка міграції все ще потрібна.",
    "Согласовать записи источников и точки карты; разработать фильтры стоимости и программ на основе доказательств, не считая непроверенные или дублированные записи подтверждёнными. Отдельная проверка миграции по-прежнему обязательна."
  ],
  "Public Beta acceptance": [
    "Public Beta acceptance",
    "Aceptación de la beta pública",
    "Приймання публічної бета-версії",
    "Приёмка публичной бета-версии"
  ],
  "Complete authenticated Staging, physical-device, accessibility, performance and security acceptance before public rollout, with explicit approval.": [
    "Complete authenticated Staging, physical-device, accessibility, performance and security acceptance before public rollout, with explicit approval.",
    "Completa la aceptación autenticada en Staging, en dispositivos físicos, de accesibilidad, rendimiento y seguridad antes del lanzamiento público, con aprobación explícita.",
    "Завершити авторизоване приймання на Staging, фізичних пристроях, перевірки доступності, продуктивності й безпеки перед публічним запуском, за явним погодженням.",
    "Завершить авторизованную приёмку на Staging, физических устройствах, проверку доступности, производительности и безопасности перед публичным запуском, с явным одобрением."
  ],
  "Independent community outcomes and partnerships": [
    "Independent community outcomes and partnerships",
    "Resultados comunitarios independientes y colaboraciones",
    "Незалежні суспільні результати й партнерства",
    "Независимые общественные результаты и партнёрства"
  ],
  "Evaluate referral success and search time with willing partners, consent and clear measurement limitations. No savings, employment or beneficiary figures are assumed.": [
    "Evaluate referral success and search time with willing partners, consent and clear measurement limitations. No savings, employment or beneficiary figures are assumed.",
    "Evalúa el éxito de las derivaciones y el tiempo de búsqueda con socios voluntarios, consentimiento y límites de medición claros. No se presuponen cifras de ahorro, empleo ni beneficiarios.",
    "Оцінити успішність направлень і час пошуку з добровільними партнерами, згодою та чіткими обмеженнями вимірювання. Жодні показники економії, працевлаштування або отримувачів допомоги не припускаються.",
    "Оценить успешность направлений и время поиска с добровольными партнёрами, согласием и ясными ограничениями измерения. Никакие цифры экономии, трудоустройства или получателей помощи не предполагаются."
  ],
  "Development milestones": [
    "Development milestones",
    "Hitos de desarrollo",
    "Етапи розробки",
    "Этапы разработки"
  ],
  "Assistance received": [
    "Assistance received",
    "Asistencia recibida",
    "Отримано допомогу",
    "Получена помощь"
  ],
  "Training opportunity found": [
    "Training opportunity found",
    "Oportunidad de formación encontrada",
    "Знайдено можливість навчання",
    "Найдена возможность обучения"
  ],
  "Employment obtained": [
    "Employment obtained",
    "Empleo conseguido",
    "Отримано роботу",
    "Получена работа"
  ],
  "No approved anonymous outcome reports yet.": [
    "No approved anonymous outcome reports yet.",
    "Aún no hay informes anónimos aprobados.",
    "Поки немає схвалених анонімних звітів.",
    "Пока нет одобренных анонимных отчётов."
  ],
  "at least {n} anonymous affirmative reports": [
    "at least {n} anonymous affirmative reports",
    "al menos {n} informes anónimos afirmativos",
    "щонайменше {n} анонімних ствердних відповідей",
    "не менее {n} анонимных утвердительных ответов"
  ],
  "not enough reports to display": [
    "not enough reports to display",
    "no hay suficientes informes para mostrar",
    "недостатньо звітів для показу",
    "недостаточно отчётов для отображения"
  ],
  ". Counts are self-reports only, not unique users or independently verified outcomes.": [
    ". Counts are self-reports only, not unique users or independently verified outcomes.",
    ". Los recuentos son solo autoinformes, no usuarios únicos ni resultados verificados independientemente.",
    ". Показники є лише самозвітами, не унікальними користувачами чи незалежно підтвердженими результатами.",
    ". Показатели являются только самоотчётами, не уникальными пользователями или независимо подтверждёнными результатами."
  ],
  "Outcome summary temporarily unavailable.": [
    "Outcome summary temporarily unavailable.",
    "Resumen de resultados temporalmente no disponible.",
    "Підсумок результатів тимчасово недоступний.",
    "Сводка результатов временно недоступна."
  ],
  "Choose at least one answer and confirm voluntary consent.": [
    "Choose at least one answer and confirm voluntary consent.",
    "Selecciona al menos una respuesta y confirma tu consentimiento voluntario.",
    "Виберіть принаймні одну відповідь і підтвердьте добровільну згоду.",
    "Выберите хотя бы один ответ и подтвердите добровольное согласие."
  ],
  "Too many reports. Try again later.": [
    "Too many reports. Try again later.",
    "Demasiados informes. Inténtalo más tarde.",
    "Забагато звітів. Спробуйте пізніше.",
    "Слишком много отчётов. Попробуйте позже."
  ],
  "Could not submit; try again later.": [
    "Could not submit; try again later.",
    "No se pudo enviar; inténtalo más tarde.",
    "Не вдалося надіслати; спробуйте пізніше.",
    "Не удалось отправить; попробуйте позже."
  ],
  "Thank you. Your report is awaiting moderation and is not counted yet.": [
    "Thank you. Your report is awaiting moderation and is not counted yet.",
    "Gracias. Tu informe está pendiente de moderación y aún no se ha contabilizado.",
    "Дякуємо. Ваш звіт очікує модерації й ще не врахований.",
    "Спасибо. Ваш отчёт ожидает модерации и ещё не учтён."
  ],
  "Submission unavailable.": [
    "Submission unavailable.",
    "Envío no disponible.",
    "Надсилання недоступне.",
    "Отправка недоступна."
  ],
  "HelpMap | National service directories": [
    "HelpMap | National service directories",
    "HelpMap | Directorios nacionales de servicios",
    "HelpMap | Національні каталоги послуг",
    "HelpMap | Национальные каталоги услуг"
  ],
  "National service directories": [
    "National service directories",
    "Directorios nacionales de servicios",
    "Національні каталоги послуг",
    "Национальные каталоги услуг"
  ],
  "Back to HelpMap": [
    "Back to HelpMap",
    "Volver a HelpMap",
    "Назад до HelpMap",
    "Назад к HelpMap"
  ],
  "HelpMap / Find assistance": [
    "HelpMap / Find assistance",
    "HelpMap / Buscar asistencia",
    "HelpMap / Знайти допомогу",
    "HelpMap / Найти помощь"
  ],
  "Use the official and nonprofit directories below if you cannot find a nearby point on the map. These links do not represent individual providers, locations, availability, or guaranteed assistance.": [
    "Use the official and nonprofit directories below if you cannot find a nearby point on the map. These links do not represent individual providers, locations, availability, or guaranteed assistance.",
    "Usa los directorios oficiales y de organizaciones sin fines de lucro si no encuentras un punto cercano en el mapa. Estos enlaces no representan proveedores individuales, ubicaciones, disponibilidad ni asistencia garantizada.",
    "Скористайтеся офіційними каталогами й каталогами неприбуткових організацій, якщо не знайдете точки поруч на карті. Посилання не означають окремих надавачів, адрес, доступності чи гарантованої допомоги.",
    "Воспользуйтесь официальными каталогами и каталогами некоммерческих организаций, если не найдёте точку рядом на карте. Ссылки не означают отдельных организаций, адресов, доступности или гарантированной помощи."
  ],
  "Search by type of help": [
    "Search by type of help",
    "Buscar por tipo de ayuda",
    "Пошук за типом допомоги",
    "Поиск по типу помощи"
  ],
  "Category": [
    "Category",
    "Categoría",
    "Категорія",
    "Категория"
  ],
  "All categories": [
    "All categories",
    "Todas las categorías",
    "Усі категорії",
    "Все категории"
  ],
  "Loading directory…": [
    "Loading directory…",
    "Cargando directorio…",
    "Завантаження каталогу…",
    "Загрузка каталога…"
  ],
  "If you are in immediate danger, call 911. Separate directories may have their own privacy policies and eligibility rules.": [
    "If you are in immediate danger, call 911. Separate directories may have their own privacy policies and eligibility rules.",
    "Si estás en peligro inmediato, llama al 911. Los directorios independientes pueden tener sus propias políticas de privacidad y requisitos.",
    "Якщо ви в безпосередній небезпеці, телефонуйте 911. Окремі каталоги можуть мати власні правила конфіденційності та вимоги.",
    "Если вам угрожает непосредственная опасность, звоните 911. Отдельные каталоги могут иметь собственные правила конфиденциальности и условия."
  ],
  "{n} public directory links": [
    "{n} public directory links",
    "{n} enlaces a directorios públicos",
    "Посилань на публічні каталоги: {n}",
    "Ссылок на публичные каталоги: {n}"
  ],
  "Directory temporarily unavailable. You can still search the map.": [
    "Directory temporarily unavailable. You can still search the map.",
    "Directorio temporalmente no disponible. Aún puedes buscar en el mapa.",
    "Каталог тимчасово недоступний. Ви можете шукати на карті.",
    "Каталог временно недоступен. Вы можете искать на карте."
  ],
  "HelpMap | Resource coverage": [
    "HelpMap | Resource coverage",
    "HelpMap | Cobertura de recursos",
    "HelpMap | Охоплення ресурсів",
    "HelpMap | Охват ресурсов"
  ],
  "Back to the HelpMap search": [
    "Back to the HelpMap search",
    "Volver a la búsqueda de HelpMap",
    "Назад до пошуку HelpMap",
    "Назад к поиску HelpMap"
  ],
  "HelpMap / Data Quality": [
    "HelpMap / Data Quality",
    "HelpMap / Calidad de datos",
    "HelpMap / Якість даних",
    "HelpMap / Качество данных"
  ],
  "Resource coverage": [
    "Resource coverage",
    "Cobertura de recursos",
    "Охоплення ресурсів",
    "Охват ресурсов"
  ],
  "A live aggregate of the current database. Resource records are not user counts or evidence that someone received assistance.": [
    "A live aggregate of the current database. Resource records are not user counts or evidence that someone received assistance.",
    "Resumen agregado de la base de datos actual. Los registros no representan usuarios ni prueban que alguien haya recibido asistencia.",
    "Поточні агреговані дані бази. Записи ресурсів не є кількістю користувачів або доказом отримання допомоги.",
    "Текущие агрегированные данные базы. Записи ресурсов не являются числом пользователей или доказательством получения помощи."
  ],
  "View and data status": [
    "View and data status",
    "Vista y estado de datos",
    "Режим і стан даних",
    "Режим и состояние данных"
  ],
  "Loading published statistics…": [
    "Loading published statistics…",
    "Cargando estadísticas publicadas…",
    "Завантаження опублікованої статистики…",
    "Загрузка опубликованной статистики…"
  ],
  "Review statistics (administrator)": [
    "Review statistics (administrator)",
    "Estadísticas de revisión (administrador)",
    "Статистика перевірки (адміністратор)",
    "Статистика проверки (администратор)"
  ],
  "Admin token": [
    "Admin token",
    "Token de administrador",
    "Токен адміністратора",
    "Токен администратора"
  ],
  "Show draft intake totals": [
    "Show draft intake totals",
    "Mostrar totales de borradores",
    "Показати підсумки чернеток",
    "Показать итоги черновиков"
  ],
  "The token is sent only to this server, never saved in browser storage. This view never returns draft addresses.": [
    "The token is sent only to this server, never saved in browser storage. This view never returns draft addresses.",
    "El token se envía solo a este servidor y nunca se guarda en el navegador. Esta vista nunca devuelve direcciones de borradores.",
    "Токен надсилається лише на цей сервер і ніколи не зберігається у браузері. Цей режим не повертає адреси чернеток.",
    "Токен отправляется только на этот сервер и никогда не сохраняется в браузере. Этот режим не возвращает адреса черновиков."
  ],
  "Back to published coverage": [
    "Back to published coverage",
    "Volver a cobertura publicada",
    "Назад до опублікованого охоплення",
    "Назад к опубликованному охвату"
  ],
  "At a glance": [
    "At a glance",
    "Resumen",
    "Короткий огляд",
    "Краткий обзор"
  ],
  "Coverage by state": [
    "Coverage by state",
    "Cobertura por estado",
    "Охоплення за штатами",
    "Охват по штатам"
  ],
  "Choose a state tile for its mapped point count. The table below shows nationwide totals. Tiles suggest location; boundaries are not to scale.": [
    "Choose a state tile for its mapped point count. The table below shows nationwide totals. Tiles suggest location; boundaries are not to scale.",
    "Selecciona un estado para ver sus puntos en el mapa. La tabla muestra totales nacionales. Las casillas indican la ubicación; los límites no están a escala.",
    "Виберіть штат, щоб побачити кількість точок на карті. Таблиця показує загальнонаціональні підсумки. Плитки приблизно вказують розташування; межі не в масштабі.",
    "Выберите штат, чтобы увидеть число точек карты. Таблица показывает общенациональные итоги. Плитки приблизительно обозначают расположение; границы не в масштабе."
  ],
  "Choose a state to see its count.": [
    "Choose a state to see its count.",
    "Selecciona un estado para ver su recuento.",
    "Виберіть штат, щоб побачити кількість.",
    "Выберите штат, чтобы увидеть количество."
  ],
  "Show breakdown": [
    "Show breakdown",
    "Mostrar desglose",
    "Показати розподіл",
    "Показать разбивку"
  ],
  "By category": [
    "By category",
    "Por categoría",
    "За категорією",
    "По категории"
  ],
  "By state or territory": [
    "By state or territory",
    "Por estado o territorio",
    "За штатом або територією",
    "По штату или территории"
  ],
  "By source": [
    "By source",
    "Por fuente",
    "За джерелом",
    "По источнику"
  ],
  "By field presence": [
    "By field presence",
    "Por presencia de campos",
    "За заповненням полів",
    "По заполненности полей"
  ],
  "Counts by category": [
    "Counts by category",
    "Recuentos por categoría",
    "Кількість за категорією",
    "Количество по категориям"
  ],
  "Label": [
    "Label",
    "Etiqueta",
    "Назва",
    "Название"
  ],
  "Records": [
    "Records",
    "Registros",
    "Записи",
    "Записи"
  ],
  "Map points": [
    "Map points",
    "Puntos en el mapa",
    "Точки карти",
    "Точки карты"
  ],
  "Coverage is the number of records in each area. Verification dates record a review marker; confirm service eligibility and availability before relying on a listing.": [
    "Coverage is the number of records in each area. Verification dates record a review marker; confirm service eligibility and availability before relying on a listing.",
    "La cobertura es el número de registros por área. Las fechas de verificación indican revisión; confirma los requisitos y la disponibilidad antes de confiar en un registro.",
    "Охоплення — кількість записів у кожній області. Дати перевірки вказують на факт перегляду; уточніть вимоги й доступність перед використанням запису.",
    "Охват — количество записей в каждой области. Даты проверки обозначают факт рассмотрения; уточните условия и доступность перед использованием записи."
  ],
  "US states and DC coverage tiles": [
    "US states and DC coverage tiles",
    "Casillas de cobertura de los estados de EE. UU. y DC",
    "Плитки охоплення штатів США та округу Колумбія",
    "Плитки охвата штатов США и округа Колумбия"
  ],
  "Not tracked": [
    "Not tracked",
    "No registrado",
    "Не відстежується",
    "Не отслеживается"
  ],
  "Nationwide counts by category": [
    "Nationwide counts by category",
    "Recuentos nacionales por categoría",
    "Кількість по країні за категорією",
    "Количество по стране по категориям"
  ],
  "Nationwide counts by state or territory": [
    "Nationwide counts by state or territory",
    "Recuentos nacionales por estado o territorio",
    "Кількість по країні за штатом або територією",
    "Количество по стране по штатам или территориям"
  ],
  "Nationwide counts by source": [
    "Nationwide counts by source",
    "Recuentos nacionales por fuente",
    "Кількість по країні за джерелом",
    "Количество по стране по источникам"
  ],
  "Nationwide counts by field presence": [
    "Nationwide counts by field presence",
    "Recuentos nacionales por presencia de campos",
    "Кількість по країні за заповненням полів",
    "Количество по стране по заполненности полей"
  ],
  "No matching records.": [
    "No matching records.",
    "No hay registros coincidentes.",
    "Немає відповідних записів.",
    "Нет подходящих записей."
  ],
  "Resource records": [
    "Resource records",
    "Registros de recursos",
    "Записи ресурсів",
    "Записи ресурсов"
  ],
  "With map coordinates": [
    "With map coordinates",
    "Con coordenadas de mapa",
    "З координатами карти",
    "С координатами карты"
  ],
  "States and DC": [
    "States and DC",
    "Estados y DC",
    "Штати й округ Колумбія",
    "Штаты и округ Колумбия"
  ],
  "Cities (city + jurisdiction)": [
    "Cities (city + jurisdiction)",
    "Ciudades (ciudad y jurisdicción)",
    "Міста (місто й юрисдикція)",
    "Города (город и юрисдикция)"
  ],
  "County equivalents (approx.)": [
    "County equivalents (approx.)",
    "Equivalentes de condado (aprox.)",
    "Еквіваленти округів (прибл.)",
    "Эквиваленты округов (прибл.)"
  ],
  "Categories": [
    "Categories",
    "Categorías",
    "Категорії",
    "Категории"
  ],
  "Named data sources": [
    "Named data sources",
    "Fuentes de datos identificadas",
    "Названі джерела даних",
    "Именованные источники данных"
  ],
  "Unique organizations": [
    "Unique organizations",
    "Organizaciones únicas",
    "Унікальні організації",
    "Уникальные организации"
  ],
  "Distinct resource titles (proxy)": [
    "Distinct resource titles (proxy)",
    "Títulos distintos de recursos (indicador)",
    "Різні назви ресурсів (наближений показник)",
    "Различные названия ресурсов (косвенный показатель)"
  ],
  "Verification dates recorded": [
    "Verification dates recorded",
    "Fechas de verificación registradas",
    "Зафіксовані дати перевірки",
    "Зафиксированные даты проверки"
  ],
  "Published records": [
    "Published records",
    "Registros publicados",
    "Опубліковані записи",
    "Опубликованные записи"
  ],
  "Pending review": [
    "Pending review",
    "Pendiente de revisión",
    "Очікують перевірки",
    "Ожидают проверки"
  ],
  "Admin view": [
    "Admin view",
    "Vista de administrador",
    "Режим адміністратора",
    "Режим администратора"
  ],
  "Duplicates removed": [
    "Duplicates removed",
    "Duplicados eliminados",
    "Видалені дублікати",
    "Удалённые дубликаты"
  ],
  "See import reports": [
    "See import reports",
    "Ver informes de importación",
    "Дивіться звіти імпорту",
    "Смотрите отчёты импорта"
  ],
  "Last recorded import": [
    "Last recorded import",
    "Última importación registrada",
    "Останній зафіксований імпорт",
    "Последний зафиксированный импорт"
  ],
  "Not recorded": [
    "Not recorded",
    "No registrado",
    "Не зафіксовано",
    "Не зафиксировано"
  ],
  "Field presence": [
    "Field presence",
    "Presencia de campos",
    "Заповнення полів",
    "Заполненность полей"
  ],
  "No records": [
    "No records",
    "Sin registros",
    "Немає записів",
    "Нет записей"
  ],
  "{n} mapped points": [
    "{n} mapped points",
    "{n} puntos en el mapa",
    "Точок на карті: {n}",
    "Точек на карте: {n}"
  ],
  "{n} records": [
    "{n} records",
    "{n} registros",
    "Записів: {n}",
    "Записей: {n}"
  ],
  "Administrator view: includes drafts and published records. Drafts have not been released.": [
    "Administrator view: includes drafts and published records. Drafts have not been released.",
    "Vista de administrador: incluye borradores y registros publicados. Los borradores no se han publicado.",
    "Режим адміністратора: чернетки та опубліковані записи. Чернетки не випущені.",
    "Режим администратора: черновики и опубликованные записи. Черновики не выпущены."
  ],
  "Closed Staging preview: published and map-eligible pending-review records. Not public release.": [
    "Closed Staging preview: published and map-eligible pending-review records. Not public release.",
    "Vista previa cerrada de Staging: registros publicados y pendientes aptos para el mapa. No es un lanzamiento público.",
    "Закритий попередній перегляд Staging: опубліковані й придатні для карти записи, що очікують перевірки. Не публічний випуск.",
    "Закрытый предварительный просмотр Staging: опубликованные и пригодные для карты записи, ожидающие проверки. Не публичный релиз."
  ],
  "Public view: published records only.": [
    "Public view: published records only.",
    "Vista pública: solo registros publicados.",
    "Публічний режим: лише опубліковані записи.",
    "Публичный режим: только опубликованные записи."
  ],
  "Loading coverage…": [
    "Loading coverage…",
    "Cargando cobertura…",
    "Завантаження охоплення…",
    "Загрузка охвата…"
  ],
  "Access was not authorized.": [
    "Access was not authorized.",
    "Acceso no autorizado.",
    "Доступ не авторизовано.",
    "Доступ не авторизован."
  ],
  "Statistics are currently unavailable.": [
    "Statistics are currently unavailable.",
    "Estadísticas no disponibles actualmente.",
    "Статистика наразі недоступна.",
    "Статистика сейчас недоступна."
  ],
  "Could not reach the statistics service.": [
    "Could not reach the statistics service.",
    "No se pudo contactar con el servicio de estadísticas.",
    "Не вдалося підключитися до сервісу статистики.",
    "Не удалось подключиться к сервису статистики."
  ],
  "Food banks & pantries": [
    "Food banks & pantries",
    "Bancos de alimentos y despensas",
    "Продовольчі банки та комори",
    "Продовольственные банки и пункты выдачи"
  ],
  "Housing & shelter (legacy umbrella)": [
    "Housing & shelter (legacy umbrella)",
    "Vivienda y refugio (grupo anterior)",
    "Житло й притулки (попередня загальна категорія)",
    "Жильё и приюты (прежняя общая категория)"
  ],
  "Free & low-cost clinics": [
    "Free & low-cost clinics",
    "Clínicas gratuitas y de bajo costo",
    "Безкоштовні та недорогі клініки",
    "Бесплатные и недорогие клиники"
  ],
  "Immigration & legal aid": [
    "Immigration & legal aid",
    "Asistencia legal e inmigración",
    "Імміграційна та правова допомога",
    "Иммиграционная и правовая помощь"
  ],
  "Employment & workforce": [
    "Employment & workforce",
    "Empleo y formación laboral",
    "Працевлаштування та професійні навички",
    "Трудоустройство и профессиональные навыки"
  ],
  "Clothing assistance": [
    "Clothing assistance",
    "Ayuda con ropa",
    "Допомога з одягом",
    "Помощь с одеждой"
  ],
  "Emergency shelters": [
    "Emergency shelters",
    "Refugios de emergencia",
    "Екстрені притулки",
    "Экстренные приюты"
  ],
  "Affordable housing": [
    "Affordable housing",
    "Vivienda asequible",
    "Доступне житло",
    "Доступное жильё"
  ],
  "Rental assistance": [
    "Rental assistance",
    "Ayuda con el alquiler",
    "Допомога з орендою",
    "Помощь с арендой"
  ],
  "Mental health services": [
    "Mental health services",
    "Servicios de salud mental",
    "Послуги психічного здоров'я",
    "Услуги психического здоровья"
  ],
  "Dental assistance": [
    "Dental assistance",
    "Asistencia dental",
    "Стоматологічна допомога",
    "Стоматологическая помощь"
  ],
  "Refugee assistance": [
    "Refugee assistance",
    "Ayuda a refugiados",
    "Допомога біженцям",
    "Помощь беженцам"
  ],
  "Childcare assistance": [
    "Childcare assistance",
    "Ayuda con el cuidado infantil",
    "Допомога з доглядом за дітьми",
    "Помощь с уходом за детьми"
  ],
  "Utility assistance": [
    "Utility assistance",
    "Ayuda con servicios públicos",
    "Допомога з комунальними послугами",
    "Помощь с коммунальными услугами"
  ],
  "Transportation assistance": [
    "Transportation assistance",
    "Ayuda de transporte",
    "Допомога з транспортом",
    "Помощь с транспортом"
  ],
  "Education & ESL": [
    "Education & ESL",
    "Educación e inglés (ESL)",
    "Освіта та англійська (ESL)",
    "Образование и английский (ESL)"
  ],
  "Financial assistance": [
    "Financial assistance",
    "Ayuda financiera",
    "Фінансова допомога",
    "Финансовая помощь"
  ],
  "Veterans assistance": [
    "Veterans assistance",
    "Ayuda a veteranos",
    "Допомога ветеранам",
    "Помощь ветеранам"
  ],
  "Disability services": [
    "Disability services",
    "Servicios para personas con discapacidad",
    "Послуги для людей з інвалідністю",
    "Услуги для людей с инвалидностью"
  ],
  "Domestic violence support": [
    "Domestic violence support",
    "Apoyo ante la violencia doméstica",
    "Допомога у разі домашнього насильства",
    "Помощь при домашнем насилии"
  ],
  "Government grants & benefits": [
    "Government grants & benefits",
    "Subvenciones y prestaciones públicas",
    "Державні гранти та пільги",
    "Государственные гранты и льготы"
  ],
  "USDA National Hunger Hotline and local food help": [
    "USDA National Hunger Hotline and local food help",
    "USDA: línea nacional contra el hambre y ayuda alimentaria local",
    "USDA: національна гаряча лінія з питань голоду та місцева продовольча допомога",
    "USDA: национальная горячая линия по вопросам голода и местная продовольственная помощь"
  ],
  "HUD Find Shelter and local resources": [
    "HUD Find Shelter and local resources",
    "HUD: búsqueda de refugios y recursos locales",
    "HUD: пошук притулків і місцевих ресурсів",
    "HUD: поиск приютов и местных ресурсов"
  ],
  "HRSA Find a Health Center": [
    "HRSA Find a Health Center",
    "HRSA: buscar un centro de salud",
    "HRSA: пошук медичного центру",
    "HRSA: поиск медицинского центра"
  ],
  "Legal Services Corporation: find civil legal help": [
    "Legal Services Corporation: find civil legal help",
    "Legal Services Corporation: encontrar ayuda legal civil",
    "Legal Services Corporation: пошук цивільної правової допомоги",
    "Legal Services Corporation: поиск гражданско-правовой помощи"
  ],
  "CareerOneStop American Job Center Finder": [
    "CareerOneStop American Job Center Finder",
    "CareerOneStop: búsqueda de centros American Job Center",
    "CareerOneStop: пошук центрів American Job Center",
    "CareerOneStop: поиск центров American Job Center"
  ],
  "United Way: find your local 211": [
    "United Way: find your local 211",
    "United Way: encontrar el 211 local",
    "United Way: знайти місцеву службу 211",
    "United Way: найти местную службу 211"
  ],
  "USDA WIC state program contacts": [
    "USDA WIC state program contacts",
    "USDA: contactos del programa WIC por estado",
    "USDA: контакти програми WIC за штатами",
    "USDA: контакты программы WIC по штатам"
  ],
  "SAMHSA treatment locator": [
    "SAMHSA treatment locator",
    "SAMHSA: buscador de tratamiento",
    "SAMHSA: пошук лікування",
    "SAMHSA: поиск лечения"
  ],
  "National Institute of Dental and Craniofacial Research: finding low-cost dental care": [
    "National Institute of Dental and Craniofacial Research: finding low-cost dental care",
    "National Institute of Dental and Craniofacial Research: encontrar atención dental económica",
    "National Institute of Dental and Craniofacial Research: пошук недорогої стоматологічної допомоги",
    "National Institute of Dental and Craniofacial Research: поиск недорогой стоматологической помощи"
  ],
  "Department of Veterans Affairs location finder": [
    "Department of Veterans Affairs location finder",
    "Department of Veterans Affairs: buscador de centros",
    "Department of Veterans Affairs: пошук установ",
    "Department of Veterans Affairs: поиск учреждений"
  ],
  "ChildCare.gov: resources by state or territory": [
    "ChildCare.gov: resources by state or territory",
    "ChildCare.gov: recursos por estado o territorio",
    "ChildCare.gov: ресурси за штатом або територією",
    "ChildCare.gov: ресурсы по штату или территории"
  ],
  "USDA state SNAP directory": [
    "USDA state SNAP directory",
    "USDA: directorio estatal de SNAP",
    "USDA: каталог SNAP за штатами",
    "USDA: каталог SNAP по штатам"
  ],
  "HHS LIHEAP local contacts and help": [
    "HHS LIHEAP local contacts and help",
    "HHS: contactos y ayuda local de LIHEAP",
    "HHS: місцеві контакти й допомога LIHEAP",
    "HHS: местные контакты и помощь LIHEAP"
  ],
  "HUD Find Shelter": [
    "HUD Find Shelter",
    "HUD: buscar refugio",
    "HUD: пошук притулку",
    "HUD: поиск приюта"
  ],
  "HUD Resource Locator": [
    "HUD Resource Locator",
    "HUD: buscador de recursos",
    "HUD: пошук ресурсів",
    "HUD: поиск ресурсов"
  ],
  "HUD Rental Assistance Resources": [
    "HUD Rental Assistance Resources",
    "HUD: recursos de ayuda con el alquiler",
    "HUD: ресурси допомоги з орендою",
    "HUD: ресурсы помощи с арендой"
  ],
  "Office of Refugee Resettlement State Program Directory": [
    "Office of Refugee Resettlement State Program Directory",
    "Office of Refugee Resettlement: directorio estatal de programas",
    "Office of Refugee Resettlement: каталог програм за штатами",
    "Office of Refugee Resettlement: каталог программ по штатам"
  ],
  "USAGov English and ESL Class Finder": [
    "USAGov English and ESL Class Finder",
    "USAGov: búsqueda de clases de inglés y ESL",
    "USAGov: пошук курсів англійської та ESL",
    "USAGov: поиск курсов английского и ESL"
  ],
  "USAGov Benefit Finder for Financial Help": [
    "USAGov Benefit Finder for Financial Help",
    "USAGov: buscador de prestaciones de ayuda financiera",
    "USAGov: пошук програм фінансової допомоги",
    "USAGov: поиск программ финансовой помощи"
  ],
  "Grants.gov Eligibility Information": [
    "Grants.gov Eligibility Information",
    "Grants.gov: información sobre requisitos",
    "Grants.gov: інформація про вимоги",
    "Grants.gov: информация об условиях"
  ],
  "Department of Justice Resources for Survivors": [
    "Department of Justice Resources for Survivors",
    "Department of Justice: recursos para sobrevivientes",
    "Department of Justice: ресурси для постраждалих",
    "Department of Justice: ресурсы для пострадавших"
  ],
  "USDA Emergency Food Assistance Program Contacts": [
    "USDA Emergency Food Assistance Program Contacts",
    "USDA: contactos del programa de asistencia alimentaria de emergencia",
    "USDA: контакти програми екстреної продовольчої допомоги",
    "USDA: контакты программы экстренной продовольственной помощи"
  ],
  "USAGov Emergency Food Assistance": [
    "USAGov Emergency Food Assistance",
    "USAGov: asistencia alimentaria de emergencia",
    "USAGov: екстрена продовольча допомога",
    "USAGov: экстренная продовольственная помощь"
  ],
  "Title": [
    "Title",
    "Título",
    "Назва",
    "Название"
  ],
  "Summary": [
    "Summary",
    "Resumen",
    "Опис",
    "Описание"
  ],
  "Address": [
    "Address",
    "Dirección",
    "Адреса",
    "Адрес"
  ],
  "City": [
    "City",
    "Ciudad",
    "Місто",
    "Город"
  ],
  "State": [
    "State",
    "Estado",
    "Штат",
    "Штат"
  ],
  "ZIP": [
    "ZIP",
    "Código postal",
    "ZIP",
    "ZIP"
  ],
  "Phone": [
    "Phone",
    "Teléfono",
    "Телефон",
    "Телефон"
  ],
  "Website": [
    "Website",
    "Sitio web",
    "Сайт",
    "Сайт"
  ],
  "Working hours": [
    "Working hours",
    "Horario",
    "Години роботи",
    "Часы работы"
  ],
  "Source name": [
    "Source name",
    "Nombre de la fuente",
    "Назва джерела",
    "Название источника"
  ],
  "Source URL": [
    "Source URL",
    "URL de la fuente",
    "URL джерела",
    "URL источника"
  ],
  "Verification date": [
    "Verification date",
    "Fecha de verificación",
    "Дата перевірки",
    "Дата проверки"
  ]
};
  const locales = ["en","es","uk","ru"];
  const language = () => window.HelpMapI18n?.language || "en";
  function t(key, params = {}) {
    const row = Object.prototype.hasOwnProperty.call(dictionaries,key) ? dictionaries[key] : null;
    const value = row ? row[locales.indexOf(language())] || row[0] : key;
    return value.replace(/\{(\w+)\}/g, (_,name) => params[name] ?? "");
  }
  function render() {
    document.querySelectorAll("[data-page-text]").forEach(node => {
      node.textContent=t(node.dataset.pageText);
    });
    document.querySelectorAll("[data-page-label]").forEach(node => node.setAttribute("aria-label",t(node.dataset.pageLabel)));
  }
  window.HelpMapPublicContent=Object.freeze({t, language});
  document.addEventListener("helpmap:languagechange", render);
  render();
})();
