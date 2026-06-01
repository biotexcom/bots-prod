# Дизайн — Фаза call-skills-rewrite (обзвон → Skills + чистые спеки)

**Дата:** 2026-06-01
**Статус:** дизайн (ожидает ревью пользователя)
**Тип:** рефакторинг документации + инфраструктура помощника (без изменения кода бота)
**Scope:** ТОЛЬКО call-bot (обзвон). potential / ad_telegram / qa / webapp — следующими фазами по этой же схеме.

---

## 1. Зачем

Помощник в табе «❓» (`qa/`) сейчас знает только Потенциальные. Цель: он должен объяснять менеджеру **весь обзвон** на 100%, оставаясь чистым (ноль кода/файлов/БД). Параллельно меняем механизм доставки знаний: с «rules» (весь текст грузится при старте) на **Skills** (progressive disclosure — при старте только описания тем, тело темы грузится по запросу). Обзвон уезжает на Skills сейчас; potential остаётся как есть и переедет следующей фазой.

Старые `docs/call/trainee/*.md` **устарели** — источник истины — КОД `call_bot/`. Дизайн начался с аудита код-vs-док (см. §2); все расхождения решены в пользу кода.

## 2. Аудит код-vs-док (выполнен; источник истины — код)

### 2.1. Спеки, описывающие НЕсуществующий код → удаляем
- **`edit-contact.md`** — описывает родной FSM-редактор полей (`handlers/edit.py`, `services/contact_editor.py`, `editing_contact/editing_field`). В коде НЕТ ничего из этого (grep пуст). Реально ✏️ = кнопка «Изменить», открывающая Mini App: `WebAppInfo(url="{webapp_url}/?contact_id={id}")`.
- **`telegram-message.md`** + **`telegram-folders.md`** — Telethon-рассылка и автопапка. `grep telethon` = 0 совпадений во всём коде. Не построено.
- **`onboarding.md`** — 3-шаговый онбординг с «Далее →»/«Понятно». `batch.py:3`: «Phase S5b: onboarding removed. on_understood handler dropped». В коде нет `OnboardingTemplates`, `next_step`, `step_*`. **Онбординга как фичи нет** — `/start` сразу строит экран.
- **`system/call-log.md`** — описывает таблицу `call_bot.call_log`, которой НЕТ (миграции 001–012, таблицы нет; нет репозитория/модели). Документ неверный (вдобавок путает HTTP-коды с Q.850). Удаляем.

### 2.2. Дубли
- `docs/call/trainee/add-contact.md` (с техникой) vs плоский `docs/call/add-contact.md` (чистый) — схлопываем в пару, manager-часть из чистого. Старый плоский знал ДВА исхода проверки номера; в коде их ТРИ (см. §4.7).

### 2.3. Мёртвый код (в manager-спеки НЕ попадает; в system — помечаем)
- `DispositionTemplates.sheets_created()`, `no_email_alert()`, `sheets_potential_icon()`, `_SHEETS_POTENTIAL_ICON` — Google Sheets удалены (S1a), методы остались, живых вызовов нет.
- `BatchListTemplates.status_icon()` — не используется (цвет кнопки задаёт `contact_button_style`).
- `disposition_mismatch` лог — в коде НЕТ (был только в планах).

### 2.4. Прочие находки (фолдим в спеки)
- **Два сообщения, не одно:** отдельное закреплённое **«якорь»**-сообщение (`☰\n📞 Обзвон\n💎 Потенциальные анкеты\n❓ Помощник` / UZ `☰\n📞 Qo'ng'iroqlar\n💎 Potensial anketalar\n❓ Yordamchi`) с инлайн-строкой вкладок `[📞][💎][❓]`, и отдельное **рабочее** сообщение (список/карточка). Вкладки живут на якоре.
- **Только +998 = primary/звонок:** `_validate_phones` (сервис) при сохранении формы → `primary_must_be_uz`; бот звонит на primary (`primary_phone`). Экран «номер свободен» в ➕ проверяет лишь формат — не-узбекский номер пройдёт его, но упадёт на сохранении формы.
- **Рекламные лиды** в списке: свежий рекл-лид (`source in AD_SOURCES`, `ad_first_called_at is None`) показывается кастом-эмодзи (id `5195402379243071510`), без номера.
- **«Q&A недоступен»** — текст только RU (баг; фиксируем в system, manager-спек отражает фактическое).
- **Phase 83 (pending):** FAIL/18, FAIL/31, FAIL/65 сейчас → `unknown_call_combo`. Это отдельная фаза 83, не входит сюда; в `system/sip-cause-codes` помечаем «видим в проде, ждёт фазы 83».

