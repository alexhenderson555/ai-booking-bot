# Ориентиры для «Ниша бизнеса» (данные калькулятора)

Поля `avgCheck` и прочие дефолты в `app.js` для базы **«город-миллионник»** сверялись с публичными материалами **2025–начало 2026**: отраслевые сводки, новости по исследованиям банков/ОФД, отраслевые СМИ. Это **не** официальная статистика Росстата по каждой нише, а **взвешенная оценка** для прототипа аудита. Числа нужно пересматривать по мере выхода новых отчётов.

### Остальные поля (`adminSalary`, `rentCost`, маржа, слайдеры)

- **`adminSalary`** — ориентир по найму администратора/менеджера записи в городе ~1 млн жит.: индексация **~+12%** к прежним типовым значениям под рост фонда оплаты труга в сфере услуг 2025–2026 (агрегированные обсуждения инфляции и ставок в SMB; точная вилка по региону — уточнять локально).
- **`rentCost`** — коммерческая аренда под точку услуг: **~+10%** к базе как грубый шаг под рост арендных ставок в крупных городах в отраслевых обзорах недвижимости (не поминутная котировка).
- **`avgMargin`** — чуть снижена там, где давление фиксированных затрат (аренда, закупка материалов) сильнее (салоны, клиника, фитнес, оптика); для «знаний» (репетитор, психология, бухгалтерия) маржа остаётся высокой.
- **`manualPercent`**, **`noShowPercent`**, **`cancellationPercent`** — подогнаны к логике ниши и к бенчмаркам в PDF (см. `benchmarks` в `app.js`), плюс лёгкое снижение доли ручной записи из‑за распространения онлайн-каналов.
- **`bookingsDay`**, **`avgServiceTime`** — точечные правки (напр. клиника: чуть длиннее слот при том же потоке; фитнес: уже согласованы с полем чека).

