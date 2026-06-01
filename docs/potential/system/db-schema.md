> ⚠️ **OUTDATED — pending S14–S18 rewrite (session 2026-05-04).**
>
> This spec describes pre-S14 behavior and is **NOT a source of truth for the upcoming card/list/flow overhaul**. The authoritative design lives in:
> - `docs/plans/2026-05-02-phase-s14-design.md` §7.7 — 16 правил (header, track-lines, icons, finalization paths, sub-card layout)
> - `docs/plans/2026-05-02-phase-s15-design.md` — donor verdict (sur+donor program, 2-й врач)
> - `docs/plans/2026-05-04-phase-s16-design.md` — ДИФ + Финал (Track D)
> - `docs/plans/2026-05-04-phase-s17-design.md` — preconfirm UX (архив + обзвон)
> - `docs/plans/2026-05-04-phase-s18-design.md` — list view overhaul
> - `.claude/rules/development-plan.md` Phase entries — high-level pointers + 22 numbered rules
>
> This file is updated AFTER each phase implementation per `.claude/rules/development-plan.md §1.1`. Until then — read the design docs, not this file.

---

# Схема БД для воронки "Потенциальные"

Единый справочник таблиц, полей и структур событий которые использует воронка. При реализации — этот файл первоисточник; JSON-примеры в флоу-файлах описывают payload'ы, а колоночная схема живёт здесь.

---

## Таблица `contacts` (существующая)

Хранит контакт/девушку. Поля используемые воронкой Потенциальных:

| Поле | Тип | Когда используется |
|---|---|---|
| `id` | `bigint` | PK — ссылается отовсюду |
| `name` | `text` | Верхний блок карточки |
| `city` | `City` enum | Верхний блок карточки |
| `age` | `int` | Верхний блок + авто-критерии архива |
| `height`, `weight` | `int` | BMI на лету |
| `children_count` | `int` | Верхний блок + авто-критерии архива |
| `cesarean_count` | `int` | Верхний блок + авто-критерии архива |
| `blood_type` | `BloodType` enum | Верхний блок |
| `status` | `ContactStatus` enum | Роль контакта (`new`/`hot`/`warm`/`in_program`/`archived`). Выставляется ботом при переходах |
| `assigned_to` | `bigint` nullable | `telegram_id` текущего менеджера; `NULL` когда девушка в архиве/обзвоне |
| `available_from` | `date` nullable | Дата когда обзвонщица может снова позвонить (для `contact_returned_to_queue`) |
| `program_type` | `text` nullable | Phase S15a: `'surrogate'` / `'surrogate_donor'` / `NULL`. Set-once на первом клике `[🧪 Анализы]` (после анкеты + age-check ≤ 31 для donor). Никогда не апдейтится — рендер effective-program вычисляется из событий через `effective_program(events)`. CHECK constraint + partial index `idx_contacts_program_type WHERE program_type IS NOT NULL`. Set-once enforcement в drift-lock `DL-S15-2`. **Phase S15b set-once contract:** writes go through SQL function `call_bot.set_program_type(p_contact_id bigint, p_program_type text) RETURNS boolean` (migration `005_set_program_type_function.sql`). The function does `UPDATE … WHERE id = p_contact_id AND program_type IS NULL` — a second call with a different value is a no-op (returns `false`). Python production code calls only `SELECT call_bot.set_program_type(...)`; no `SET program_type = …` literal exists in `.py` files (drift-locked by `tests/potential/drift_locks/test_dl_s15_2_program_type_immutable.py`). |
| `created_at`, `updated_at` | `timestamptz` | Стандартные метки |

**Phase S1b architectural decision:** колонки `in_program_at` / `archived_at` / `rejected_at` **НЕ ДОБАВЛЕНЫ**. Все finalization-timestamps вычисляются из `candidate_events` через `compute_finality` / `compute_card_mode`. Только `pipeline_added_at` денормализован (для быстрого list-sort без JOIN). Если в будущем понадобится partial-index на rejected/archived (для S7 filter counts), добавить выделенным миграционным шагом с явным rationale.