## 3. Закон документации (напоминание; правила уже в `CLAUDE.md` + `development-plan.md`)

1. Каждая manager-фича = ПАРА: `docs/call/<x>.md` (МЕНЕДЖЕР — что человек видит и делает; англ. proza + RU/UZ дословно; ноль кода) + `docs/call/system/<x>.md` (SYSTEM — файлы/БД/redis/ветки). Помощник читает ТОЛЬКО плоский уровень.
2. `system/` обязателен; всё техническое — только там.
3. **Что менеджер не видит на экране — manager-версию не пишем** (внутренний движок → только `system/`).
4. Один файл = одна фича; ≤500 строк; без вложенных под-файлов в скиле.
5. Язык: proza — английская (рабочий язык помощника-Claude); продуктовые строки бота — дословно RU + UZ.

## 4. Контент обзвона — manager-скилы (9) + их каталог деталей

Каждый плоский `docs/call/<x>.md` = самодостаточный `SKILL.md`: YAML-frontmatter (`name: call-<x>` + `description` «когда я нужен») + STRICT-RULE-баннер + чистая proza + мок-апы + RU/UZ-таблицы.

### 4.1. `obzvon-guide` (обзор; без system-двойника)
Что такое обзвон, дневной цикл девушки, два сообщения (якорь с 3 вкладками + рабочее), что делает `/start` на верхнем уровне (старое стирается, свежий список внизу чата). Аналог `potential/pipeline-guide.md`.

### 4.2. `telephony` (НОВЫЙ — как физически идёт звонок)
- В Unitalk каждая девушка = **оператор** со **своей SIP-линией**; есть логин/пароль оператора.
- Звонки идут через **софтфон** (звонилка в браузере): надо открыть её, войти в свою линию, поставить статус «В сети»/«Работаю». Иначе звонок не уходит.
- Жмёшь 📞 → бот через Unitalk `directCall` звонит **с её линии** на номер контакта → гудки в наушниках → разговор.
- SIP-ошибки и **как чинить**: 🛑 «Ваш SIP номер не работает» (линии нет/не найдена), 🛑 «Линия не в сети — выберите линию в софтфоне и поставьте статус «В сети»», «звонок потерялся» (статус не «Работаю» / софтфон не зарегистрирован).
- System-двойник: `directCall`/history API, поля `sip_line/unitalk_login/unitalk_password`, маппинг сообщений Unitalk → доменные ошибки. (Коды результата Q.850 — в `sip-cause-codes`.)

### 4.3. `batch-list` (список + `/start`)
- Заголовок RU `📋 Контакты для обзвона ({processed}/{count} обработано):` / UZ `📋 Qo'ng'iroq uchun kontaktlar ({processed}/{count} qayta ishlangan):`.
- До 10 кнопок-контактов (по 5 в ряд), нумерация 1–10; свежий рекл-лид — кастом-эмодзи без номера.
- Цвета кнопок: синий = не звонили / звонок идёт / системная ошибка (NOMONEY, BUSYOUT); зелёный = ANSWER; красный = не дозвонились (NOANSWER/BUSY/FAIL/UNKNOWN) или WRONG_PHONE.
- «обработан» = есть результат (кроме NOMONEY/BUSYOUT) ИЛИ WRONG_PHONE.
- `[🔄 Новый список]` / `[🔄 Yangi ro'yxat]` — только когда ВСЕ 10 обработаны (серверная защита `new_batch_blocked`); исчерпан — тост `✅ Нет контактов для обзвона. Все контакты обработаны!` / `✅ Qo'ng'iroq uchun kontaktlar yo'q. Barcha kontaktlar qayta ishlangan!`.
- `[➕ Добавить анкету]` / `[➕ Anketa qo'shish]` — синяя, когда задан `webapp_url`.
- Пусто: `📋 Контакты для обзвона\n\nСвободных контактов нет` / UZ + `[🔄 Обновить]` / `[🔄 Yangilash]`.
- `/start`: удаляет старые сообщения (пачками по 100) → reconcile (обзвоненным ставит «обработан», остальных assigned НЕ освобождает) → ставит свежие якорь+список внизу; для новой и вернувшейся девушки путь один.

