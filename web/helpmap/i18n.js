/* HelpMap UI strings: English, Spanish, Ukrainian and Russian.
 * Provider fields and URL destinations are not translated or modified here. */
(() => {
  "use strict";
  const supported = Object.freeze(["en", "es", "uk", "ru"]);
  const storageKey = "helpmap.language";
  const strings = {
    title: ["Community Aid Map", "Mapa de ayuda comunitaria", "Карта допомоги громадам", "Карта помощи сообществам"],
    subtitle: ["U.S. resource search · coverage varies by area", "Recursos en EE. UU. · la cobertura varía por zona", "Пошук допомоги в США · покриття залежить від місцевості", "Поиск помощи в США · охват зависит от района"],
    language: ["Language", "Idioma", "Мова", "Язык"],
    main: ["Community resource finder", "Buscador de recursos comunitarios", "Пошук допомоги та послуг", "Поиск помощи и услуг"],
    map: ["Community aid map", "Mapa de ayuda comunitaria", "Карта допомоги", "Карта помощи"],
    collapseMenu: ["Collapse menu", "Contraer menú", "Згорнути меню", "Свернуть меню"],
    expandMenu: ["Expand menu", "Expandir menú", "Розгорнути меню", "Развернуть меню"],
    panel: ["Find community resources", "Buscar recursos comunitarios", "Знайти допомогу", "Найти помощь"],
    mapInstructions: ["Use the search results to explore resources without the map. With the map focused, use arrow keys to pan and the plus or minus keys to zoom.", "Usa los resultados de búsqueda para explorar recursos sin el mapa. En el mapa, usa las flechas para moverte y las teclas más o menos para cambiar el zoom.", "Переглядайте результати пошуку без карти. Коли карта у фокусі, стрілки пересувають її, а клавіші плюс і мінус змінюють масштаб.", "Просматривайте результаты поиска без карты. Когда карта в фокусе, стрелки перемещают её, а клавиши плюс и минус меняют масштаб."],
    aboutHelpMap: ["About HelpMap", "Acerca de HelpMap", "Про HelpMap", "О HelpMap"],
    aboutHelpMapMission: ["Find nearby help, from food and shelter to job training, English classes and free tax preparation. You can search without an account.", "Encuentra ayuda cerca de ti: alimentos, refugio, capacitación laboral, clases de inglés y preparación gratuita de impuestos. Puedes buscar sin una cuenta.", "Знайдіть допомогу поблизу: від їжі та прихистку до професійного навчання, курсів англійської та безкоштовної підготовки податкових декларацій. Для пошуку не потрібен обліковий запис.", "Найдите помощь рядом: от еды и жилья до профессионального обучения, курсов английского и бесплатной подготовки налоговых деклараций. Для поиска не нужен аккаунт."],
    aboutHelpMapAvailability: ["Coverage varies by area. Check with the provider before visiting: hours, availability and eligibility can change.", "La cobertura varía según la zona. Consulta con la organización antes de ir: el horario, la disponibilidad y los requisitos pueden cambiar.", "Перелік послуг залежить від місцевості. Перед візитом уточніть у надавача послуг години роботи, наявність місць та умови участі.", "Набор услуг зависит от района. Перед визитом уточните у организации часы работы, наличие мест и условия получения помощи."],
    lifeScenariosTitle: ["Help by life situation","Ayuda según tu situación","Допомога за життєвою ситуацією","Помощь по жизненной ситуации"],
    lifeScenariosIntro: ["Choose a situation to select related categories without changing your search area.","Elige una situación para seleccionar categorías relacionadas sin cambiar tu zona de búsqueda.","Оберіть ситуацію, щоб вибрати відповідні категорії без зміни району пошуку.","Выберите ситуацию, чтобы включить подходящие категории без изменения района поиска."],
    lifeJobLoss: ["I lost my job","Perdí mi trabajo","Я втратив(-ла) роботу","Я потерял(а) работу"],
    lifeFood: ["I need food assistance","Necesito ayuda con alimentos","Мені потрібна допомога з харчуванням","Мне нужна помощь с продуктами"],
    lifeRent: ["I need help paying rent","Necesito ayuda para pagar el alquiler","Мені потрібна допомога з оплатою оренди","Мне нужна помощь с оплатой аренды"],
    lifeEnglish: ["I want to learn English","Quiero aprender inglés","Я хочу вивчати англійську","Я хочу изучать английский"],
    lifeProfession: ["I want to learn a new profession","Quiero aprender una nueva profesión","Я хочу опанувати нову професію","Я хочу освоить новую профессию"],
    lifeLegal: ["I need legal assistance","Necesito ayuda legal","Мені потрібна правова допомога","Мне нужна юридическая помощь"],
    lifeUtility: ["I need help with utility bills","Necesito ayuda con las facturas de servicios básicos","Мені потрібна допомога з комунальними платежами","Мне нужна помощь с коммунальными платежами"],
    lifeBusiness: ["I want to start a small business","Quiero iniciar un pequeño negocio","Я хочу відкрити малий бізнес","Я хочу открыть малый бизнес"],
    lifeJobLossNote: ["Employment and general benefits listings. Check each provider for unemployment-related services or eligibility.","Recursos de empleo y prestaciones generales. Consulta a cada proveedor sobre servicios de desempleo o requisitos.","Ресурси з працевлаштування та загальних виплат. Уточніть у надавача послуги чи умови допомоги з безробіттям.","Ресурсы по трудоустройству и общим пособиям. Уточняйте у организаций помощь при безработице и условия."],
    lifeEnglishNote: ["Education listings may include programs other than English classes. Confirm language classes and enrollment with the provider.","Los recursos educativos pueden incluir programas distintos de los cursos de inglés. Confirma las clases y la inscripción con el proveedor.","Освітні ресурси можуть включати програми, що не є курсами англійської. Уточніть мовні заняття та запис у надавача.","Образовательные ресурсы могут включать другие программы помимо английского. Уточните наличие языковых курсов и запись у организации."],
    lifeProfessionNote: ["Employment and education listings are related resources; training, funding and enrollment are not guaranteed.","Los recursos de empleo y educación son opciones relacionadas; no se garantiza la formación, financiación ni inscripción.","Ресурси з працевлаштування та освіти є суміжними; навчання, фінансування та зарахування не гарантовані.","Ресурсы по трудоустройству и образованию связаны с этой целью; обучение, финансирование и зачисление не гарантированы."],
    lifeBusinessNote: ["There is no dedicated small-business filter yet. Employment and general grants/benefits are related listings; confirm business support with the provider.","Todavía no hay un filtro específico de pequeños negocios. Empleo y subvenciones/prestaciones generales son recursos relacionados; confirma el apoyo empresarial con el proveedor.","Окремого фільтра малого бізнесу поки немає. Працевлаштування та загальні гранти/виплати є суміжними ресурсами; уточніть підтримку бізнесу в надавача.","Отдельного фильтра малого бизнеса пока нет. Трудоустройство и общие гранты/пособия — смежные ресурсы; уточните поддержку бизнеса у организации."],
    lifeStatusChooseArea: ["Related filters selected. Choose a state/city or ZIP and press Find Resources.","Filtros relacionados seleccionados. Elige un estado/ciudad o código postal y pulsa Buscar recursos.","Вибрано відповідні фільтри. Оберіть штат/місто або ZIP-код і натисніть «Знайти допомогу».","Подходящие фильтры включены. Выберите штат/город или ZIP-код и нажмите «Найти ресурсы»."],
    lifeStatusSearchArea: ["Related filters selected. Press Search map center to apply them to the current map view.","Filtros relacionados seleccionados. Pulsa Buscar centro del mapa para aplicarlos a la vista actual del mapa.","Вибрано відповідні фільтри. Натисніть «Пошук від центру карти», щоб застосувати їх до поточного виду карти.","Подходящие фильтры включены. Нажмите «Поиск от центра карты», чтобы применить их к текущему виду карты."],
    lifeStatusLoading: ["Updating related listings in your selected area…","Actualizando recursos relacionados en tu zona seleccionada…","Оновлюємо відповідні ресурси у вибраному районі…","Обновляем подходящие ресурсы в выбранном районе…"],
    lifeStatusError: ["Related listings could not be loaded. Try your search again.","No se pudieron cargar los recursos relacionados. Intenta buscar de nuevo.","Не вдалося завантажити відповідні ресурси. Спробуйте пошук ще раз.","Не удалось загрузить подходящие ресурсы. Повторите поиск."],
    lifeStatusEmpty: ["No matching listings in your current area. Review the referral links below or deliberately widen your search; this does not establish that no help exists.","No hay recursos coincidentes en tu zona actual. Consulta los enlaces de referencia de abajo o amplía tu búsqueda deliberadamente; esto no significa que no exista ayuda.","У поточному районі немає відповідних записів. Перегляньте посилання нижче або свідомо розширте пошук; це не означає, що допомоги немає.","В текущем районе нет подходящих записей. Проверьте справочные ссылки ниже или осознанно расширьте поиск; это не означает, что помощи нет."],
    lifeStatusCurrentArea: ["Related listings use your selected search area. Check the provider before relying on a service.","Los recursos relacionados usan tu zona de búsqueda. Consulta al proveedor antes de depender de un servicio.","Відповідні ресурси враховують вибраний район пошуку. Уточніть інформацію в надавача послуг.","Подходящие ресурсы учитывают выбранный район поиска. Уточните информацию у организации."],
    costUnknown: ["Cost not confirmed", "Costo no confirmado", "Вартість не підтверджено", "Стоимость не подтверждена"],
    costUnknownNote: ["Ask the provider about fees, eligibility and current availability. This listing is not confirmed as free.", "Pregunta al proveedor por costos, requisitos y disponibilidad. No se ha confirmado que este servicio sea gratuito.", "Уточніть у надавача оплату, умови та наявність послуг. Не підтверджено, що ця послуга безкоштовна.", "Уточните у организации плату, условия и наличие услуг. Не подтверждено, что эта услуга бесплатна."],
    costJobCorps: ["Job Corps: no-cost program if eligible", "Job Corps: programa gratuito si cumples los requisitos", "Job Corps: безоплатна програма за умови відповідності вимогам", "Job Corps: бесплатная программа при соответствии условиям"],
    costJobCorpsNote: ["Job Corps describes its career training as no-cost for eligible students. Check enrollment requirements and current center availability; other services and external referrals may differ.", "Job Corps ofrece capacitación sin costo a estudiantes elegibles. Verifica los requisitos de inscripción y la disponibilidad del centro; otros servicios pueden ser distintos.", "Job Corps пропонує безоплатне професійне навчання учням, які відповідають вимогам. Уточніть умови вступу та доступність центру; інші послуги можуть відрізнятися.", "Job Corps предлагает бесплатное профессиональное обучение участникам, отвечающим требованиям. Уточните условия поступления и доступность центра; другие услуги могут отличаться."],
    costHrsa: ["HRSA: income-based fee policy", "HRSA: tarifas según ingresos", "HRSA: оплата залежить від доходу", "HRSA: оплата зависит от дохода"],
    costHrsaNote: ["The HRSA Health Center Program requires fee adjustments based on income and family size. Care is not automatically free. Confirm this site's service fees and discount eligibility.", "El programa de centros de salud de HRSA ajusta tarifas según ingresos y tamaño familiar. La atención no es automáticamente gratuita. Confirma las tarifas y los requisitos del descuento.", "Програма медичних центрів HRSA передбачає коригування плати за доходом та розміром сім’ї. Допомога не автоматично безоплатна. Уточніть вартість послуги та умови знижки.", "Программа медицинских центров HRSA предусматривает корректировку платы по доходу и размеру семьи. Помощь не автоматически бесплатна. Уточните стоимость услуги и условия скидки."],
    costCareLink: ["CareLink: eligibility-based discount", "CareLink: descuento según elegibilidad", "CareLink: знижка за умовами участі", "CareLink: скидка при соответствии условиям"],
    costCareLinkNote: ["Cook County Health describes a local financial-assistance program with discounts based on eligibility. It is not nationwide or automatically free. Confirm the service and apply with a financial counselor.", "Cook County Health ofrece un programa local de ayuda financiera con descuentos según requisitos. No es nacional ni automáticamente gratuito. Confirma el servicio con un asesor financiero.", "Cook County Health має місцеву програму фінансової допомоги зі знижками за умовами участі. Вона не загальнонаціональна й не автоматично безоплатна. Уточніть послугу з фінансовим консультантом.", "Cook County Health предлагает местную программу финансовой помощи со скидками при соответствии условиям. Она не действует по всей стране и не гарантирует бесплатную помощь. Уточните услугу у финансового консультанта."],
    costHudAssisted: ["Assisted rental: rent may apply", "Alquiler asistido: puede tener costo", "Субсидована оренда: можлива плата", "Льготная аренда: может взиматься плата"],
    costHudAssistedNote: ["This is an assisted rental property listing, not a free shelter or a guarantee of a vacant unit. Rent, eligibility and waitlists may apply. See the program and source information below.", "Esta es una vivienda de alquiler asistido, no un refugio gratuito ni una garantía de disponibilidad. Pueden aplicar renta, requisitos y listas de espera. Consulta el programa y la fuente.", "Це запис про субсидовану оренду, а не безоплатний притулок чи гарантія вільного житла. Можливі орендна плата, умови та черги. Дивіться програму й джерело нижче.", "Это запись о льготной аренде, а не бесплатный приют или гарантия свободного жилья. Возможны арендная плата, условия и очереди. Смотрите сведения о программе и источнике ниже."],
    costOfficialPolicy: ["Official program policy", "Política oficial del programa", "Офіційні правила програми", "Официальные правила программы"],
    costNotVerification: ["Program guidance is separate from the listing's review status. It does not verify an individual price, eligibility or availability.", "La orientación del programa es independiente del estado de revisión. No verifica el precio individual, los requisitos ni la disponibilidad.", "Правила програми не залежать від статусу перевірки запису. Вони не підтверджують індивідуальну вартість, відповідність вимогам чи наявність.", "Правила программы не заменяют статус проверки записи. Они не подтверждают индивидуальную стоимость, соответствие условиям или наличие услуги."],
    shareBackMap: ["Back to HelpMap", "Volver a HelpMap", "Назад до HelpMap", "Назад к HelpMap"],
    shareLoading: ["Loading public listing…", "Cargando ficha pública…", "Завантаження публічного запису…", "Загрузка публичной записи…"],
    sharePublishedNotice: ["Published directory listing. Confirm services, cost, eligibility and hours before visiting.", "Ficha publicada. Confirma servicios, costos, requisitos y horarios antes de acudir.", "Опублікований запис. Перед візитом уточніть послуги, вартість, умови й години роботи.", "Опубликованная запись. Перед посещением уточните услуги, стоимость, условия и часы работы."],
    shareCostTitle: ["Cost guidance", "Orientación sobre costos", "Інформація про вартість", "Информация о стоимости"],
    shareResource: ["Share link", "Compartir enlace", "Поділитися посиланням", "Поделиться ссылкой"],
    shareCopy: ["Copy link", "Copiar enlace", "Копіювати посилання", "Копировать ссылку"],
    sharePrint: ["Print resource", "Imprimir recurso", "Друкувати ресурс", "Распечатать ресурс"],
    sharePublicLink: ["Public link (resource ID only)", "Enlace público (solo ID del recurso)", "Публічне посилання (лише ID ресурсу)", "Публичная ссылка (только ID ресурса)"],
    shareAddress: ["Address", "Dirección", "Адреса", "Адрес"],
    shareUnavailable: ["This public listing is unavailable or cannot be shared. Return to the map to find other help.", "Esta ficha pública no está disponible o no se puede compartir. Vuelve al mapa para buscar otra ayuda.", "Цей публічний запис недоступний або ним не можна поділитися. Поверніться до карти, щоб знайти іншу допомогу.", "Эта публичная запись недоступна или её нельзя передать. Вернитесь на карту, чтобы найти другую помощь."],
    shareCopied: ["Public link copied.", "Enlace público copiado.", "Публічне посилання скопійовано.", "Публичная ссылка скопирована."],
    shareCopyManually: ["Select and copy the public link.", "Selecciona y copia el enlace público.", "Виділіть і скопіюйте публічне посилання.", "Выделите и скопируйте публичную ссылку."],
    shareOpenPage: ["Open, share or print public details", "Abrir, compartir o imprimir ficha pública", "Відкрити, поділитися або надрукувати публічні відомості", "Открыть, поделиться или распечатать публичные сведения"],
    roadmapMap: ["Resource map", "Mapa de recursos", "Карта ресурсів", "Карта ресурсов"],
    roadmapMission: ["Our mission", "Nuestra misión", "Наша місія", "Наша миссия"],
    roadmapTitle: ["Development roadmap", "Hoja de ruta de desarrollo", "План розвитку", "План развития"],
    roadmapIntro: ["Documented engineering milestones, current work and planned improvements. Completed in Staging is not a public release or a measured community outcome.", "Hitos técnicos documentados, trabajo actual y mejoras planificadas. Completar en Staging no equivale a un lanzamiento público ni a un resultado comunitario medido.", "Задокументовані інженерні етапи, поточні роботи та заплановані покращення. Завершення на Staging не означає публічного запуску або виміряного суспільного результату.", "Задокументированные инженерные этапы, текущая работа и запланированные улучшения. Завершение на Staging не означает публичный запуск или измеренный общественный результат."],
    roadmapEnglishNote: ["Technical milestone notes are in English. Links to the repository may require access.", "Las notas técnicas están en inglés. Los enlaces al repositorio pueden requerir acceso.", "Технічні описи етапів англійською. Посилання на репозиторій можуть потребувати доступу.", "Технические описания этапов на английском. Ссылки на репозиторий могут требовать доступа."],
    impactEnglishNote: ["Mission and evaluation notes are in English. The quick-search links can be used in any supported language.", "Las notas sobre la misión y la evaluación están en inglés. Los enlaces de búsqueda rápida se pueden utilizar en cualquier idioma admitido.", "Опис місії та оцінювання англійською. Посилання швидкого пошуку доступні всіма підтримуваними мовами.", "Описание миссии и оценки на английском. Ссылки быстрого поиска доступны на всех поддерживаемых языках."],
    roadmapFilterLabel: ["Filter milestones", "Filtrar hitos", "Фільтрувати етапи", "Фильтровать этапы"],
    roadmapAll: ["All", "Todos", "Усі", "Все"],
    roadmapCompleted: ["Completed in Staging", "Completado en Staging", "Завершено на Staging", "Завершено на Staging"],
    roadmapProgress: ["In progress", "En curso", "У процесі", "В процессе"],
    roadmapPlanned: ["Planned", "Planificado", "Заплановано", "Запланировано"],
    roadmapShowing: ["Showing {count} of {total} milestones", "Mostrando {count} de {total} hitos", "Показано {count} з {total} етапів", "Показано {count} из {total} этапов"],
    analyticsPrivacyTitle: ["Privacy and anonymous usage counting", "Privacidad y recuento anónimo de uso", "Конфіденційність та анонімний підрахунок", "Конфиденциальность и анонимный подсчёт"],
    analyticsPrivacyCopy: ["Optional: HelpMap can count broad map actions, categories, viewport-size classes, arrival-channel types and manually selected search states to improve the directory. It does not store identities, IP addresses, search text, exact locations, device models, referrer URLs, phone numbers or links in this analytics feature. Only grouped counts are kept for 90 days. Other infrastructure logs are separate. You may stop counting at any time; past combined counts cannot be individually identified or removed. Previous opt-in does not enable these additional counts automatically.", "Opcional: HelpMap puede contar acciones generales del mapa, categorías, tamaños agrupados de pantalla, tipos de canal de acceso y estados de búsqueda seleccionados manualmente para mejorar el directorio. Esta función no guarda identidades, IP, texto de búsqueda, ubicaciones exactas, modelos de dispositivos, URL de referencia, teléfonos ni enlaces. Solo se conservan recuentos agrupados durante 90 días. Otros registros son independientes. Puedes detener el recuento cuando quieras; los recuentos previos no se pueden identificar ni eliminar individualmente. La aceptación anterior no activa estos recuentos adicionales automáticamente.", "За бажанням HelpMap може підраховувати загальні дії й категорії на карті, групи розміру екрана, типи каналу переходу та вручну вибрані штати пошуку для покращення довідника. Ця функція не зберігає ідентифікатори особи, IP-адреси, текст пошуку, точне місцезнаходження, моделі пристроїв, URL переходу, номери телефонів чи посилання. Лише згруповані підрахунки зберігаються 90 днів. Інші журнали ведуться окремо. Ви можете зупинити підрахунок будь-коли; минулі згруповані підрахунки неможливо ідентифікувати чи видалити окремо. Попередня згода не вмикає додаткові підрахунки автоматично.", "По желанию HelpMap может подсчитывать общие действия и категории на карте, группы размеров экрана, типы каналов перехода и вручную выбранные штаты поиска. Это помогает улучшать справочник. Функция не сохраняет идентификаторы личности, IP-адреса, текст поиска, точное местоположение, модели устройств, URL перехода, номера телефонов или ссылки. Только сгруппированные подсчёты хранятся 90 дней. Другие журналы ведутся отдельно. Подсчёт можно остановить в любой момент; прошлые объединённые подсчёты нельзя идентифицировать или удалить по отдельности. Предыдущее согласие не включает дополнительные подсчёты автоматически."],
    analyticsAllow: ["Allow anonymous counting", "Permitir recuento anónimo", "Дозволити анонімний підрахунок", "Разрешить анонимный подсчёт"],
    analyticsStop: ["Stop anonymous counting", "Detener recuento anónimo", "Зупинити анонімний підрахунок", "Остановить анонимный подсчёт"],
    analyticsOff: ["Anonymous event counting is off.", "El recuento anónimo de eventos está desactivado.", "Анонімний підрахунок подій вимкнено.", "Анонимный подсчёт событий выключен."],
    analyticsOn: ["Anonymous event counting is on. You can stop it anytime.", "El recuento anónimo está activado. Puedes detenerlo cuando quieras.", "Анонімний підрахунок увімкнено. Ви можете зупинити його будь-коли.", "Анонимный подсчёт включён. Вы можете остановить его в любой момент."],
    analyticsUnavailable: ["Optional event counting currently unavailable.", "El recuento opcional no está disponible actualmente.", "Необов’язковий підрахунок наразі недоступний.", "Необязательный подсчёт сейчас недоступен."],
    analyticsClearSaved: ["You may clear your saved opt-in.", "Puedes borrar tu consentimiento guardado.", "Ви можете скасувати збережену згоду.", "Вы можете отменить сохранённое согласие."],
    favoritesLink: ["Favorites", "Favoritos", "Обране", "Избранное"],
    more: ["More from HelpMap", "Más de HelpMap", "Більше від HelpMap", "Больше от HelpMap"],
    servicesPage: ["Service directories", "Directorios de servicios", "Довідники послуг", "Справочники услуг"],
    coverageTitle: ["Nationwide coverage", "Cobertura nacional", "Покриття по США", "Покрытие по США"],

    categoryStates: ["Where this help is listed", "Dónde se ofrece esta ayuda", "Де є така допомога", "Где есть такая помощь"],
    categoryStatesMeta: ["{count} listed resources in {states} states/DC · outside your local radius too", "{count} recursos en {states} estados/DC · también fuera del radio local", "{count} ресурсів у {states} штатах/DC · також поза місцевим радіусом", "{count} ресурсов в {states} штатах/DC · в том числе за пределами радиуса"],
    categoryStatesEmpty: ["No mapped resources in this category yet.", "Aún no hay recursos de esta categoría en el mapa.", "Поки немає точок цієї категорії.", "Пока нет точек этой категории."],
    showCategoryMap: ["Show on U.S. map", "Mostrar en el mapa de EE. UU.", "Показати на карті США", "Показать на карте США"],
    stateResults: ["{count} listed resources in {state} · statewide, no radius", "{count} recursos en {state} · en todo el estado, sin radio", "{count} ресурсів у {state} · по всьому штату, без радіуса", "{count} ресурсов в {state} · по всему штату, без радиуса"],
    statePage: ["{start}–{end} of {total}", "{start}–{end} de {total}", "{start}–{end} з {total}", "{start}–{end} из {total}"],
    previousPage: ["Previous", "Anterior", "Попередня", "Предыдущая"],
    nextPage: ["Next", "Siguiente", "Наступна", "Следующая"],
    stateTotals: ["Map points by state", "Puntos por estado", "Точки за штатами", "Точки по штатам"],
    nationalOverview: ["U.S. overview", "Vista de EE. UU.", "Огляд США", "Обзор США"],
    swaggerDocs: ["Swagger API", "API Swagger", "Swagger API", "Swagger API"],
    stateOverviewHint: ["State totals · select a state or zoom in to explore", "Totales estatales · elige un estado o amplía", "Підсумки штатів · виберіть штат або збільште карту", "Количество по штатам · выберите штат или приблизьте карту"],
    browseArea: ["Visible map area", "Zona visible del mapa", "Видима область карти", "Видимая область карты"],
    browseLoading: ["Loading map area…", "Cargando zona…", "Завантаження області…", "Загрузка области…"],
    browseFound: ["{count} resources in this map area", "{count} recursos en esta zona", "{count} ресурсів у цій області", "{count} ресурсов в этой области"],
    browseLimited: ["Showing {count} of {total} · zoom in for more detail", "Mostrando {count} de {total} · amplía para más detalles", "Показано {count} із {total} · збільште карту", "Показано {count} из {total} · приблизьте карту"],
    browsePartial: ["Showing {count} loaded resources · zoom in for more detail", "Mostrando {count} recursos cargados · amplía para más detalles", "Показано {count} завантажених ресурсів · збільште масштаб", "Показано {count} загруженных ресурсов · приблизьте карту"],
    browseEmpty: ["No listed resources in this map area · zoom out or move the map", "No hay recursos en esta zona · aleja o mueve el mapa", "У цій області немає ресурсів · зменште масштаб або перемістіть карту", "В этой области нет ресурсов · отдалите или переместите карту"],
    browseRefreshFailed: ["Could not refresh this area · showing previously loaded resources", "No se pudo actualizar esta zona · se muestran recursos ya cargados", "Не вдалося оновити область · показано раніше завантажені ресурси", "Не удалось обновить область · показаны ранее загруженные ресурсы"],
    coverageMapped: ["mapped nationwide", "en el mapa nacional", "точок на карті США", "точек на карте США"],
    stagingCoverageMeta: ["{published} published · {pending} pending review · {states}/51 states and DC", "{published} publicados · {pending} pendientes de revisión · {states}/51 estados y DC", "{published} опубліковано · {pending} очікують перевірки · {states}/51 штатів і DC", "{published} опубликовано · {pending} ожидают проверки · {states}/51 штатов и DC"],
    pendingReview: ["Pending review","Revisión pendiente","Очікує перевірки","Ожидает проверки"],
    resetFilters: ["Reset filters","Restablecer filtros","Скинути фільтри","Сбросить фильтры"],
    pendingExplanation: ["Imported from a source listing; individual review is pending. Confirm location, availability, eligibility and fees with the provider.","Importado de un listado; pendiente de revisión individual. Confirme ubicación, disponibilidad, requisitos y tarifas.","Імпортовано з джерела; індивідуальна перевірка ще триває. Уточніть адресу, доступність, умови та оплату.","Импортировано из источника; индивидуальная проверка ещё не завершена. Уточните адрес, доступность, условия и стоимость."],
    verifiedExplanation: ["Verification is recorded. Confirm current availability and eligibility before visiting.","La verificación está registrada. Confirme disponibilidad y requisitos.","Перевірку зафіксовано. Уточніть доступність та умови.","Проверка зафиксирована. Уточните доступность и условия."],
    publishedExplanation: ["This listing is published; publication alone does not establish a completed individual verification. Confirm current service details.","Listado publicado; la publicación no acredita verificación individual. Confirme los detalles actuales.","Запис опубліковано; це не підтверджує індивідуальну перевірку. Уточніть актуальні дані.","Запись опубликована; это не подтверждает индивидуальную проверку. Уточните актуальные сведения."],
    publishedStatus: ["Published","Publicado","Опубліковано","Опубликовано"],
    reviewDate: ["Review date on record","Fecha de revisión registrada","Дата перевірки в записі","Дата проверки в записи"],
    sourceUnavailable: ["Source link unavailable.","Enlace de fuente no disponible.","Посилання на джерело недоступне.","Ссылка на источник недоступна."],
    pendingAdvice: ["Confirm location, service availability, eligibility and fees before visiting.","Confirme ubicación, disponibilidad, requisitos y tarifas antes de visitar.","Перед візитом уточніть адресу, доступність послуг, умови та оплату.","Перед посещением уточните адрес, наличие услуги, условия и стоимость."],
    coverageMeta: ["{published} published · {states}/51 states and DC", "{published} publicados · {states}/51 estados y DC", "{published} опубліковано · {states}/51 штатів і DC", "{published} опубликовано · {states}/51 штатов и DC"],
    coverageCategories: ["All category totals", "Totales por categoría", "Кількість за категоріями", "Количество по категориям"],
    coverageAdmin: ["Admin panel", "Administración", "Адмін-панель", "Админ-панель"],
    coverageLoading: ["Loading coverage…", "Cargando cobertura…", "Завантаження покриття…", "Загрузка статистики…"],
    coverageStale: ["Last available count", "Último total disponible", "Останній доступний підрахунок", "Последний доступный подсчёт"],
    coverageUnavailable: ["Coverage unavailable", "Cobertura no disponible", "Покриття недоступне", "Статистика недоступна"],
    statisticsPage: ["Statistics", "Estadísticas", "Статистика", "Статистика"],
    categories: ["Resource categories", "Categorías de recursos", "Категорії допомоги", "Категории помощи"],
    skip: ["Skip to search results", "Ir a los resultados", "Перейти до результатів пошуку", "Перейти к результатам поиска"],
    zip: ["U.S. ZIP code", "Código postal de EE. UU.", "Поштовий індекс США (ZIP)", "Почтовый индекс США (ZIP)"],
    zipPlaceholder: ["Enter ZIP code", "Código postal", "Введіть індекс", "Введите индекс"],
    clear: ["Clear", "Borrar", "Очистити", "Очистить"],
    clearSearch: ["Clear search", "Borrar la búsqueda", "Очистити пошук", "Очистить поиск"],
    radius: ["Search radius", "Radio de búsqueda", "Радіус пошуку", "Радиус поиска"],
    miles: ["{distance} miles", "{distance} mi", "{distance} миль", "{distance} миль"],
    locationSearchMode: ["Search location by", "Buscar ubicación por", "Пошук місця за", "Поиск места по"],
    zipMode: ["ZIP code", "Código postal", "Індекс ZIP", "Индекс ZIP"],
    stateCityMode: ["State & city", "Estado y ciudad", "Штат і місто", "Штат и город"],
    allCities: ["All cities", "Todas las ciudades", "Усі міста", "Все города"],
    noStateMatches: ["No matching states.", "No hay estados coincidentes.", "Штати не знайдено.", "Штаты не найдены."],
    searchByCity: ["Search by city and state", "Buscar por ciudad y estado", "Шукати за містом і штатом", "Искать по городу и штату"],
    searchByZip: ["Search by ZIP code", "Buscar por código postal", "Шукати за поштовим індексом", "Искать по почтовому индексу"],
    cityField: ["City or place", "Ciudad o localidad", "Місто або населений пункт", "Город или населённый пункт"],
    cityOptional: ["(optional)", "(opcional)", "(необов’язково)", "(необязательно)"],
    chooseCity: ["Choose a city from the list", "Elige una ciudad de la lista", "Вибрати місто зі списку", "Выбрать город из списка"],
    clearCity: ["Clear city", "Borrar ciudad", "Очистити місто", "Очистить город"],
    showStatewide: ["Show all resources in this state", "Ver todos los recursos de este estado", "Усі ресурси цього штату", "Показать все ресурсы штата"],
    stateReady: ["Search the entire state, or choose a city for local results.", "Busca en todo el estado o elige una ciudad para resultados locales.", "Шукайте по всьому штату або виберіть місто для місцевих результатів.", "Ищите по всему штату или выберите город для местных результатов."],
    cityChoicesLoading: ["Loading places…", "Cargando localidades…", "Завантаження населених пунктів…", "Загрузка населённых пунктов…"],
    cityChoicesFailed: ["City list unavailable. You can still enter a city or search the state.", "Lista no disponible. Puedes escribir una ciudad o buscar en el estado.", "Список недоступний. Введіть місто або шукайте по штату.", "Список недоступен. Введите город или ищите по штату."],
    cityChoiceCount: ["{count} matching places", "{count} localidades coincidentes", "{count} відповідних населених пунктів", "{count} подходящих населённых пунктов"],
    cityNoChoices: ["No matching places. Try another spelling.", "No hay coincidencias. Prueba otra escritura.", "Немає збігів. Спробуйте інше написання.", "Нет совпадений. Попробуйте другое написание."],
    moreCities: ["Show more cities", "Mostrar más ciudades", "Показати більше міст", "Показать ещё города"],
    cityPlaceholder: ["e.g., Chicago", "p. ej., Chicago", "наприклад, Chicago", "например, Chicago"],
    stateField: ["State or territory", "Estado o territorio", "Штат або територія", "Штат или территория"],
    chooseState: ["Choose a state or territory", "Elige un estado o territorio", "Виберіть штат або територію", "Выберите штат или территорию"],
    invalidCity: ["Enter a city or place and choose its state or territory.", "Ingresa una ciudad o localidad y elige su estado o territorio.", "Введіть місто або населений пункт і виберіть штат чи територію.", "Введите город или населённый пункт и выберите штат или территорию."],
    cityReady: ["Search within a radius of a Census representative point, not the city boundary.", "La búsqueda usa un radio desde un punto representativo del Censo, no los límites de la ciudad.", "Пошук охоплює радіус від репрезентативної точки Бюро перепису, а не межі міста.", "Поиск охватывает радиус от репрезентативной точки Бюро переписи, а не границы города."],
    enterCity: ["Choose a state. The city is optional.", "Elige un estado. La ciudad es opcional.", "Виберіть штат. Місто — необов’язково.", "Выберите штат. Город — необязательное поле."],
    cityNotFound: ["Place not found in the Census index. Check spelling or try a ZIP code or map search.", "No se encontró la localidad en el índice del Censo. Revisa el nombre o prueba con un código postal o el mapa.", "Населений пункт не знайдено в покажчику Бюро перепису. Перевірте назву або спробуйте поштовий індекс чи пошук на карті.", "Населённый пункт не найден в указателе Бюро переписи. Проверьте название или попробуйте почтовый индекс либо поиск по карте."],
    cityAmbiguous: ["Several places in this state match that name. Try a ZIP code or the map.", "Varias localidades del estado coinciden. Prueba con un código postal o el mapa.", "У цьому штаті є кілька збігів. Спробуйте поштовий індекс або пошук на карті.", "В этом штате несколько совпадений. Попробуйте почтовый индекс или поиск по карте."],
    cityArea: ["Within {distance} mi of {city}, {state} (approx.)", "A {distance} mi o menos de {city}, {state} (aprox.)", "До {distance} миль від {city}, {state} (прибл.)", "До {distance} миль от {city}, {state} (прибл.)"],
    searchThisArea: ["Search map center", "Buscar centro del mapa", "Пошук від центру карти", "Поиск от центра карты"],
    modeSearchChoice: ["Find Resources uses the selected location. Map center ignores city or ZIP.", "Buscar recursos usa el lugar elegido. Centro del mapa ignora ciudad o ZIP.", "Пошук ресурсів використовує вибране місце. Центр карти ігнорує місто або ZIP.", "Поиск ресурсов использует выбранное место. Центр карты игнорирует город или ZIP."],
    modeMapCenter: ["Active search: map center. Selected city or ZIP is not used.", "Búsqueda activa: centro del mapa. No se usa ciudad ni ZIP.", "Активний пошук: центр карти. Місто або ZIP не використовується.", "Активный поиск: центр карты. Город или ZIP не используется."],
    modeSelectedLocation: ["Active search: selected state, city or ZIP.", "Búsqueda activa: estado, ciudad o ZIP elegidos.", "Активний пошук: вибраний штат, місто або ZIP.", "Активный поиск: выбранный штат, город или ZIP."],
    mapArea: ["Within {distance} mi of searched map center", "A {distance} mi o menos del centro del mapa buscado", "До {distance} миль від центру пошуку на карті", "До {distance} миль от центра поиска на карте"],
    mapSearchReady: ["Press Search map center to apply your choices to the current map center.", "Pulsa Buscar centro del mapa para aplicar tu selección al centro del mapa.", "Натисніть «Пошук від центру карти», щоб застосувати вибір до центру карти.", "Нажмите «Поиск от центра карты», чтобы применить выбор к центру карты."],
    find: ["Find Resources", "Buscar recursos", "Знайти допомогу", "Найти помощь"],
    searchStart: ["Enter a ZIP code and choose a category to get started. Category is optional.", "Ingresa un código postal para empezar. Elegir una categoría es opcional.", "Введіть поштовий індекс, щоб почати. Категорію можна не вибирати.", "Введите почтовый индекс, чтобы начать. Категорию можно не выбирать."],
    enterZip: ["Enter a ZIP code and press Find Resources to explore nearby assistance.", "Ingresa un código postal y pulsa Buscar recursos para ver la ayuda cercana.", "Введіть індекс і натисніть «Знайти допомогу», щоб переглянути послуги поблизу.", "Введите индекс и нажмите «Найти помощь», чтобы увидеть услуги поблизости."],
    readyToSearch: ["Press Find Resources to search near this ZIP.", "Pulsa Buscar recursos para ver la ayuda cerca de este código postal.", "Натисніть «Знайти допомогу», щоб шукати за цим індексом.", "Нажмите «Найти помощь», чтобы искать по этому индексу."],
    invalidZip: ["Please enter a valid 5-digit U.S. ZIP code.", "Ingresa un código postal válido de EE. UU. de 5 dígitos.", "Введіть дійсний 5-значний поштовий індекс США.", "Введите действительный 5-значный почтовый индекс США."],
    zipNotFound: ["ZIP code not found. Check the number.", "No se encontró el código postal. Revisa el número.", "Поштовий індекс не знайдено. Перевірте цифри.", "Почтовый индекс не найден. Проверьте цифры."],
    searchingNearby: ["Searching for nearby resources…", "Buscando recursos cercanos…", "Шукаємо допомогу поблизу…", "Ищем помощь поблизости…"],
    searching: ["Searching…", "Buscando…", "Пошук…", "Поиск…"],
    truncated: ["Showing the nearest {count} of {total} matches. Choose a category or a smaller radius to narrow the results.", "Se muestran los {count} resultados más cercanos de {total}. Elige una categoría o reduce el radio para acotar la búsqueda.", "Показано найближчі результати: {count} із {total}. Щоб звузити пошук, виберіть категорію або зменште радіус.", "Показаны ближайшие результаты: {count} из {total}. Чтобы сузить поиск, выберите категорию или уменьшите радиус."],
    found: ["Found {count} {noun} within {distance} miles.", "Se encontraron {count} {noun} en un radio de {distance} mi.", "Знайдено {count} {noun} у радіусі {distance} миль.", "Найдено {count} {noun} в радиусе {distance} миль."],
    resourceOne: ["resource", "recurso", "ресурс", "ресурс"],
    resourceFew: ["resources", "recursos", "ресурси", "ресурса"],
    resourceMany: ["resources", "recursos", "ресурсів", "ресурсов"],
    resourceOther: ["resources", "recursos", "ресурсу", "ресурса"],
    noMatches: ["No listed matches within {distance} miles. See other directories in Search results.", "No hay coincidencias en un radio de {distance} mi. Consulta otros directorios en Resultados.", "У радіусі {distance} миль нічого не знайдено. Інші довідники є в результатах пошуку.", "В радиусе {distance} миль ничего не найдено. Другие справочники есть в результатах поиска."],
    emptyDirectory: ["HelpMap has no listed matches here. Try a larger radius, or check these directories:", "HelpMap no tiene resultados en esta zona. Amplía el radio o consulta estos directorios:", "У HelpMap немає результатів для цієї місцевості. Збільште радіус або перегляньте ці довідники:", "В HelpMap нет результатов для этой местности. Увеличьте радиус или посмотрите эти справочники:"],
    errorDirectory: ["While HelpMap search is unavailable, you can check these directories:", "Mientras la búsqueda de HelpMap no esté disponible, puedes consultar estos directorios:", "Поки пошук HelpMap недоступний, перегляньте ці довідники:", "Пока поиск HelpMap недоступен, посмотрите эти справочники:"],
    retryMapArea: ["Retry map area", "Reintentar zona del mapa", "Повторити пошук області", "Повторить поиск области"],
    retryCoverage: ["Retry category coverage", "Reintentar cobertura de categoría", "Повторити перевірку категорії", "Повторить проверку категории"],
    retryCount: ["Retry exact count", "Reintentar recuento exacto", "Повторити точний підрахунок", "Повторить точный подсчёт"],
    exactCountUnavailable: ["Exact count unavailable; displayed points may be incomplete.", "Recuento exacto no disponible; pueden faltar puntos.", "Точна кількість недоступна; показано не всі точки.", "Точное количество недоступно; могут отображаться не все точки."],
    browseBusy: ["The map is busy. Retry this area shortly.", "El mapa está ocupado. Reintenta esta zona en breve.", "Карта перевантажена. Повторіть пошук області невдовзі.", "Карта перегружена. Повторите поиск области через несколько секунд."],
    browseBusyStale: ["The map is busy; showing previously loaded resources. Retry this area shortly.", "El mapa está ocupado; se muestran recursos ya cargados. Reintenta en breve.", "Карта перевантажена; показано попередні результати. Повторіть пошук невдовзі.", "Карта перегружена; показаны ранее загруженные ресурсы. Повторите поиск через несколько секунд."],
    mapBusy: ["The map is busy. Please try again shortly, or use the other directories below.", "El mapa está ocupado. Intenta de nuevo en breve o usa los otros directorios.", "Карта перевантажена. Спробуйте ще раз невдовзі або скористайтеся іншими довідниками нижче.", "Карта перегружена. Попробуйте ещё раз через несколько секунд или воспользуйтесь другими справочниками ниже."],
    searchError: ["Search is temporarily unavailable. Try again, or see other directories in Search results.", "La búsqueda no está disponible temporalmente. Intenta de nuevo o usa los directorios en Resultados.", "Пошук тимчасово недоступний. Спробуйте ще раз або відкрийте довідники в результатах пошуку.", "Поиск временно недоступен. Попробуйте снова или откройте справочники в результатах поиска."],
    categoryScopeNational: ["Category counts · nationwide", "Categorías · todo el país", "Кількість за категоріями · по всій країні", "Количество по категориям · по всей стране"],
    categoryScopeLocal: ["Category counts · selected area", "Categorías · zona seleccionada", "Кількість за категоріями · у вибраній зоні", "Количество по категориям · в выбранной области"],
    allAreas: ["All areas", "Todas las zonas", "Усі райони", "Все районы"],
    area: ["Within {distance} mi of {zip}", "A {distance} mi o menos de {zip}", "До {distance} миль від {zip}", "До {distance} миль от {zip}"],
    results: ["Search results", "Resultados", "Результати пошуку", "Результаты поиска"],
    catAll: ["All resources", "Todos los recursos", "Усі ресурси", "Все ресурсы"],
    catFood: ["Food assistance", "Ayuda alimentaria", "Продуктова допомога", "Продовольственная помощь"],
    drawerGrip: ["Swipe or cycle menu height", "Desliza o cambia la altura del menú", "Проведіть або змініть висоту меню", "Смахните или измените высоту меню"],
    drawerPositionPeek: ["collapsed", "contraído", "згорнуто", "свёрнуто"],
    drawerPositionHalf: ["search height", "altura de búsqueda", "висота пошуку", "высота поиска"],
    drawerPositionFull: ["expanded", "expandido", "розгорнуто", "развёрнуто"],
    catAllHousing: ["All housing assistance", "Toda la ayuda de vivienda", "Уся житлова допомога", "Вся жилищная помощь"],
    catHousingLegacy: ["Other housing & shelter", "Otra ayuda de vivienda y albergue", "Інша житлова допомога", "Другая жилищная помощь"],
    housingAvailabilityNote: ["Affordable housing may require rent, eligibility checks or a waitlist. Shelter listings do not guarantee an available bed.", "La vivienda asequible puede requerir alquiler, cumplir requisitos o entrar en una lista de espera. Los albergues no garantizan camas disponibles.", "Доступне житло може передбачати орендну плату, перевірку умов або чергу. Наявність притулку в переліку не гарантує вільного ліжка.", "Доступное жильё может требовать арендной платы, соответствия условиям или ожидания в очереди. Наличие приюта в списке не гарантирует свободного места."],
    catShelter: ["Housing & shelter", "Vivienda y albergue", "Житло й притулки", "Жильё и приюты"],
    catMedical: ["Medical care", "Atención médica", "Медична допомога", "Медицинская помощь"],
    catLegal: ["Legal aid", "Asistencia legal", "Правова допомога", "Юридическая помощь"],
    catJobs: ["Employment help", "Ayuda para encontrar empleo", "Допомога з працевлаштуванням", "Помощь с трудоустройством"],
    catClothing: ["Clothing assistance", "Ayuda con ropa", "Допомога з одягом", "Помощь с одеждой"],
    catWic: ["WIC nutrition", "Nutrición WIC", "Харчування WIC", "Питание WIC"],
    advancedCategories: ["More category filters", "Más categorías", "Більше категорій", "Больше категорий"],
    chooseCategories: ["Choose one or more categories, or leave all unchecked to show everything.", "Elige una o más categorías o deja todas sin marcar para mostrar todo.", "Виберіть одну чи кілька категорій. Якщо не вибрати жодної, буде показано всі.", "Выберите одну или несколько категорий. Если не выбрать ни одной, будут показаны все."],
    applyCategories: ["Apply categories", "Aplicar categorías", "Застосувати категорії", "Применить категории"],
    categoriesSelected: ["Selected: {count}", "Selección: {count}", "Вибрано: {count}", "Выбрано: {count}"],
    catEmergencyShelter: ["Homeless shelters", "Albergues para personas sin hogar", "Притулки для бездомних", "Приюты для бездомных"],
    catAffordableHousing: ["Affordable housing / subsidies", "Vivienda asequible / subsidios", "Доступне житло / субсидії", "Льготное жильё / субсидии"],
    homelessShelterNote: ["Temporary accommodation for people experiencing homelessness. Contact the shelter for admission and bed availability.", "Alojamiento temporal para personas sin hogar. Consulta admisión y disponibilidad.", "Тимчасовий прихисток для бездомних. Уточніть умови прийому та наявність місць.", "Временный приют для бездомных. Уточните условия приёма и наличие мест."],
    subsidizedHousingNote: ["Income-restricted or subsidized rental housing. Eligibility, rent and waitlists vary; a listing does not guarantee a subsidy or vacancy.", "Viviendas de alquiler con límites de ingresos o subsidios. Los requisitos, el alquiler y las listas de espera varían.", "Орендне житло з обмеженням доходу або субсидією. Умови, орендна плата та черги різняться.", "Арендное жильё с ограничением дохода или субсидией. Условия, плата и очереди различаются."],
    rentalAssistanceNote: ["Help with rent or housing costs. This is not a shelter or an available dwelling.", "Ayuda con el alquiler o gastos de vivienda. No es un albergue ni una vivienda disponible.", "Допомога з орендою або житловими витратами. Це не притулок і не вільне житло.", "Помощь с арендой или жилищными расходами. Это не приют и не свободная квартира."],
    catRentalAssistance: ["Rental assistance", "Ayuda con el alquiler", "Допомога з орендою", "Помощь с арендой"],
    catMentalHealth: ["Mental health services", "Atención de salud mental", "Допомога з психічного здоров’я", "Помощь в области психического здоровья"],
    catSubstanceUse: ["Substance use treatment", "Tratamiento por consumo de sustancias", "Лікування розладів, пов’язаних із вживанням речовин", "Лечение расстройств, связанных с употреблением веществ"],
    catDental: ["Dental assistance", "Atención dental", "Стоматологічна допомога", "Стоматологическая помощь"],
    catRefugee: ["Refugee assistance", "Ayuda para refugiados", "Допомога біженцям", "Помощь беженцам"],
    catChildcare: ["Childcare assistance", "Ayuda con el cuidado de niños", "Допомога з доглядом за дітьми", "Помощь с уходом за детьми"],
    catSnap: ["SNAP", "SNAP", "SNAP", "SNAP"],
    catUtility: ["Utility assistance", "Ayuda con servicios públicos", "Допомога з оплатою комунальних послуг", "Помощь с оплатой коммунальных услуг"],
    catTransportation: ["Transportation assistance", "Ayuda con el transporte", "Допомога з транспортом", "Помощь с транспортом"],
    catEducation: ["Education & ESL", "Educación y clases de inglés", "Освіта й курси англійської", "Образование и курсы английского"],
    catFinancial: ["Financial assistance", "Ayuda económica", "Фінансова допомога", "Финансовая помощь"],
    catVeterans: ["Veterans assistance", "Ayuda para veteranos", "Допомога ветеранам", "Помощь ветеранам"],
    catDisability: ["Disability services", "Servicios para personas con discapacidad", "Послуги для людей з інвалідністю", "Услуги для людей с инвалидностью"],
    catDomesticViolence: ["Domestic violence support", "Apoyo ante la violencia doméstica", "Допомога в разі домашнього насильства", "Помощь при домашнем насилии"],
    catTaxPreparation: ["Free tax preparation", "Preparación gratuita de impuestos", "Безкоштовна підготовка податкової декларації", "Бесплатная подготовка налоговой декларации"],
    referralTaxPreparation: ["Find free tax preparation through the IRS", "Encuentra preparación gratuita de impuestos con el IRS", "Знайдіть безкоштовну податкову допомогу через IRS", "Найдите бесплатную помощь с декларацией через IRS"],
    referralTaxAide: ["Find free tax help through AARP Foundation Tax-Aide", "Encuentra ayuda tributaria gratuita con Tax-Aide de AARP Foundation", "Знайдіть безкоштовну податкову допомогу через AARP Foundation Tax-Aide", "Найдите бесплатную помощь с декларацией через AARP Foundation Tax-Aide"],
    catBenefits: ["Government grants & benefits", "Prestaciones y ayudas del gobierno", "Державні виплати й гранти", "Государственные пособия и гранты"],
    referral211: ["Find local help through 211", "Busca ayuda local con 211", "Знайти місцеву допомогу через 211", "Найти местную помощь через 211"],
    referralEnergy: ["Find help with energy bills through USAGov", "Encuentra ayuda para pagar la energía en USAGov", "Дізнайтеся про допомогу з оплатою комунальних послуг на USAGov", "Узнайте о помощи с оплатой коммунальных услуг на USAGov"],
    referralSurvivors: ["Find support for survivors through the U.S. Department of Justice", "Encuentra apoyo para sobrevivientes en el Departamento de Justicia de EE. UU.", "Знайдіть допомогу для постраждалих через Міністерство юстиції США", "Найдите помощь пострадавшим через Министерство юстиции США"],
    referralHud: ["Search HUD’s Find Shelter directory", "Consulta el directorio Find Shelter de HUD", "Переглянути довідник Find Shelter від HUD", "Посмотреть справочник Find Shelter от HUD"],
    referralMedical: ["Find a health center through HRSA", "Busca un centro de salud con HRSA", "Знайти медичний центр через HRSA", "Найти медицинский центр через HRSA"],
    referralLegal: ["Find a civil legal aid provider through LSC", "Busca asistencia legal civil con LSC", "Знайти допомогу з цивільних справ через LSC", "Найти помощь по гражданским делам через LSC"],
    referralJobs: ["Search CareerOneStop’s American Job Center directory", "Consulta los centros de empleo de CareerOneStop", "Знайти центр зайнятості в довіднику CareerOneStop", "Найти центр занятости в справочнике CareerOneStop"],
    referralWic: ["Find WIC contacts through USDA", "Busca contactos de WIC con USDA", "Знайти контакти WIC через USDA", "Найти контакты WIC через USDA"],
    locate: ["Use my location", "Usar mi ubicación", "Використати моє місцезнаходження", "Использовать моё местоположение"],
    locationUnavailable: ["Location access was not available.", "No se pudo acceder a tu ubicación.", "Не вдалося отримати доступ до місцезнаходження.", "Не удалось получить доступ к местоположению."],
    zoomIn: ["Zoom in", "Acercar", "Збільшити масштаб", "Приблизить"],
    zoomOut: ["Zoom out", "Alejar", "Зменшити масштаб", "Отдалить"],
    back: ["← Back to map", "← Volver al mapa", "← Назад до карти", "← Назад к карте"],
    feedbackQuestion: ["Is this information accurate?", "¿Es correcta esta información?", "Чи правильна ця інформація?", "Эта информация верна?"],
    feedbackIntro: ["Help us keep resource information up to date.", "Ayúdanos a mantener la información actualizada.", "Допоможіть нам підтримувати інформацію актуальною.", "Помогите нам поддерживать информацию в актуальном состоянии."],
    feedbackYes: ["Yes", "Sí", "Так", "Да"],
    feedbackNo: ["No", "No", "Ні", "Нет"],
    feedbackWhy: ["What information is incorrect?", "¿Qué información es incorrecta?", "Яка інформація неправильна?", "Какая информация неверна?"],
    feedbackContact: ["Address or contact details", "Dirección o datos de contacto", "Адреса або контакти", "Адрес или контакты"],
    feedbackServices: ["Available services", "Servicios disponibles", "Доступні послуги", "Доступные услуги"],
    feedbackCost: ["Cost or eligibility", "Costo o requisitos", "Вартість або умови участі", "Стоимость или условия участия"],
    feedbackClosed: ["Location closed", "Centro cerrado", "Заклад зачинено", "Организация закрыта"],
    feedbackHours: ["Opening hours", "Horario de atención", "Години роботи", "Часы работы"],
    feedbackOther: ["Other", "Otro", "Інше", "Другое"],
    feedbackDetail: ["Additional details (optional)", "Detalles adicionales (opcional)", "Додаткові відомості (необов’язково)", "Дополнительные сведения (необязательно)"],
    feedbackPlaceholder: ["Describe what needs correcting", "Describe qué se debe corregir", "Опишіть, що потрібно виправити", "Опишите, что нужно исправить"],
    feedbackPrivacy: ["Please don't include your name, contact details, or private medical or legal information.", "No incluyas tu nombre, datos de contacto ni información médica o legal privada.", "Не зазначайте своє ім’я, контакти або приватну медичну чи юридичну інформацію.", "Не указывайте своё имя, контакты или личную медицинскую либо юридическую информацию."],
    feedbackSend: ["Send correction", "Enviar corrección", "Надіслати виправлення", "Отправить исправление"],
    feedbackThanks: ["Thank you for your feedback!", "¡Gracias por tu comentario!", "Дякуємо за відгук!", "Спасибо за отзыв!"],
    feedbackChoose: ["Choose at least one reason.", "Elige al menos un motivo.", "Оберіть хоча б одну причину.", "Выберите хотя бы одну причину."],
    feedbackSending: ["Sending…", "Enviando…", "Надсилання…", "Отправка…"],
    feedbackRate: ["Too many submissions. Please try again later.", "Demasiados envíos. Inténtalo más tarde.", "Забагато відгуків. Спробуйте пізніше.", "Слишком много ответов. Попробуйте позже."],
    feedbackInvalid: ["Check your correction and remove personal information.", "Revisa la corrección y elimina los datos personales.", "Перевірте виправлення та видаліть особисті дані.", "Проверьте исправление и удалите личные данные."],
    feedbackError: ["Feedback couldn't be sent. Please try again.", "No se pudo enviar el comentario. Inténtalo de nuevo.", "Не вдалося надіслати відгук. Спробуйте знову.", "Не удалось отправить отзыв. Попробуйте снова."],
    selectSeveral: ["Select several", "Elegir varias", "Кілька категорій", "Несколько категорий"],
    programRequirements: ["Requirements", "Requisitos", "Вимоги", "Требования"],
    programUnspecified: ["Service (program not specified)", "Servicio (programa no indicado)", "Послуга (програму не вказано)", "Услуга (программа не указана)"],
    programGenericDescription: ["The exact program is not specified in this source. Confirm services, fees and eligibility before visiting.", "La fuente no indica el programa exacto. Confirma servicios, costos y requisitos antes de ir.", "У джерелі не вказано точну програму. Уточніть послуги, вартість та вимоги перед візитом.", "В источнике не указана точная программа. Уточните услуги, стоимость и требования перед визитом."],
    programServiceUnknown: ["Services, fees and availability at this location may vary.", "Los servicios, costos y disponibilidad pueden variar.", "Послуги, ціни й доступність можуть відрізнятися.", "Услуги, цены и доступность могут отличаться."],
    programSection202Requirements: ["Section 202: one adult 62+; household income <50% of local AMI.", "Sección 202: un adulto de 62+; ingreso familiar <50% del AMI local.", "Section 202: один дорослий 62+; дохід сім’ї <50% місцевого AMI.", "Section 202: один взрослый 62+; доход семьи <50% местного AMI."],
    programHRSA: ["HRSA health center", "Centro de salud HRSA", "Медичний центр HRSA", "Медицинский центр HRSA"],
    programHRSADescription: ["Federally supported health center. Discounts apply by income and family size; not all services are free.", "Centro de salud con apoyo federal. Descuentos según ingresos y tamaño familiar; no todos los servicios son gratuitos.", "Медцентр із федеральною підтримкою. Знижки за доходом і розміром сім’ї; не всі послуги безкоштовні.", "Медцентр с федеральной поддержкой. Скидки по доходу и размеру семьи; не все услуги бесплатны."],
    programReducedCost: ["Sliding-scale fees; a charge may apply", "Tarifa según ingresos; puede haber cobro", "Оплата за доходом; можлива доплата", "Оплата по доходу; возможна доплата"],
    programHRSAEligibility: ["Patients with or without insurance; confirm services", "Pacientes con o sin seguro; confirma servicios", "Пацієнти зі страховкою або без; уточніть послуги", "Пациенты со страховкой или без; уточните услуги"],
    programHRSAIncome: ["≤100% FPL: full discount or nominal fee; >100% to 200%: partial discount.", "≤100% FPL: descuento total o cuota nominal; >100% a 200%: descuento parcial.", "≤100% FPL: повна знижка або символічна плата; >100% до 200%: часткова знижка.", "≤100% FPL: полная скидка или символическая плата; >100% до 200%: частичная скидка."],
    programAskClinic: ["Ask clinic about appointments and sliding-scale application", "Consulta citas y solicitud de tarifa reducida", "Уточніть запис та заяву на знижку", "Уточните запись и заявление на скидку"],
    programJobCorps: ["Job Corps", "Job Corps", "Job Corps", "Job Corps"],
    programJobCorpsDescription: ["Career training and education for eligible young people.", "Formación profesional y educación para jóvenes elegibles.", "Професійне навчання та освіта для молоді, яка відповідає вимогам.", "Профессиональное обучение и образование для молодёжи, отвечающей требованиям."],
    programNoCostEligible: ["Free for eligible participants", "Gratis para participantes elegibles", "Безкоштовно для тих, хто відповідає умовам", "Бесплатно для соответствующих условиям"],
    programJobCorpsAge: ["Ages 16–24; disability-related exceptions possible", "De 16 a 24 años; posibles excepciones por discapacidad", "16–24 роки; можливі винятки через інвалідність", "16–24 года; возможны исключения по инвалидности"],
    programJobCorpsEligibility: ["Low income and qualifying U.S. status/work authorization; admissions review.", "Bajos ingresos y estatus/autorización laboral en EE. UU.; revisión de admisión.", "Низький дохід і відповідний статус/дозвіл на роботу в США; перевірка при вступі.", "Низкий доход и соответствующий статус/разрешение на работу в США; проверка при поступлении."],
    programWicDescription: ["Nutrition support, education and food benefits for qualifying families.", "Apoyo nutricional, educación y alimentos para familias elegibles.", "Харчова підтримка, освіта й продукти для сімей за умовами програми.", "Поддержка питания, обучение и продуктовые пособия для семей по условиям программы."],
    programBenefitEligible: ["Benefits for eligible applicants", "Beneficios para solicitantes elegibles", "Допомога для тих, хто відповідає умовам", "Помощь для соответствующих условиям"],
    programWicAudience: ["Pregnancy, postpartum, breastfeeding; children under 5", "Embarazo, posparto, lactancia; menores de 5 años", "Вагітність, після пологів, грудне вигодовування; діти до 5 років", "Беременность, после родов, кормление; дети до 5 лет"],
    programWicEligibility: ["State income rules or qualifying benefits; residency and nutrition assessment.", "Reglas estatales de ingresos o beneficios válidos; residencia y evaluación nutricional.", "Вимоги штату до доходу або відповідні виплати; проживання та оцінка харчування.", "Требования штата к доходу или подходящие пособия; проживание и оценка питания."],
    programHeadStart: ["Head Start / Early Head Start", "Head Start / Early Head Start", "Head Start / Early Head Start", "Head Start / Early Head Start"],
    programHeadStartDescription: ["Early learning and family support; confirm which program the location operates.", "Aprendizaje temprano y apoyo familiar; confirma qué programa ofrece el centro.", "Раннє навчання та сімейна підтримка; уточніть програму закладу.", "Раннее обучение и семейная поддержка; уточните программу учреждения."],
    programHeadStartAudience: ["Birth to age 5; confirm ages served here", "Nacimiento a 5 años; confirma edades atendidas", "Від народження до 5 років; уточніть вік для цього закладу", "От рождения до 5 лет; уточните возраст для этого учреждения"],
    programHeadStartEligibility: ["Generally ≤100% FPL or qualifying benefits, foster care or homelessness; other exceptions possible.", "Generalmente ≤100% FPL o beneficios válidos, acogida o falta de vivienda; posibles excepciones.", "Зазвичай ≤100% FPL або відповідні виплати, прийомна сім’я чи бездомність; можливі винятки.", "Обычно ≤100% FPL или подходящие пособия, приёмная семья или бездомность; возможны исключения."],
    programSSA: ["Social Security field office", "Oficina del Seguro Social", "Відділення Social Security", "Отделение Social Security"],
    programSSADescription: ["Social Security applications and services, not an automatic cash payment or grant.", "Solicitudes y servicios del Seguro Social; no es un pago o subsidio automático.", "Заяви та послуги Social Security; не автоматична грошова виплата чи грант.", "Заявления и услуги Social Security; не автоматическая выплата или грант."],
    programEOIR: ["EOIR pro bono legal referral", "Referencia legal gratuita EOIR", "Направлення до pro bono юристів EOIR", "Направление к pro bono юристам EOIR"],
    programEOIRDescription: ["Listed immigration legal referral. Confirm case type, capacity and scope.", "Referencia legal de inmigración; confirma tipo de caso, capacidad y alcance.", "Імміграційна правова допомога; уточніть тип справи, можливість і обсяг.", "Иммиграционная правовая помощь; уточните тип дела, возможность и объём."],
    programProBono: ["Pro bono referral; confirm scope", "Referencia pro bono; confirma alcance", "Направлення pro bono; уточніть обсяг", "Направление pro bono; уточните объём"],
    programVITA: ["VITA tax assistance", "Asistencia fiscal VITA", "Податкова допомога VITA", "Налоговая помощь VITA"],
    programVITADescription: ["Volunteer preparation of eligible basic tax returns. Confirm appointment and supported forms.", "Preparación voluntaria de declaraciones básicas elegibles. Confirma cita y formularios.", "Волонтерська підготовка базових декларацій. Уточніть запис і форми.", "Волонтёрская подготовка базовых деклараций. Уточните запись и формы."],
    programVITAEligibility: ["Income limits and supported returns vary by site; check current IRS guidance.", "Límites de ingresos y declaraciones varían; consulta orientación actual del IRS.", "Ліміти доходу та декларації залежать від пункту; перевірте правила IRS.", "Лимиты дохода и декларации зависят от пункта; проверьте правила IRS."],
    programLabel: ["Program / service", "Programa / servicio", "Програма / послуга", "Программа / услуга"],
    programCost: ["Cost", "Costo", "Вартість", "Стоимость"],
    programFor: ["For whom", "Para quién", "Для кого", "Для кого"],
    programApply: ["How to apply", "Cómo solicitar", "Як звернутися", "Как обратиться"],
    programHudAssisted: ["HUD-assisted rental housing", "Vivienda de alquiler con asistencia de HUD", "Орендне житло за підтримки HUD", "Арендное жильё при поддержке HUD"],
    programSection8: ["Section 8 (project-based)", "Section 8 (asociado a la vivienda)", "Section 8 (прив'язана до житла)", "Section 8 (привязана к жилью)"],
    programSection202: ["Section 202 (senior housing)", "Section 202 (vivienda para mayores)", "Section 202 (житло для літніх людей)", "Section 202 (жильё для пожилых)"],
    programSection811: ["Section 811 (disability housing)", "Section 811 (vivienda para personas con discapacidad)", "Section 811 (житло для людей з інвалідністю)", "Section 811 (жильё для людей с инвалидностью)"],
    programSection515: ["Section 515 / Section 8", "Section 515 / Section 8", "Section 515 / Section 8", "Section 515 / Section 8"],
    programHudDescription: ["HUD lists this property in its assisted multifamily portfolio. Assistance may apply only to designated units. This is not a confirmed vacancy or a portable voucher.", "HUD incluye esta propiedad en su cartera de viviendas multifamiliares con asistencia. La ayuda puede limitarse a unidades designadas. No confirma una vacante ni un vale transferible.", "HUD включає цей об'єкт до переліку багатоквартирного житла з державною підтримкою. Допомога може поширюватися лише на визначені квартири. Це не підтверджена вакансія та не переносний ваучер.", "HUD включает этот объект в перечень многоквартирного жилья с государственной поддержкой. Помощь может распространяться только на отдельные квартиры. Это не подтверждённая вакансия и не переносной ваучер."],
    programSection8Description: ["Section 8 project-based assistance reduces rent for qualifying households in participating units.", "La asistencia Section 8 asociada a la vivienda reduce el alquiler de hogares que cumplen los requisitos.", "Section 8 зменшує орендну плату для домогосподарств, які відповідають умовам, у відповідних квартирах.", "Section 8 снижает арендную плату для соответствующих требованиям семей в участвующих квартирах."],
    programSection202Description: ["Section 202 supports housing for eligible older adults; confirm the property's age and income rules.", "Section 202 apoya vivienda para adultos mayores que cumplen los requisitos; confirma las condiciones de edad e ingresos.", "Section 202 підтримує житло для літніх людей, які відповідають умовам; уточніть вимоги до віку та доходу.", "Section 202 поддерживает жильё для пожилых людей, соответствующих условиям; уточните требования к возрасту и доходу."],
    programSection811Description: ["Section 811 supports housing for eligible people with disabilities; confirm the property's admission rules.", "Section 811 apoya vivienda para personas con discapacidad que cumplen los requisitos; confirma las condiciones de admisión.", "Section 811 підтримує житло для людей з інвалідністю, які відповідають умовам; уточніть правила прийому.", "Section 811 поддерживает жильё для людей с инвалидностью, соответствующих условиям; уточните правила приёма."],
    programSection515Description: ["HUD lists a Section 8 contract associated with USDA rural rental housing (Section 515).", "HUD indica un contrato Section 8 asociado a vivienda rural de alquiler del USDA (Section 515).", "HUD зазначає контракт Section 8, пов'язаний із сільським орендним житлом USDA (Section 515).", "HUD указывает контракт Section 8, связанный с сельским арендным жильём USDA (Section 515)."],
    programOfficialInfo: ["Official HUD information", "Información oficial de HUD", "Офіційна інформація HUD", "Официальная информация HUD"],
    programAssistedInventory: ["HUD-listed assisted units (not vacancies):", "Unidades con asistencia según HUD (no vacantes):", "Квартири з підтримкою за даними HUD (не вільні місця):", "Квартиры с поддержкой по данным HUD (не свободные места):"],
    programSubsidizedRent: ["Subsidized rent; not guaranteed free", "Alquiler subsidiado; no necesariamente gratis", "Субсидована оренда; не обов'язково безкоштовно", "Субсидируемая аренда; не обязательно бесплатно"],
    programHudRentUnknown: ["Confirm subsidy and rent with property", "Confirma el subsidio y el alquiler con la propiedad", "Уточніть субсидію та орендну плату", "Уточните субсидию и арендную плату"],
    programCostUnknown: ["Not listed; confirm with provider", "No indicado; confirma con el proveedor", "Не вказано; уточніть у надавача", "Не указана; уточните у поставщика"],
    programFinancialAid: ["Financial assistance; amount varies", "Ayuda económica; importe variable", "Фінансова допомога; сума залежить від умов", "Финансовая помощь; сумма зависит от условий"],
    programOlderAdults: ["Older adults (HUD listing; confirm rules)", "Adultos mayores (listado HUD; confirma requisitos)", "Літні люди (за HUD; уточніть умови)", "Пожилые люди (по данным HUD; уточните условия)"],
    programDisability: ["People with disabilities (HUD listing)", "Personas con discapacidad (listado HUD)", "Люди з інвалідністю (за HUD)", "Люди с инвалидностью (по данным HUD)"],
    programFamilies: ["Families (HUD listing; confirm rules)", "Familias (listado HUD; confirma requisitos)", "Сім'ї (за HUD; уточніть умови)", "Семьи (по данным HUD; уточните условия)"],
    programEligibilityUnknown: ["Confirm eligibility with provider", "Confirma los requisitos con el proveedor", "Уточніть умови участі", "Уточните условия участия"],
    programApplyProperty: ["Ask property management for an application and waitlist status", "Pide una solicitud y el estado de la lista de espera a la administración", "Запитайте в адміністрації про заяву та чергу", "Узнайте у администрации об анкете и очереди"],
    programContactShelter: ["Contact shelter for admission and beds", "Contacta al albergue para admisión y camas", "Зверніться до притулку щодо прийому та місць", "Свяжитесь с приютом по поводу приёма и мест"],
    programApplyAssistance: ["Contact program for application steps", "Contacta al programa para saber cómo solicitar ayuda", "Зверніться до програми щодо подання заяви", "Уточните у программы порядок подачи заявки"],
    programAvailabilityUnknown: ["Availability, rent and waitlist are not confirmed.", "No se confirman disponibilidad, alquiler ni lista de espera.", "Наявність житла, ціна та черга не підтверджені.", "Наличие жилья, цена и очередь не подтверждены."],
    programBedUnknown: ["Bed availability and intake restrictions are not confirmed.", "No se confirman camas disponibles ni restricciones de admisión.", "Наявність місць та умови прийому не підтверджені.", "Наличие мест и условия приёма не подтверждены."],
    programFundingUnknown: ["Funding and eligibility are not confirmed; assistance may have limits.", "No se confirman fondos ni requisitos; la ayuda puede tener límites.", "Фінансування та право на участь не підтверджені; допомога може мати обмеження.", "Финансирование и право на участие не подтверждены; помощь может иметь ограничения."],
    programAffordableHousing: ["Affordable housing", "Vivienda asequible", "Доступне житло", "Доступное жильё"],
    programAffordableDescription: ["A rental housing listing; exact subsidy, rent and qualifying criteria are not specified in the available source.", "Un listado de alquiler; el subsidio, el precio y los requisitos exactos no se especifican en la fuente.", "Орендне житло; у джерелі не зазначені точна субсидія, вартість та умови участі.", "Арендное жильё; в источнике не указаны точная субсидия, стоимость и условия участия."],
    programEmergencyShelter: ["Emergency shelter", "Albergue de emergencia", "Екстрений притулок", "Экстренный приют"],
    programShelterDescription: ["Short-term shelter referral. Ask about admission, meals, fees and available beds before visiting.", "Referencia a un albergue temporal. Consulta admisión, comidas, tarifas y camas antes de visitar.", "Направлення до тимчасового притулку. Перед візитом уточніть прийом, харчування, оплату та місця.", "Направление в временный приют. Перед посещением уточните приём, питание, оплату и наличие мест."],
    programRentalHelp: ["Rental assistance", "Ayuda con el alquiler", "Допомога з орендою", "Помощь с арендой"],
    programRentalDescription: ["A program or referral for help with rent or housing costs, not a claim that a dwelling is available.", "Programa o referencia para gastos de alquiler o vivienda; no significa que haya una vivienda disponible.", "Програма або направлення за допомогою з орендою чи житловими витратами; не означає наявності квартири.", "Программа или направление за помощью с арендой или жилищными расходами; не означает наличие квартиры."],
    programHousingReferral: ["Housing / shelter referral", "Referencia de vivienda o albergue", "Направлення щодо житла чи притулку", "Направление по жилью или приюту"],
    programReferralDescription: ["The source does not specify the exact housing program. Ask the provider what assistance is offered.", "La fuente no especifica el programa de vivienda exacto. Pregunta al proveedor qué ayuda ofrece.", "У джерелі не зазначено точну житлову програму. Уточніть, яку допомогу надають.", "В источнике не указана точная жилищная программа. Уточните, какую помощь предоставляют."],
    programHudPhone: ["Property phone (HUD listing)", "Teléfono de la propiedad (HUD)", "Телефон об'єкта (за HUD)", "Телефон объекта (по HUD)"],
    programHudWebsite: ["HUD housing directory", "Directorio de viviendas HUD", "Каталог житла HUD", "Каталог жилья HUD"],
    website: ["Website", "Sitio web", "Вебсайт", "Сайт"],
    openWebsite: ["Open website", "Abrir sitio web", "Відкрити вебсайт", "Открыть сайт"],
    phone: ["Phone", "Teléfono", "Телефон", "Телефон"],
    eligibility: ["Eligibility", "Requisitos", "Умови отримання допомоги", "Условия получения помощи"],
    notes: ["Notes", "Notas", "Примітки", "Примечания"],
    openSource: ["Open source", "Abrir fuente", "Відкрити джерело", "Открыть источник"],
    source: ["Source", "Fuente", "Джерело", "Источник"],
    verified: ["Verified", "Verificación", "Перевірено", "Проверено"],
    photos: ["Photos & reviews", "Fotos y reseñas", "Фото й відгуки", "Фото и отзывы"],
    googleMaps: ["Open in Google Maps", "Abrir en Google Maps", "Відкрити в Google Картах", "Открыть в Google Картах"],
    details: ["Resource details", "Detalles del recurso", "Відомості про ресурс", "Сведения о ресурсе"],
    hours: ["Hours", "Horario", "Години роботи", "Часы работы"]
  };

  const supportedLanguage = value => {
    const lang = String(value ?? "").toLowerCase().split(/[-_]/)[0];
    return supported.includes(lang) ? lang : null;
  };
  let saved;
  try { saved = window.localStorage.getItem(storageKey); } catch { /* Storage can be disabled. */ }
  let current = supportedLanguage(saved) ?? "en";

  const t = (key, params = {}) => {
    const message = Object.prototype.hasOwnProperty.call(strings, key)
      ? strings[key][supported.indexOf(current)] ?? strings[key][0] : key;
    return message.replace(/\{(\w+)\}/g, (_, name) => params[name] ?? "");
  };
  const number = (value, options = {}) => new Intl.NumberFormat(current, options).format(value);
  const resourceNoun = count => {
    const form = new Intl.PluralRules(current).select(count);
    return t("resource" + form.charAt(0).toUpperCase() + form.slice(1));
  };

  function updateText(root = document) {
    root.querySelectorAll("[data-i18n]").forEach(node => {
      // This attribute belongs on fixed interface text only, never a provider string.
      node.textContent = t(node.dataset.i18n,
        node.dataset.i18nMiles ? {distance: number(Number(node.dataset.i18nMiles))} : {});
    });
    for (const [key, attr] of [["label", "aria-label"], ["placeholder", "placeholder"], ["title", "title"]]) {
      root.querySelectorAll(`[data-i18n-${key}]`).forEach(node =>
        node.setAttribute(attr, t(node.getAttribute(`data-i18n-${key}`))));
    }
  }

  function apply() {
    document.documentElement.lang = current;
    const selector = document.getElementById("helpmapLanguage");
    if (selector) selector.value = current;
    const picker=document.getElementById("languagePicker");
    if(picker && selector) {
      const name=document.getElementById("languageName");
      name.lang=current;name.textContent=selector.selectedOptions[0]?.textContent || current;
      picker.querySelectorAll("[data-language-option]").forEach(button=>
        button.setAttribute("aria-pressed",String(button.dataset.languageOption===current)));
    }
    updateText();
  }

  function setLanguage(lang) {
    const next = supportedLanguage(lang) ?? "en";
    if (next === current) { try { window.localStorage.setItem(storageKey,next); } catch {} return; }
    current = next;
    try { window.localStorage.setItem(storageKey, current); } catch { /* Still change in this tab. */ }
    apply();
    document.dispatchEvent(new CustomEvent("helpmap:languagechange", {detail: {language: current}}));
  }

  const selector = document.getElementById("helpmapLanguage");
  selector?.addEventListener("change", () => setLanguage(selector.value));
  const picker=document.getElementById("languagePicker");
  if(picker && selector){
    selector.hidden=true;picker.hidden=false;
    const summary=picker.querySelector("summary");
    picker.querySelectorAll("[data-language-option]").forEach(button=>button.addEventListener("click",()=>{
      setLanguage(button.dataset.languageOption);picker.open=false;summary.focus({preventScroll:true});
    }));
    picker.addEventListener("keydown",event=>{
      if(event.key==="Escape"&&picker.open){
        event.preventDefault();event.stopPropagation();picker.open=false;summary.focus({preventScroll:true});
      }
    });
    document.addEventListener("pointerdown",event=>{
      if(picker.open&&!picker.contains(event.target))picker.open=false;
    });
  }
  window.HelpMapI18n = Object.freeze({t, number, resourceNoun, setLanguage, updateText, get language() { return current; }});
  apply();
})();