**Правила жизненного цикла:**

1. **`status`** меняется только через события пайплайна:
   - `new` → `hot`/`warm` (при попадании в Потенциальные, статус берётся с disposition)
   - `hot`/`warm` → `in_program` (событие `contact_joined_program`)
   - `hot`/`warm` → `archived` (событие `contact_archived` + `move_to_trash`)
   - `in_program`/`archived` → не возвращаются обратно (finality)
   - Возврат в обзвон не меняет `status` — только обнуляет `assigned_to` и ставит `available_from`

   **Попадание в Потенциальные — 3 живых входа (одна транзакция, всё-или-ничего):**
   - `🟢 Хочет в программу` после звонка → `hot`
   - `💬 Думает` после звонка → `warm`
   - `➕ Добавить анкету` через Mini App → создаётся сразу как `hot` (минуя `new`, минуя обзвон-очередь)

   Каждый вход в ОДНОЙ транзакции: выставляет `status`, пишет событие `added_to_pipeline`
   (payload ниже) и проставляет `pipeline_added_at = now()`. Маркер и событие всегда
   пишутся вместе — `hot`/`warm` без `pipeline_added_at` невозможен. Список Потенциальных
   фильтрует по `status IN ('hot','warm') AND pipeline_added_at IS NOT NULL`, поэтому
   контакт появляется в списке сразу после нажатия и остаётся там.

2. **`assigned_to`** очищается при `contact_returned_to_queue` / `contact_archived`. Проставляется когда trainee берёт контакт в работу.

3. **`available_from`** — только при возврате в обзвон (= `now() + 30 дней`). Проверяется обзвонщицами при фетче батча (`WHERE available_from IS NULL OR available_from <= now()`).

4. **`in_program_at` / `archived_at` / `rejected_at`** — ставятся один раз при соответствующем событии, не меняются.

---

## Таблица `candidate_events` (новая — для воронки)

Append-only лог всех действий с девушкой в воронке. Ничего не удаляется, ничего не обновляется — только вставки. См. `history.md` для бизнес-логики.

| Поле | Тип | Описание |
|---|---|---|
| `id` | `bigserial` | PK |
| `contact_id` | `bigint` | FK → `contacts(id)` |
| `event_type` | `text` | Тип события (см. список ниже) |
| `payload` | `jsonb` | Данные события (поля зависят от типа) |
| `created_at` | `timestamptz` | Когда событие произошло |
| `created_by` | `bigint` | `telegram_id` trainee/менеджера который сделал действие |

**Индексы:**

```sql
-- Поиск всех событий по контакту (для рендера главной + [📜 История])
CREATE INDEX idx_candidate_events_contact_created
  ON candidate_events (contact_id, created_at DESC);

-- Поиск по типу события (для аналитики)
CREATE INDEX idx_candidate_events_type_created
  ON candidate_events (event_type, created_at DESC);

-- Поиск по reason_code (для аналитики причин)
CREATE INDEX idx_candidate_events_reason_code
  ON candidate_events (event_type, (payload->>'reason_code'));

-- Поиск по created_by (аналитика на trainee)
CREATE INDEX idx_candidate_events_created_by
  ON candidate_events (created_by, created_at DESC);

-- Phase S16a: dedup for Track D terminal events (double-tap protection)
CREATE UNIQUE INDEX idx_unique_dif_injected
  ON candidate_events (contact_id) WHERE event_type = 'dif_injected';
CREATE UNIQUE INDEX idx_unique_flown
  ON candidate_events (contact_id) WHERE event_type = 'flown';
```

---

## Типы событий (`event_type`)

Все 18 типов событий в системе (12 original + 6 Track D from Phase S16a). Для каждого — какие поля payload обязательны.

### Общее правило для текстовых причин (двуязычность)

Все события, которые содержат **свободный текст trainee** (`action_cancelled`, `action_extended` с описанием, `analysis_result` с doctor_note, `contact_rejected`, `contact_archived`, `contact_returned_to_queue`, `contact_not_joined_program`, `action_scheduled` с kind=treatment/other), хранят этот текст сразу в **двух языковых версиях**:

```json
{
  "reason_ru": "бесплодие, 2 недели антибиотиков",
  "reason_uz": "bepushtlik, 2 hafta antibiotik kursi",
  "original_lang": "ru" | "uz",        // что ввела trainee
  "normalized_by_llm": true | false
}
```

**Как это работает:** при сохранении LLM (Gemini Flash-Lite structured output) **одним вызовом** возвращает обе версии. Записываем обе в payload события. При рендере trainee с `ru` интерфейсом видит `reason_ru`, с `uz` интерфейсом — `reason_uz`. Никакого lazy-перевода, без таблицы переводов. Архитектурные детали — `architecture.md` §3.12.

**Примеры ниже** (см. секции отдельных event_type) используют **старые имена** `reason` + `lang` для исторической совместимости с обсуждениями, но в **реальных миграциях и коде** — `reason_ru` + `reason_uz` + `original_lang`. При актуализации db-schema поменять все примеры.

**Для позитивных исходов без текста** (`action_completed(period_started/coke_course_finished/done)`, `contact_joined_program`) — поля `reason_ru/uz` не используются.

### 1. `added_to_pipeline`

Девушка попала в воронку.

```json
{
  "disposition": "wants_program" | "thinking" | "manually_added",
  "previous_queue_return_event_id": 55  // nullable — если это повторный цикл после возврата в обзвон
}
```

### 2. `action_scheduled`

Назначено действие (одно из 5 видов).

```json
{
  "kind": "analysis" | "treatment" | "period_waiting" | "coke_course" | "other",
  "appointment_date": "2026-04-22",  // для kind=analysis
  "end_date": "2026-05-02",           // для kind=treatment/other
  "expected_date": "2026-04-25",      // для kind=period_waiting
  "start_date": "2026-04-25",         // для kind=coke_course
  "description": "бесплодие, 2 недели антибиотиков",  // для kind=treatment/other
  "lang": "ru",                       // для kind=treatment/other (есть текст)
  "normalized_by_llm": true,          // для kind=treatment/other
  "is_retake": true,                  // для kind=analysis при пересдаче
  "previous_treatment_event_id": 12   // для kind=analysis если is_retake=true
}
```

### 3. `action_extended`

Перенос даты или продление курса.

```json
{
  "previous_event_id": 7,
  "new_appointment_date": "2026-04-22",  // для kind=analysis
  "new_end_date": "2026-05-15",          // для kind=treatment/other
  "new_expected_date": "2026-04-28",     // для kind=period_waiting
  "added_description": "+ ещё неделя",   // для kind=treatment (продление с текстом)
  "lang": "ru",                          // если есть added_description
  "normalized_by_llm": true              // если есть added_description
}
```

### 4. `action_completed`

Действие закрылось **успешно**.

```json
{
  "previous_event_id": 9,
  "reason_code": "period_started" | "coke_course_finished" | "done"
}
```

- `period_started` — месячные пришли (trainee нажала `[💊 Пьёт коки]`)
- `coke_course_finished` — коки курс пройден (`[✅ Закончила курс]`)
- `done` — "Другое" готово (`[🟢 Готово]`)

### 5. `action_cancelled`

Действие закрылось **негативно** (отмена / провал).

```json
{
  "previous_event_id": 5,
  "reason_code": "no_show" | "not_treated" | "stopped_coke" | "period_cancelled" | "other_cancelled",
  "reason": "не отвечает уже неделю",
  "lang": "ru",
  "normalized_by_llm": true
}
```

### 6. `analysis_submitted`

Trainee нажала `[🟢 Пришла]` — анализы сданы, ждём результат.

```json
{
  "previous_event_id": 5,
  "submitted_at": "2026-04-18"
}
```

### 7. `analysis_result`

Получен результат анализов от врача.