### 4.4. `calling` (карточка + результаты)
Состояния карточки (порядок проверки): INITIAL / CALLING / CALLING+ANSWERED / DONE / DONE+disposition / ERROR (+ блок «была в архиве»).
- Шапка `📋 Карточка контакта` / `📋 Kontakt kartasi` + телефонный блок (см. `phones`) + поля (имя/город/возраст/рост/вес/дети/кесарево/кровь, каждое если задано).
- CALLING: `📞 Звонок идёт... Ожидайте ответа` / UZ; кнопка `🔄 Обновить`; если пришёл CALL_ANSWER → ещё `✏️ Изменить`.
- Результаты ПОСЛЕ звонка — таблица (state, cause):

| state | cause | RU | UZ | 📞 после | цвет | called |
|---|---|---|---|---|---|---|
| ANSWER | 16 | ✅ Дозвонилась ({sec} сек) | ✅ Javob berdi ({sec} sek) | нет | зелёный | да |
| NOANSWER | 16 | 📵 Не берёт трубку или недоступен | 📵 Telefon ko'tarmayapti yoki mavjud emas | да (после disp.) | красный | да |
| BUSY | 17 | ☎️ Занято | ☎️ Band | да (после disp.) | красный | да |
| FAIL | 41 | 💔 Звонок оборвался | 💔 Qo'ng'iroq uzildi | нет | красный | да |
| FAIL | 1 | ❌ Номер не существует или не обслуживается | ❌ Raqam mavjud emas yoki xizmat ko'rsatilmaydi | нет | красный | да |
| NOMONEY | 16 | 🛑 Деньги закончились, пополните баланс | 🛑 Pul tugadi, balansni to'ldiring | да | **синий** | **нет** |
| BUSYOUT | 16 | ⚠️ Все линии заняты, попробуйте позже | ⚠️ Barcha liniyalar band, keyinroq urinib ko'ring | да | **синий** | **нет** |
| прочее | * | ⚠️ Неизвестная ошибка, попробуйте ещё раз | ⚠️ Noma'lum xato, qaytadan urinib ko'ring | да (NOT_REACHED disp.) | красный | да |

- Ошибки ДО звонка (показываются сразу): SIP_NOT_FOUND 🛑 / SIP_BUSY 🛑 / API_DOWN ⚠️ — кнопка 📞 остаётся (можно повторить); WRONG_PHONE ⚠️ «Номер неверный, обзванивайте следующих» — только `◀️ К списку`, контакт уходит в trash (`dead_number`, `trashed_by=0`). Тексты — см. `telephony`/`sip-cause-codes`.
- ✏️ Изменить: видна когда `answered=True` И задан `webapp_url`, КРОМЕ trash-диспозиций; открывает Mini App `?contact_id={id}`.
- DONE+disposition: показывает секции `<b>Результат звонка:</b>` + `<b>Выбранный статус:</b>`; 📞 возвращается только для `not_talked/no_audio/no_answer/busy`.
- Тосты карточки — все `show_alert=False` (полоска сверху).

### 4.5. `refresh` (🔄 Обновить)
Видна только в CALLING. Исходы (тосты RU/UZ):
- <5 сек: `📞 Подождите, звонок ещё идёт` / `📞 Kuting, qo'ng'iroq davom etmoqda`.
- ещё идёт (в истории, не финал): `📞 Звонок ещё идёт` / `📞 Qo'ng'iroq hali davom etmoqda`.
- сбой телефонии: `⚠️ Ошибка на стороне телефонии, попробуйте через минуту` / `⚠️ Telefoniya xatosi, bir daqiqadan so'ng urinib ko'ring`.
- результат найден / уже записан вебхуком → карточка перерисовывается, тоста нет.
- звонок потерялся (в истории нет записей) → карточка возвращается в INITIAL, можно звонить заново.

### 4.6. `disposition` (кнопки после звонка + судьба контакта)
`◀️ К списку` скрыта, пока не выбран disposition. После ANSWER — 6 кнопок; после недозвона — 7. Судьба контакта в словах менеджера:

| Кнопка (disp.) | RU / UZ | Итог |
|---|---|---|
| 🟢 wants_program | Хочет в программу / Dasturga xohlaydi | → Потенциальные (горячая), закреплён |
| 💬 thinking | Интересно, думает / Qiziqarli, o'ylayapti | → Потенциальные (тёплая), закреплён |
| 👎 rejected | Не интересно / Qiziq emas | в мусор |
| 👨 wrong_gender | Мужчина / Erkak | в мусор |
| 🔁 not_talked | Не поговорили / Gaplashmadik | вернётся через 1 день; 📞 |
| 🔇 no_audio | Ничего не слышно / Hech narsa eshitilmaydi | вернётся через 1 день; 📞 |
| 🔔 no_answer | Гудки, не берёт / Javob bermayapti | +счётчик; через 3 дня; 📞 |
| ☎️ busy | Занято / Band | +счётчик; через 3 дня; 📞 |
| 📴 phone_off | Абонент выключен / Abonent o'chirilgan | +счётчик; через 3 дня |
| ⏳ unavailable | Абонент недоступен / Abonent mavjud emas | +счётчик; через 3 дня |
| 🔒 blocked | Номер заблокирован / Raqam bloklangan | через 30 дней |
| 🚫 not_exists | Номер не существует / Raqam mavjud emas | в мусор |
| ❌ wrong_number | Неправильно набранный номер / Noto'g'ri raqam | в мусор |

- Счётчик недозвонов 5 подряд (no_answer/busy/phone_off/unavailable) → авто-архив, возврат через 60 дней.
- Системные ошибки (NOMONEY/BUSYOUT) — без кнопок disposition, только 📞 + ◀️.
- `manually_added` (➕) — не кнопка; контакт сразу в Потенциальные, в обзвон не попадает.
- Сбой атомарной транзакции wants_program/thinking → попап (`show_alert=True`): `Что-то пошло не так, попробуйте позже. Менеджер уведомлён.` / `Nimadir xato ketdi, keyinroq urinib ko'ring. Menejerga xabar berildi.`
- «Была в архиве» блок на карточке: `🗑 Ранее была в архиве [(N раз)]` + раскрывающийся блок с датой+причиной.

### 4.7. `add-contact` (➕ проверка номера + создание)
- `[➕ Добавить анкету]` → правка рабочего сообщения: `📱 Введите номер телефона` / `📱 Telefon raqamini kiriting` + `[◀ Отмена]`. Вкладки 💎/❓ краснеют.
- Валидация формата (4 ошибки, RU/UZ), сообщение девушки + ответ-ошибка удаляются через 3 сек, prompt остаётся:
  нет `+` → `⚠️ Номер должен начинаться с +`; не цифры → `⚠️ После + только цифры`; не 10–15 цифр → `⚠️ Номер от 10 до 15 цифр`; невалиден → `⚠️ Номер не существует для этой страны` (+ UZ).
- Проверка владельца — ТРИ исхода:
  - тот же менеджер: `✅ Она уже в твоём списке` / `✅ U allaqachon sizning ro'yxatingizda` + `[◀ Отмена]`;
  - другой: `⚠️ Закреплён за {имя}` / `⚠️ {имя} ga biriktirilgan` + `[◀ Отмена]`;
  - свободен: `✅ Номер свободен` / `✅ Raqam bo'sh` + `[◀ Отмена] [➕ Создать анкету]` (открывает Mini App `?phone=998...`).
- После сохранения формы: вкладки синеют, список перерисовывается; контакт НЕ в текущем батче.
- Имя при создании: 3–100, только кириллица ИЛИ латиница (не смешано), ≤3 слов; сохраняется Title-case. Телефоны 1–5, ровно один primary, primary = узбекский (иначе при сохранении `primary_must_be_uz`).

### 4.8. `tabs` (переключение вкладок)
- `[📞][💎][❓]` на якоре: активная — зелёная, доступная — синяя, заблокированная — красная.
- 💎/❓ краснеют, когда открыта карточка контакта ИЛИ идёт добавление контакта. Нажатие красной → попап `Сначала вернитесь на список` / `Avval ro'yxatga qayting`.
- Повтор активной → `Эта вкладка уже активна` / `Bu tab allaqachon faol`.
- Синеют: ◀️ К списку, Отмена в добавлении, успешное сохранение формы, `/start`.
- Двойная защита: видимый цвет (восстанавливается при любой перерисовке) + жёсткий серверный guard (даже если цвет «слетел», переключение отклоняется).

