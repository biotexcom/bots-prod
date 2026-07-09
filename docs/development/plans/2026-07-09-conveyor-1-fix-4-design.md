# conveyor-1-fix-4 — seed (open findings from the fix-2a live acceptance)

Round-4 of the Конвейер-1 fixes. Source: the fix-2a **live acceptance**
(2026-07-08/09) on LAB — full evidence in
`others/acceptance/conveyor-1/runs/2026-07-08_fix-2a/` (captures.md +
captures-rubric.md), findings packet in
`others/acceptance/conveyor-1/solution-packet.md` (§fix-2a).

This is a SEED (not a finalized Design) — each item carries a plain-language
problem statement + the code/brain location + a fix candidate; the phase gets a
proper Design→Plan→Execute→Post-work later.

Foundation: `2026-07-02-conduit-0-foundation-design.md`. Prod is pre-big-bang —
NO deploy from this phase.

## Already fixed (context, not in scope)
- **F-2A-1 (HIGH) — DONE.** The board lived in Telegram's General topic but the
  code addressed it with `message_thread_id=1`, which the real Bot API rejects
  («message thread not found») — the board never bootstrapped and General Q&A was
  dead (inbound General messages arrive with `message_thread_id=None`, not 1).
  Fixed in the working tree with tests (omit thread on send + detect General by
  `is None` on receive); the `telegram-features` skill line was corrected
  (owner-authorized 2026-07-09). Confirmed against Bot API docs online.

## Open findings (this phase)

### 1. F-2A-2 (HIGH) — a lab question is delivered, but the manager sees a false "failed"
**What happens:** the manager asks the lab a question (about a girl, or a general
one). The message IS delivered to the lab. But right after, the bot shows the
manager a red banner «не удалось обработать», and a false error is logged to the
dev error-topic. The message went through; the system lied that it didn't.
**Why it matters:** the manager may resend or get confused; the error-topic gets
noise. Data is safe (message delivered), UX + trust are not.
**Root cause:** `ProducerOutcomeService.outcome()`
(`apps/potential/services/producer_outcome.py`) treats the ✅ turn as "did real
work" only for these events — SENT_TO_LAB / CONTACT_LINK_SUSPECTED /
ACTION_CANCELLED / IDENTITY_CHECK_PENDING / program change / new passport. A
`deliver_to_topic` writes none of those, so `ok=False` → the C7 seatbelt in
`libs/flows/brain_dialog.py` fires `brain_dialog_outcome_missing` + the
"could not process" banner.
**Evidence:** `bot.log.cloud` — `producer_tool_deliver_completed` (msg148/149)
immediately followed by `brain_dialog_outcome_missing` (22:50:16 / 22:50:34).
**Fix candidates:** (a) add a `deliver`/LAB_MESSAGE arm to `outcome()` so a
delivered question counts as success; OR (b) mark a deliver-confirm as
NOT subject to the DB-outcome seatbelt (a deliver is not a card-data commit —
it has no `[[FACTS]]` to cross-check). Keep the seatbelt for send/reschedule/close.