```json
{
  "previous_event_id": 10,
  "verdict": "ok" | "treatment_needed" | "rejected",
  "doctor_note": "гонорея, 2 недели антибиотиков",  // для treatment_needed и rejected
  "lang": "ru",                                       // если есть doctor_note
  "normalized_by_llm": true                           // если есть doctor_note
}
```

Поле `verdict` (а не `reason_code`) — семантически точнее для медицинского вердикта. Только `verdict=ok` закрывает трек Б успехом. `treatment_needed` → следом `action_scheduled(kind=treatment)`. `rejected` → следом `contact_rejected`.

### 7a. `analysis_donor_result` (Phase S15a)

Вердикт второго врача (донор-специалиста) для контактов с `program_type='surrogate_donor'`. Может появиться ТОЛЬКО после `analysis_result(verdict='ok')` от первого врача в текущем цикле — `previous_event_id` обязан указывать на событие `analysis_result(verdict='ok')` (drift-lock `DL-S15-1`).

```json
{
  "previous_event_id": 42,
  "verdict": "ok" | "rejected",
  "donor_expected_at": "2026-05-22",
  "short_ru": "Низкий АМГ",                           // только для rejected
  "short_uz": "Past AMG",                              // только для rejected
  "full_ru": "АМГ ниже нормы для донорства",           // только для rejected
  "full_uz": "AMG donorlik uchun normadan past",       // только для rejected
  "original_lang": "ru",                               // только для rejected
  "normalized_by_llm": true                            // только для rejected
}
```

`verdict=ok` → CLOSED_SUCCESS substage `doctor_2nd` (полный sur+donor путь). `verdict=rejected` → CLOSED_SUCCESS substage `doctor_2nd` с downgrade на effective-program=`surrogate` (см. `analyses-flow.md` §«Two-doctor verdict state machine»). `program_type` контакта не меняется — downgrade вычисляется из последнего `analysis_donor_result.payload.verdict`.

### 8. `contact_rejected`

Врач отказал — девушка получает состояние "🔴 Не подходит".

```json
{
  "reason_code": "doctor_reject",
  "reason": "бесплодие 2 степени",
  "lang": "ru",
  "normalized_by_llm": true
}
```

Параллельно: `UPDATE contacts SET rejected_at = now()`.

### 9. `contact_archived`

Девушка уходит в архив (`contacts_trash`).

```json
{
  "reason_code": "doctor_reject_reused" | "auto_criteria" | "manager_custom",
  "reason": "бесплодие 2 степени",
  "criteria_matched": ["age_out_of_range", "cesarean_too_many", "no_children"],  // только для auto_criteria
  "lang": "ru",                // для manager_custom (если есть свой текст)
  "normalized_by_llm": true    // для manager_custom
}
```

Параллельно: `UPDATE contacts SET status='archived'` + RPC `move_to_trash(contact_id, trash_reason='archived_by_manager')` (колонки `archived_at` нет — finalization-timestamps выводятся из `candidate_events`, см. §«Phase S1b»).

### 10. `contact_returned_to_queue`

Девушка возвращена в обзвон.

```json
{
  "reason_code": "history_last" | "manager_custom",
  "reason": "побочки, тошнота",
  "previous_event_id": 9,       // для history_last — ссылка на событие-источник причины
  "lang": "ru",                  // для manager_custom
  "normalized_by_llm": true,     // для manager_custom
  "available_from": "2026-05-21"
}
```

Параллельно: `UPDATE contacts SET status = <HOT или WARM по первому added_to_pipeline>, assigned_to=NULL, available_from=today+30`.

### 11. `contact_joined_program`

Девушка попала в программу (финальный успех).

```json
{
  "reason_code": "joined",
  "previous_coke_event_id": 30,      // ссылка на action_completed coke_course_finished
  "previous_analysis_event_id": 25   // ссылка на analysis_result verdict=ok
}
```

Параллельно: `UPDATE contacts SET status='in_program', in_program_at=now()`.

### 12. `contact_not_joined_program`

Девушка не попала в программу (финальный провал, но не архив).