### 4.9. `phones` (телефонный блок на карточке) ↔ system `contact-phones`
- Якорная строка `📞{+номер}{значки}`; остальные номера — с отступом без 📞; primary всегда первый.
- Значки подряд без пробелов, в порядке: `⭐` (primary, «звонит бот»; только +998) · `💬` (WhatsApp → `wa.me`, кликабельно) · `📱` (Telegram → `t.me`, кликабельно).
- Если есть Telegram-логин — отдельной строкой ниже кликабельный `@username` (и 📱, и `@username` ведут в один Telegram).
- Сам номер — обычный текст (выделить/скопировать), показывается всегда с `+` (E.164), чтобы Telegram авто-линковал «Скопировать/Добавить».
- Только узбекский (+998) может быть primary и по нему звонит бот.

## 5. Инфраструктура Skills (Вариант A — два механизма рядом)

- **potential — БЕЗ изменений:** как сегодня копируется в `.claude/rules/` (байт-в-байт). Переедет на Skills следующей фазой.
- **call — Skills:** скрипт генерит `qa-assistant/.claude/skills/call-<x>/SKILL.md` (дословная копия плоского спека) + `skills/specs-index/SKILL.md` (оглавление обзвона, авто-сборка из `name`+H1 каждого спека).
- `setup_qa_assistant.sh` переписать:
  - дженерик-список `SKILL_PROJECTS=(call)` → цикл по `docs/<proj>/*.md` → копия в `skills/<proj>-<basename>/SKILL.md` (потом potential добавляется одним словом);
  - старый блок: `docs/potential/*.md` → `.claude/rules/` (без изменений);
  - `specs-index` генерируется;
  - `CLAUDE.md` ← `docs/qa/system/assistant-claude.md` (путь без изменений);
  - `settings.json`: deny `["Edit","Write","Bash","NotebookEdit","Read"]` + allow `["Skill"]`;
  - идемпотентно (гоняется на каждом деплой-билде; wipe+rebuild как сейчас).
- `assistant-claude.md` (системный промпт помощника) переписать: покрывает Обзвон (скилы: «сначала `specs-index`, найди тему, открой нужный скил, отвечай строго по нему») + Потенциальные (rules, уже в памяти); рамки прежние (только из спеков, не выдумывать, не лазать по файлам, при неоднозначности — переспросить, RU/UZ по языку менеджера, дословные кнопки, без тех-слов); отказ на вебапп-внутрянку/деплой/код.
- **Физическая раскладка:** git = `docs/` (исходники с frontmatter) + скрипт. `qa-assistant/` в `.gitignore`, пересобирается на каждом деплое.

## 6. Драфт-лок тесты

- `tests/libs/scripts/test_setup_qa_assistant.py` — переписать:
  - СОХРАНИТЬ: `rules == docs/potential/*.md` (potential не тронут), `CLAUDE.md == assistant-claude.md`, идемпотентность, deny-list.
  - ДОБАВИТЬ: на каждый плоский `docs/call/*.md` есть `skills/call-<basename>/SKILL.md` (дословная копия); есть `skills/specs-index/SKILL.md`; `settings.allow == ["Skill"]`; ни один файл из любого `system/**` не утёк в скилы; у каждого скила одна `SKILL.md` (без вложенных под-файлов).
- `tests/libs/docs/test_docs_flat_clean.py` — уже дженерик по проектам (`call` покрыт сам, см. `_PROJECTS`); ДОБАВИТЬ лок: у каждого плоского `docs/call/*.md` валидный frontmatter (`name == call-<basename без .md>`, `description` непустой). `_KNOWN_DIRTY` (potential main-card/terminal/track-b) НЕ трогаем (чистка — отдельная фаза). Frontmatter тех-сканер не ломает (в `name`/`description` нет `_`/скобок; descriptions пишем чистой prose).
- Нормализаторский `test_setup_potential_normalizer.py` — не трогаем.

## 7. Карта файлов фазы