### 2. F-2A-3 (LOW) — "this Friday" resolved to Saturday (off by one day)
**What happens:** today is Thursday. The manager writes «отправь её в эту
пятницу». The confirm showed «11 июля» — that is Saturday; Friday was 10 июля.
**Why it matters:** the girl could be booked on the wrong day. Small, but dates
must be exact.
**Root cause:** brain relative-date resolution (`8-producer.md` "Resolve relative
dates against TODAY"). TODAY is passed correctly in the prompt («TODAY: 2026-07-09»).
**Fix candidate:** tighten the brain rule / add a worked example for named
weekdays («this Friday» = the nearest upcoming Friday, not +1). Verify the model
computes the weekday from TODAY rather than guessing.

### 3. F-2A-4 (LOW) — a non-ultrasound VIDEO is labelled "could not read" instead of "not an ultrasound"
**What happens:** a video that is NOT an ultrasound is sent to the lab. The right
reply is «⚠️ Bu UZI videosi emas» (not an ultrasound). The bot showed «⚠️ O'qib
bo'lmadi» (could not read). The file is correctly not slotted and the panel is
untouched — so the outcome is right, only the label is wrong.
**Why it matters:** the operator reads "could not read" and resends the same
video thinking it's a quality issue, when the real problem is it's not an ultrasound.
**Root cause:** lab-operator brain maps a "video, but not an ultrasound" to the
unreadable outcome instead of setting the dedicated `NOT_AN_ULTRASOUND` verdict
(the template exists — `templates.py` `_STATUS_LINES`).
**Evidence:** `scratchpad/O3.out` — not-uzi video → `outcome=unreadable`,
`doc_type=other`.
**Fix candidate:** teach the brain to distinguish «video, but not an ultrasound»
(→ `NOT_AN_ULTRASOUND`) from «form/video I genuinely could not read»
(→ `unreadable`). Rule in `ai/surfaces/lab-operator/CLAUDE.md` (video section).

### 4. F-2A-5 (LOW, cosmetic) — Cyrillic leaks into the Uzbek per-file line in the lab group
**What happens:** under each file, the bot writes a short "what I saw" line in
Uzbek (rule: 100% Latin). Cyrillic sometimes leaks: «УЗИ» (should be «UZI»), the
patient's name as-printed («Рахмонова Озода»), units («мМЕ/л», «п/зр»). Only the
lab per-file line is affected; the manager-facing text is clean.
**Why it matters:** breaks the "Uzbek = 100% Latin" rule for the lab surface.
Pure cosmetics — nothing breaks.
**Root cause:** lab-operator brain (`seen_description`) doesn't transliterate
abbreviations / as-printed names & units.
**Evidence:** DB retro-scan of `lab_sends.snapshot->trail` (send 11/15).
**Fix candidate:** strengthen the Latin rule — «УЗИ→UZI», transliterate the
patient name and units (or explicitly allow as-printed units but never Cyrillic
abbreviations / names).

---

# Добавлено: находки живой приёмки fix-2b + fix-3 (2026-07-09)

Вторая приёмка (fix-2b «роутинг зрения/анти-фрод/Sonnet» + fix-3 «возраст-блоки/
идентичность/паспорт/непрочитанные/мёртвый топик»). ~21 прогон, все фичи обоих
фиксов подтверждены рабочими. Полные доказательства:
`others/acceptance/conveyor-1/runs/2026-07-09_fix-2b-3/` (test-plan · captures ·
captures-rubric · artifacts со скриптами и логами) + `solution-packet.md`.
6 находок ниже. **Решения владельца по каждой уже проставлены (2026-07-09).**

### 5. F-fix2b-live-1 (ВЫСОКИЙ) — запасной «глаз» зрения не работает при падении Gemini
**Что происходит:** у бота два глаза для чтения бланков — Gemini (основной) и
Claude (запасной, включается только если Gemini недоступен). Я сломал Gemini
(несуществующий проект) и уронил СВЕЖИЙ ЧИТАЕМЫЙ бланк — Claude-запасной упёрся в
`error_max_turns` и выдал ЛОЖНОЕ «нечитаемо, пришлите чётче».
**Почему важно:** весь смысл двух глаз (fix-2b) — чтобы при сбое Gemini
лаборатория продолжала читать файлы. Сейчас запасной глаз НЕ читает: в реальный
Gemini-даунтайм ВСЕ бланки будут ложно отбиты, оператор замучается просить
переснимать годные документы, приёмка анализов встанет.
**Корень (найден точно):** картинка Claude'у НЕ отдаётся напрямую. В
`libs/vision/claude_reader.py::_run` промпт = «файл лежит на диске тут: <путь>»,
и мозг обязан САМ открыть его инструментом Read. А лимит ходов = **3** (дефолт
`ClaudeProcessManager`, vision его не переопределяет в `libs/providers/vision.py`).
На 3 хода надо: открыть файл (Read) → осмыслить → ответить — не укладывается →
`error_max_turns`. Путь никогда не срабатывал в норме (Claude — только фолбэк),
поэтому не замечали.
**Доказательство:** `artifacts/5-claude-fallback-clean.txt` — `vision_gemini_api_error
403` → `vision_fallback` → `vision_claude_started` → `claude_process_stream_error
error=error_max_turns` → outcome=`unreadable`.
**РЕШЕНО (owner 2026-07-09) — фикс в ДВА шага:**
- **(а) СРАЗУ — поднять лимит ходов** для vision-поверхности document-reader (с 3
  на запас ~10) в `libs/providers/vision.py` (передать `max_turns` в
  `ClaudeProcessManager`). Одна строка, закрывает высокую дыру немедленно.
- **(б) СЛЕДОМ — отдавать картинку НАПРЯМУЮ** (как Gemini), без агентного Read:
  изображение в первое сообщение → чтение в один ход → убирает весь класс
  «агентный цикл упёрся в лимит», быстрее и дешевле. Больший объём — свой прогон.
- **(в) ПРОВЕРКА обязательна:** сломать Gemini (лаунчер `run_dev_brokengem.sh` +
  растровый бланк уже в `artifacts/`) → убедиться, что Claude РЕАЛЬНО прочитал
  годный бланк, а не «нечитаемо».

### 6. F-fix3-live-1 (СРЕДНИЙ) — кнопка «В обзвон» красная, но по клику работает (нет попапа)
**Что происходит:** на карточке девушки >40 (жёсткий стоп) кнопка «↩️ В обзвон»
покрашена КРАСНОЙ (как заблокированная), но по клику попапа НЕТ — она открывает
возврат в обзвон. Цвет говорит «нельзя», а кнопка работает.
**Корень:** `apps/potential/features/potential_pipeline/handlers/card.py` —
`_blocking_popup` на `CardMode.AGE_STOP` ловит набор `_TRACK_ACTIONS | {TRANSFER}`,
но `CardAction.RETURN_TO_QUEUE` в него НЕ входит → падает в свой хендлер, который
проверяет всё, кроме age_stop. Клавиатура красит кнопку (спека §5A), а гвард не
подключён.
**РЕШЕНО (owner 2026-07-09) — вариант А: блокировать.** Добавить
`RETURN_TO_QUEUE` в набор `_blocking_popup` на AGE_STOP → красная даёт попап 🔴,
flow возврата не открывается. Живыми (синими) остаются только ◀ К списку / 🗑 В
архив / ✏️ Изменить. **+ Drift-lock (важнее самого фикса):** тест «на AGE_STOP
набор ПОКРАШЕННЫХ danger-кнопок == набор POPUP-гварда» — чтобы впредь ни одна
красная кнопка не могла оказаться без попапа (ловит весь класс таких багов).

### 7. K-1 (СРЕДНИЙ) — история переносов теряет смысл для мозга
**Что происходит:** когда врача переносят на другую дату или приходят месячные,
в истории, которую читает мозг-продюсер, это записывается как «action rescheduled
to **?**» и «action completed» — без того, ЧТО перенесли и НА КОГДА. Мозг из такой
строки не восстановит, что произошло → работает вслепую по этим событиям.
**Корень:** `apps/potential/services/advisor_context.py` — словари `_DATE_KEYS`/
`_KIND_EN`. Писатели `analysis_service.py:429` (перенос врача) и `period_service.py:78`
(приход периода) кладут payload БЕЗ `kind` и с датой в ключе (`new_scheduled_date`/
`period_date`), которого нет в `_DATE_KEYS` → рендерер даёт `?` и родовое «action …».
**Доказательство:** `artifacts/0.8-k-render.txt` (реальные payload'ы писателей).
**РЕШЕНО (owner 2026-07-09) — правим.** Вариант на Design: (а) рендерер добирает
kind/дату по цепочке `previous_event_id` (как фолды), ИЛИ (б) писатели кладут
`kind` + канонический date-ключ. Плюс drift-lock: «каждый писатель-payload
рендерится в HISTORY без `?`/generic».

### 8. S-1 (СРЕДНИЙ) — даты в истории считаются по Гринвичу, не по Ташкенту
**Что происходит:** событие, записанное ночью (напр. 02:30 по Ташкенту), в истории
мозга получает ВЧЕРАШНЮЮ дату. Мозг может назвать менеджеру не тот день «когда
пришла/сдала».
**Корень:** `advisor_context.py:215` — `ev.created_at.date()` БЕЗ перевода в
Ташкент. Рядом, в паспорт-строке (`:259`), перевод в TASHKENT УЖЕ есть — паттерн
известен, просто не применён к строкам событий.
**Доказательство:** `artifacts/0.8-k-render.txt` (событие 21:30 UTC = 02:30
Ташкента → строка датирована вчера).
**РЕШЕНО (owner 2026-07-09) — правим.** `ev.created_at.astimezone(TASHKENT).date()`
(см. `.claude/rules/timezone.md` — бизнес-день Ташкент). Одна строка + тест на
ночное событие.

### 9. K-2 / «два источника DOB» (НИЗКИЙ) — возраст берётся из двух таблиц
**Что происходит:** паспортная дата рождения живёт в базе в ДВУХ местах —
`contacts.date_of_birth` (смотрит карточка) и `contact_passports.dob` (смотрят
возрастные ремни при отправке). Пока паспорт сохранён с нормальной датой — обе
согласны. НО если прислали новый паспорт с НЕЧИТАЕМОЙ датой: в таблицу паспортов
ложится пустая дата, а поле контакта держит старую (не стирается). Тогда карточка
(старая дата, >40) красит стоп, а ремень (пустая дата → падает на анкету, ≤40)
может ПРОПУСТИТЬ отправку.
**Почему почти теория:** мозг при нечитаемой дате паспорта ПРОСИТ ПЕРЕСНЯТЬ, а не
сохраняет — то есть пустая дата до базы практически не доходит. Живьём не
воспроизвелось. **Владелец подтвердил логику: паспорт — источник правды по
возрасту, когда он есть; нечитаемый паспорт не принимаем.**
**Корень:** `card_service.py:65` (из `contacts.date_of_birth`) vs
`mcp_producer_tools.py:405,761` (из `contact_passports.dob`); сохранение с
`dob=None` разрешено в `passport_service.py` (`COALESCE` не стирает контакт).
**РЕШЕНО (owner 2026-07-09) — низкий приоритет, поставить РЕМЕНЬ:** запретить в
коде сохранять паспорт с пустой датой (`link_by_passport` отказывает → мозг
вынужден просить переснять). Это ровно «нечитаемый паспорт не принимаем», прибитое
гвоздём в коде — тогда паспортный возраст гарантированно один во всех таблицах.

### 10. Две текстовые правки попапов (owner 2026-07-09)
Чистые правки шаблонов `apps/potential/features/potential_pipeline/templates/main_card.py`:
- **`popup_age_stop` (:154)** — УБРАТЬ второе предложение «Проверьте данные кнопкой
  ✏️ или отправьте в архив». Оставить: RU «🔴 По паспорту ей {age} — программы
  доступны до 40.» / UZ «🔴 Pasport bo'yicha u {age} yoshda — dasturlar 40 yoshgacha.»
- **`popup_dif_blocked_donor` (:169)** — УБРАТЬ «— программа «донор»». Оставить:
  RU «⚠️ Донорам ДИФ не колется» / UZ (латиница, напр. «⚠️ Donorlarga DIF qilinmaydi»).

## Priority (обновлён 2026-07-09)
- **ВЫСОКИЙ:** #5 (фолбэк зрения сломан — disaster-recovery всей лаборатории) ·
  #1 F-2A-2 (ложный баннер на доставке).
- **СРЕДНИЙ:** #6 (В обзвон + drift-lock) · #7 (история переносов) · #8 (даты по Ташкенту).
- **НИЗКИЙ:** #9 (ремень «паспорт без даты») · #2 F-2A-3 (дата «эта пятница») ·
  #3 F-2A-4 (не-УЗИ ярлык) · #4 F-2A-5 (кириллица) · #10 (два текста попапов).
Владелец фиксирует финальный scope + порядок на Design этой фазы.