```json
{
  "reason_code": "not_joined",
  "reason": "муж запретил в последний момент",
  "lang": "ru",
  "normalized_by_llm": true
}
```

`contact.status` **не меняется** (остаётся HOT/WARM). Состояние определяется по последнему `contact_not_joined_program` событию.

### 13–18. Track D events (Phase S16a)

Six new event types for the DIF injection + Flight state machine:

**13. `dif_injected`** — DIF injection done (сурмама-only path).
```json
{"date": "2026-05-06"}
```
Side effects: auto `action_cancelled(reason_code=stopped_coke)` if coke is active.
Partial unique index `idx_unique_dif_injected ON (contact_id) WHERE event_type='dif_injected'`.

**14. `dif_skipped`** — DIF not done (negative, contact stays in pipeline as 💤).
```json
{
  "short_ru": "передумала", "short_uz": "fikrdan qaytdi",
  "full_ru": "боится побочных эффектов", "full_uz": "yon ta'sirlardan qo'rqadi",
  "original_lang": "ru", "normalized_by_llm": true
}
```

**15. `dif_rescheduled`** — DIF planned/rescheduled date.
```json
{
  "new_date": "2026-05-15",
  "short_ru": "ждём анализы",       // optional (only with LLM clarification)
  "short_uz": "tahlillar kutamiz",
  "full_ru": "врач попросил пересдать",
  "full_uz": "shifokor qayta topshirishni so'radi"
}
```

**16. `flown`** — Girl flew to Kyiv (finalization → `status='in_program'`).
```json
{"date": "2026-05-20"}
```
Side effects: auto `action_cancelled(reason_code=stopped_coke)` if coke active + `UPDATE contacts SET status='in_program'`.
Partial unique index `idx_unique_flown ON (contact_id) WHERE event_type='flown'`.
Finality: `compute_finality` maps `FLOWN → FinalStatus.JOINED`.

**17. `not_flown`** — Flight didn't happen (negative, contact stays in pipeline as 💤).
```json
{
  "short_ru": "отменили", "short_uz": "bekor qilindi",
  "full_ru": "проблемы с документами", "full_uz": "hujjatlar bilan muammo",
  "original_lang": "ru", "normalized_by_llm": true
}
```

**18. `flight_rescheduled`** — Flight planned/rescheduled date.
```json
{
  "new_date": "2026-05-25",
  "short_ru": "перенос рейса",       // optional (only with LLM clarification)
  "short_uz": "reys ko'chirildi",
  "full_ru": "билеты дорогие",
  "full_uz": "chiptalar qimmat"
}
```

**Fold:** `compute_track_d(events)` returns `DifTrackState` with DIF phase (`rescheduled`/`injected`/`skipped`) and Flight phase (`rescheduled`/`not_flown`). Last-event-wins for each sub-phase.

**Service:** `DifService` — 4 simple writes (`mark_dif_skipped`, `reschedule_dif`, `mark_not_flown`, `reschedule_flight`) + 2 transactional writes (`mark_dif_injected`, `mark_flown` — both with optional auto coke_stopped).

### Track D render layer (Phase S16b)

**Track-line Y-format catalog (main card body):**
| State | Format |
|---|---|
| `dif_rescheduled` (no LLM) | `💉 <b>ДИФ</b> {date}` |
| `dif_rescheduled` (with LLM) | `💉 <b>ДИФ</b> {date}` + `«short»` + `<blockquote>` |
| `dif_injected` | `✅ <b>ДИФ</b> {date}` |
| `dif_skipped` | `❌ <b>ДИФ</b> {date}` + `«short»` + `<blockquote>` |
| `flight_rescheduled` (no LLM) | `✈️ <b>Улёт</b> {date}` |
| `flight_rescheduled` (with LLM) | `✈️ <b>Улёт</b> {date}` + `«short»` + `<blockquote>` |
| `flight_not_flown` | `❌ <b>Улёт</b> {date}` + `«short»` + `<blockquote>` |
| `flown` | contact disappears (`status='in_program'`) — no track-line |