| Ключ ниши | Что заложено в `avgCheck` (кратко) | Примеры источников |
|-----------|-------------------------------------|---------------------|
| `beauty` | Средний чек в сегменте beauty 2025–2026 (рост к ~2,0–2,7 тыс. ₽ в разных выборках) | [Sostav — рост трат на бьюти](https://www.sostav.ru/publication/v-rossii-vyros-spros-na-byuti-uslugi-77158.html); [Refinanc — оборот рынка](https://refinanc.ru/journal/oborot-rynka-byuti-uslug-vyros-na-17-9-v-2025-godu-rost-obespechen-povysheniem-tsen/); [Retail.ru — косметика/чек](https://www.retail.ru/news/sredniy-chek-v-magazinakh-kosmetiki-vyros-na-27-14-yanvarya-2026-273377/) |
| `barbershop` | Средний чек барбершопов ~1,7–2,1 тыс. ₽ в 2025 году | [Evotor / YooMoney](https://yoomoney.ru/page?id=524795); [Buybrand (+14% к чеку)](https://buybrand.ru/news/sredniy-chek-v-barbershopakh-i-salonakh-krasoty-vyros-na-14-za-god/) |
| `clinic` | Высокий средний чек в частной стоматологии 2025 (~9,8–10,1 тыс. ₽); в форме — смешанный ориентир ниже пика рынка | [CheckIndex](https://checkindex.ru/issledovaniya/zuby-vyrastili-cennik/); [Ria EANews и др.](https://eanews.ru/rossiya/20250423112934/uslugi-stomatologov-za-god-stali-dorozhe-i-vostrebovannee) |
| `auto` | Рост чеков в 2025; мелкий ремонт ~5,4 тыс. ₽; сети — выше | [РСБ — мелкий ремонт](http://rsb.ru/press-center/publications/2025/280525-1/); [Logistics.ru — обзор рынка](https://logistics.ru/avtomobili-i-zapchasti/avtoservisnyy-rynok-2025-avtopark-stareet-servisy-sokraschayutsya-raskhody) |
| `fitness` | Медиана цены покупки в фитнесе (абонемент/пакет) ~4,1 тыс. ₽; в калькуляторе — снижено относительно медианы, т.к. поле «записей в день» ближе к визитам/слотам | [CheckIndex](https://checkindex.ru/issledovaniya/prirost-sily/) |
| `education` | Час репетитора в РФ 2025–2026 часто **1–1,5 тыс. ₽** и выше по предмету | [Skillbox Media](https://skillbox.ru/media/education/skolko-stoit-zanyatie-s-repetitorom-i-ot-chego-zavisit-cena/); [Pomogatel](https://pomogatel.ru/articles/skolko-stoyat-uslugi-repetitora.html) |
| `vet` | Средний чек в ветклинике (вырос к **~3,2 тыс. ₽** в 1П 2025 в ряде сводок) | [myseldon / обзоры по банкам](https://myseldon.com/ru/news/index/332407769?requestId=177a1a3f-4a2f-bfeb-9cb610f6f435); [Vedomosti 2024/2025](https://vedomosti.ru/business/articles/2025/02/28/1095051-trati-rossiyan-na-lechenie-domashnih-pitomtsev-virosli) |
| `psychology` | Вилка по прайсам 2025–2026: **от ~4,5 тыс. ₽** за приём до **7–10+ тыс. ₽** у частных специалистов; в «миллионнике» — середняк | Напр. [psychiatr.clinic](https://psychiatr.clinic/psihiatrya/individualnaya-psikhoterapiya/), прайсы клиник (Empathy Center и др.) |
| `massage` | Средние по рынку цены общего массажа (Москва/МО порядка **2,3–2,5+ тыс. ₽** за формат; варианты 60/90 мин) | [spr.ru — цены](https://www.spr.ru/prices/obschiy-massazh/) |
| `nails` | Маникюр в индексах цен beauty **~1,45 тыс. ₽+** | [Refinanc / индекс услуг](https://refinanc.ru/journal/oborot-rynka-byuti-uslug-vyros-na-17-9-v-2025-godu-rost-obespechen-povysheniem-tsen/) |
| `lashes_brows`, `cosmetology` | Та же ветка beauty; инъекционная косметология в обзорах **~8+ тыс. ₽** за процедуру — для кабинета взят умеренный ориентир | [Те же beauty-источники; axdigital / новогодние индексы](https://axdigital.ru/novosti/ceny-v-salonah-krasoty-vyrosli-na-20percent-chto-eto-znachit-dlya-yunit-ekonomiki-byuti-biznesa-1775278852584/) |
| `photo`, `tattoo` | Нет единого ОФД-ряда; взяты **рыночные вилки** по прайсам студий (долгий слот, высокий чек) | — |
| `grooming` | Ближе к beauty/ветсопутке по чеку; груминг **~2–2,5 тыс. ₽** в разных городах | рядом с `vet` по трафику пет-индустрии |
| `law` | Очная/часовая консультация **5–10 тыс. ₽** в 2025 в прайсах | [обзор прайсов юрфирм](https://www.nobele.ru/price/) и аналоги |
| `accounting` | Аутсорс бухгалтерии ИП **~3–7 тыс. ₽/мес** в типовых тарифах → как «цикл клиента» | [finbisnes / 1С:БО](https://finbisnes.ru/tarify/ip-bez-rabotnikov); [msk главбух](https://www.mskglavbuh.ru/price/vedenie_ip.php) |
| `optics` | Розница: часто **5–7 тыс. ₽** «просто видеть»; премиум/линзы выше | [vc.ru — оптика](https://vc.ru/retail/2669812-tehnika-prodazh-v-optike) |
| `cleaning` | Средний чек заказа **~3,3 тыс. ₽** (банк); **~4,3 тыс. ₽** (ОФД 8 мес. 2025) | [moneytimes](https://www.moneytimes.ru/news/uborka/47874/); [ecosever / ОФД](https://www.ecosever.ru/news/55695.html) |
| `repair` | Вилки по прайсам СЦ: мелкий/средний/сложный ремонт **~2,8–6 тыс. ₽** за работы + запчасти отдельно | типовые прайсы [grbt.ru](https://grbt.ru/tseny/) и др. |

**Бенчмарки** (`noShowRate`, `loadRate`, `avgBookingTime` в `benchmarks`) по-прежнему **экспертные** для сравнения в PDF, не выгружены из одного датасета.