| Файл / папка | Действие |
|---|---|
| `docs/call/obzvon-guide.md` | NEW (manager, frontmatter) |
| `docs/call/telephony.md` + `system/telephony.md` | NEW пара |
| `docs/call/batch-list.md` + `system/batch-list.md` | NEW пара (из `trainee/batch-list` + `/start`) |
| `docs/call/calling.md` + `system/calling.md` | NEW пара (из `trainee/call`) |
| `docs/call/refresh.md` + `system/refresh.md` | NEW пара (из `trainee/call-refresh`) |
| `docs/call/disposition.md` + `system/disposition.md` | NEW пара (из `trainee/contact-funnel`) |
| `docs/call/tabs.md` + `system/tabs.md` | NEW пара (из `trainee/tab-switching`) |
| `docs/call/add-contact.md` (refresh) + `system/add-contact.md` | пара (manager из плоского, +3-й исход; техника в system) |
| `docs/call/phones.md` | NEW manager; ↔ `system/contact-phones.md` (обновить) |
| `docs/call/system/batch-distribution.md` | NEW (движок; только system, из `trainee/batch-distribution`) |
| `docs/call/system/db-schema.md` | NEW (contacts/contacts_trash/contact_phones, колонки/индексы/RPC) |
| `docs/call/system/redis-keys.md` | REWRITE (поля сессии, cleanup-list, `answered`, `active_tab`) |
| `docs/call/system/contact-phones.md` | UPDATE (FK→`trash_id`, append-only trash, индекс 011) |
| `docs/call/system/sip-cause-codes.md` | UPDATE (level WARNING для dead_number; пометка FAIL/18/31/65 → фаза 83) |
| `docs/call/system/rules.md` | UPDATE (убрать Telethon-ссылки, `reset_keep_cursor`) |
| `docs/call/system/error-reporting.md` / `i18n-mapping.md` / `log-module-tag.md` | OK (сверить, без изменений) |
| `docs/call/system/call-log.md` | DELETE (таблицы нет) |
| `docs/call/trainee/` (все 11) | DELETE после извлечения |
| `docs/call/trainee/{edit-contact,telegram-message,telegram-folders,onboarding}.md` | DELETE (фичи нет) |
| `scripts/setup_qa_assistant.sh` | REWRITE (skills для call + specs-index + allow Skill; potential→rules как было) |
| `docs/qa/system/assistant-claude.md` | REWRITE (обзвон+потенциальные, механика Skills) |
| `tests/libs/scripts/test_setup_qa_assistant.py` | REWRITE (скилы call + specs-index + allow) |
| `tests/libs/docs/test_docs_flat_clean.py` | UPDATE (+frontmatter-лок для call) |

## 8. Пре-мортем / риски

- **Регресс potential:** не трогаем его файлы и его доставку (rules) — нулевой риск. Скрипт делает оба механизма; potential-блок не меняется.
- **frontmatter и тех-сканер:** `name: call-x` (дефис, не `_`) и prose-`description` сканер не ловит; но descriptions писать чисто (без CamelCase/snake_case/скобок) — иначе `test_docs_flat_clean` покраснеет. Это и есть нужная дисциплина (описание видит менеджер при старте).
- **Коллизии имён скилов между проектами:** папка `<proj>-<basename>` снимает (`call-x` vs будущий `potential-x`). Заложено в дженерик-цикл сразу.
- **Идемпотентный деплой:** wipe+rebuild `skills/` и `rules/` при каждом прогоне; `git init` под guard `[ -d .git ]`.
- **Полнота 100%:** перепроверено по коду (онбординг удалён, якорь+рабочее, 3 исхода add-contact, call-log отсутствует, телефония/SIP, телефонный блок, узбекский-primary). На шаге Plan — повторный проход «что забыли, все ли результаты?»; финал спеков — последняя задача Execute (100% под код).
- **Не-обзвон поверхности:** доступ/деактивация (`ManagerAccessMiddleware`, libs) — общий с другими проектами, описывается позже; псевдоним — мелочь внутри add-contact.

## 9. Вне рамок (делаем позже, отдельными фазами)

- Миграция potential на Skills (следующая фаза по этой же схеме), затем ad_telegram → qa → webapp.
- Чистка 3 «грязных» potential-спеков (main-card/terminal/track-b) — отдельная фаза.
- Phase 83 (FAIL/18/31/65 + retry-карта + авто-trash) — это код бота, не сюда.
- Любые изменения кода бота. Webapp-внутрянка (`docs/webapp/`).
- Telethon-рассылка/папки и родной редактор — удалены как замысел (живут в git history).

## 10. Порядок миграции (зафиксировано владельцем)

call-bot (эта фаза) → potential → ad_telegram → qa → web-app. Каждый — по этой же схеме (frontmatter в плоских спеках, генерация `skills/<proj>-<x>/`, добавление проекта в `SKILL_PROJECTS` одной строкой, расширение `assistant-claude.md`).