Both DIF + Flight sub-track lines can appear simultaneously (e.g. DIF injected + Flight rescheduled).

**Sub-card layouts:**
- **sub_dif** (sur only): `[🟢 Уколола]` `[📅 Перенести]` `[❌ Не уколола]` `[◀ Назад]`
- **sub_final_new** (both paths): `[🟢 Улетела]` `[📅 Перенести]` `[❌ Не улетела]` `[◀ Назад]`

**CallbackData:** `TrackDSub` (prefix `trkd`) with 8 actions: `dif_ok`, `dif_skip`, `dif_resc`, `dif_back`, `fly_ok`, `fly_skip`, `fly_resc`, `fly_back`. Max packed length: 33 bytes.

**Keyboard toggle:** `[💉 ДИФ]` (surrogate-only, before `dif_injected`) vs `[🎉 Финал]` (after injection OR surrogate+donor path). ДИФ and Финал NEVER coexist.

**List view:** flight sub-track takes priority over DIF sub-track. Idle line includes Track D closed states (`💉` for dif injected/skipped, `✈️` for not_flown).

---

## Таблица `contacts_trash` (существующая)

Существующая таблица архива. При архивации через `[🗑 В архив]` бот вызывает RPC `move_to_trash(contact_id, trash_reason="archived_by_manager")` — RPC копирует запись из `contacts` в `contacts_trash` (и телефоны аналогично `contact_phones_trash`).

**Структура ключа (миграция 012):** у `contacts_trash` суррогатный первичный ключ `trash_id` (`bigint identity`). Колонка `id` хранит **исходный номер контакта** и **больше не уникальна** — один контакт может иметь несколько строк-архиваций (append-only журнал; аналитика группируется по номеру + дате + причине). `contact_phones_trash.contact_trash_id` теперь ссылается на `trash_id`. Rationale: до 012 повторная архивация контакта, чей номер уже лежал в корзине, падала с PK-коллизией (кнопки «в корзину» молчали) — суррогатный ключ убирает краш.

**Воронка Потенциальных не меняет логику архивации** — использует существующий RPC `move_to_trash`.

---

## Таблица `analytics_translations` (новая — для LLM-переводов)

Кэш переводов свободных текстов для аналитики. См. `potential-pipeline.md` → "Язык свободных текстов".

| Поле | Тип | Описание |
|---|---|---|
| `event_id` | `bigint` | FK → `candidate_events(id)` |
| `source_lang` | `text` | `"ru"` / `"uz"` |
| `target_lang` | `text` | Язык перевода (обычно `"ru"` для отчётов) |
| `source_text` | `text` | Оригинал из `payload->>'reason'` |
| `translated_text` | `text` | Перевод через LLM |
| `created_at` | `timestamptz` | Timestamp кэша |

**Unique constraint:** `(event_id, target_lang)` — одно событие не переводится дважды в один язык.

---

## Правила append-only

- **Ничего не обновляется** в `candidate_events` — новое состояние = новое событие с ссылкой `previous_event_id`
- **Ничего не удаляется** — даже если trainee "отменила" действие, это тоже event в логе
- **Порядок важен** — `created_at DESC` для последних событий, `created_at ASC` для полной истории
- **Цепочки через `previous_event_id`** — следующее событие трека ссылается на предыдущее (для построения цепочек лечение → пересдача → лечение и т.д.)

---

## Детали реализации (не бизнес-логика)

Следующие вещи **не описаны в бизнес-спеке**, это решения этапа имплементации:

- **Лимит длины `reason`** — рекомендация: max 500 символов на уровне БД (VARCHAR), с проверкой в FSM на 300 символов (чтобы LLM комфортно обрабатывал)
- **Валидация дат в календаре** — бот запрещает выбрать даты > +1 год вперёд или > -1 год назад (защита от опечаток); даты в прошлом разрешены только для `analysis_submitted` / `action_completed` / `start_date` коки (trainee может отмечать факт задним числом)
- **Обработка ошибок LLM** — timeout 10 сек, при ошибке показывать оригинальный текст trainee как "проверь и исправь вручную" (Шаг 2 с `Исправил: <оригинал>` — trainee правит)
- **Concurrent access** — две trainee одновременно редактируют одну девушку (редко). При коллизии — побеждает последнее сохранение; предыдущий UI обновляется при следующем взаимодействии
- **Удаление сообщения trainee** (после текстового ввода) — try/except, если не получилось — просто логируем предупреждение и идём дальше (не блокируем флоу)
- **Представление `CandidateEvent` (Phase S63)** — модель `CandidateEvent` — это `@dataclass(frozen=True, slots=True)`, НЕ Pydantic (внутренняя проекция строки, ~7× быстрее в создании; на одну загрузку списка строится ~1500 объектов). Валидации/сериализации Pydantic нигде нет. Значение `event_type` валидируется на границе чтения в репозитории через `EventType(r["event_type"])` (неизвестное значение в БД → `ValueError`), а не при конструировании модели.
- **Доступ к данным списка (Phase S63)** — `ListPageService.fetch_page` делает ровно 2 SQL-запроса: `get_page` (все активные строки, один `LIMIT`) и `get_batch_for_contacts` (события пачкой через `= ANY($1::bigint[])`). События сворачиваются один раз; `total_unfiltered = len(rows)` (без отдельного `COUNT(*)`); счётчики по категориям считаются inline из свёрнутых строк, если вызывающий не передал готовые `counts`. `FilterCountsService.compute_counts()` остаётся и используется напрямую из `filter_menu` (меню фильтра), но из сервиса списка больше не вызывается.
- **Чтение состояния в обработчиках списка (Phase S63)** — `handle_pot_list_page` и `handle_pot_refresh` читают `main_msg_id` + UI-состояние одним Redis-пайплайном `get_handler_state` (1 round-trip вместо двух последовательных чтений).

---

## Track D Handler Layer (Phase S16c)

### Handler sub-package structure

`potential/features/potential_pipeline/handlers/track_d/` — 8 handler files:

| File | Purpose |
|------|---------|
| `states.py` | 6 FSM StatesGroups: `DifOkSG`, `DifSkipSG`, `DifRescheduleSG`, `FlyOkSG`, `NotFlownSG`, `FlightRescheduleSG` |
| `sub_card_buttons.py` | DIF_BACK / FLY_BACK → re-render main card |
| `dif_ok_picker.py` | [🟢 Уколола] → DatePicker → `mark_dif_injected` (auto `coke_stopped`) → main card |
| `fly_ok_picker.py` | [🟢 Улетела] → DatePicker → `mark_flown` → list navigate (contact exits pipeline) |
| `dif_skip_flow.py` | [❌ Не уколола] → LLM text → `mark_dif_skipped` → main card (contact stays) |
| `not_flown_flow.py` | [❌ Не улетела] → LLM text → `mark_not_flown` → main card (contact stays) |
| `dif_reschedule_flow.py` | [📅 Перенести] in sub_dif → 2-button choice → date-only / compound LLM+DatePicker → `reschedule_dif` |
| `flight_reschedule_flow.py` | [📅 Перенести] in sub_final_new → 2-button choice → date-only / compound LLM+DatePicker → `reschedule_flight` |

### CardAction.DIF dispatch

`card.py` routes `CardAction.DIF` → `sub_dif` render and `CardAction.FINAL` → `sub_final_new` render. Both check `card.finale_preconditions.met` — if coke_day < 17, shows popup `⚠️ Жди до 17-го дня коков`.

### ContentFilter registrations

4 new SGs with `waiting_input` state registered in `_TEXT_INPUT_GROUPS`: `DifSkipSG`, `NotFlownSG`, `DifRescheduleSG`, `FlightRescheduleSG`. Total: 23 registrations.

### Cancel navigation

- DIF flows (dif_ok, dif_skip, dif_reschedule) cancel → re-render `sub_dif`
- Flight flows (fly_ok, not_flown, flight_reschedule) cancel → re-render `sub_final_new`
