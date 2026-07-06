# Конвейер-1-fix · находки живой приёмки — Design

> Источник: живая приёмка Конвейера-1 (Способ Б, сессия 2026-07-05,
> `others/acceptance/conveyor-1/drive.py`). Первый живой прогон настоящего
> мозга-продюсера (не мок) вскрыл несколько дефектов. Все E2E мокают мозг
> (`testing.md #25`), поэтому раньше не всплывало.
>
> Дизайн покрывает: **#1** `contact_id` не доходит до мозга (деплой-блокер) ·
> **#2** паспорт-подделка не ловится + арифметика дат в мозге (ненадёжна).

## 1. Находка (CONFIRMED, воспроизведено живьём)

Мозг-продюсер (surface `MANAGER_ANALYSES`) вызывает write-инструменты с
`contact_id`, которого он **не знает** — в промпт id девушки не кладётся.
В живом прогоне мозг подставил `contact_id: 0`:

```
producer_tool_search_identity_started args={'contact_id': 0, 'passport_no': 'FB1698067', ...}
...
link_by_passport(contact_id=0) → ForeignKeyViolationError:
  Key (contact_id)=(0) is not present in table "contacts"
→ mcp_tool_crashed → мозг: «не получилось сохранить паспорт, попробуйте позже»
```

### Цепочка доказательств (сошлось всё)
1. Промпт: `producer_dialog._first_turn_prompt` (+ спека `producer-dialog.md:37`)
   = `ROLE / HISTORY / STATE / LABS / TODAY / INPUT`. Блока с `contact_id` НЕТ.
2. `HISTORY` = `AdvisorContextSource.build_advisor_context` — напечатан живьём:
   `HISTORY: (no events) / CURRENT STATE: period: none; coke: none; …`. Id нет.
3. `_render_event` = `"{дата} — {текст}"` — id нет даже у девушки С событиями.
4. `libs/llm/mcp/server.py` (MCP-обёртка) отдаёт `args` мозга **как есть** — не
   инжектит ничего из `ToolContext`.
5. Правила мозга (`8-producer.md`, `dialog-output.md`) `contact_id` мозгу нигде
   не дают; при этом `_SEARCH_SCHEMA/_LINK_SCHEMA/_SEND_SCHEMA/…` требуют
   `contact_id` обязательным аргументом.
6. Все E2E override'ят `NormalizerProcessManager` мок-объектом
   (`testing.md #25`) → живой мозг ни разу не просили подставить `contact_id`.

## 2. Тяжесть — БЛОКЕР ДЕПЛОЯ
- В проде **каждая** отправка на анализы падала бы так же (мозг гадает id → FK).
- Хуже: если мозг угадает существующий id (не 0) — write уйдёт на **ЧУЖУЮ
  девушку** (сохранит ей паспорт / отправит её в лабораторию). Это порча
  данных, а не только падение.
- Затрагивает ВСЕ producer-инструменты, берущие `contact_id`: `search_identity`,
  `link_by_passport`, `send_to_lab`, `reschedule_send`, `close_send`,
  `deliver_to_topic`, `mark_messages_seen`, `set_switch_program`,
  `record_identity_pending`.

## 3. Корень
`contact_id` — детерминированный контекст (текущая девушка из FSM), а НЕ решение
мозга. Он проходит через код (`producer_dialog`: advisor-контекст, capture,
snapshot, outcome), но в `ToolContext`, который видят инструменты, его нет —
поэтому инструменты вынуждены брать его из `args`, а туда его кладёт мозг,
который его не знает.

Прецедент уже есть в кодовой базе: **`ToolContext.file_id`** — «CODE-supplied,
never a model arg» (комментарий в `registry.py`). `read_file` берёт файл из
`ctx.file_id`, а НЕ из аргумента мозга. `contact_id` должен работать так же.

## 4. Фикс

### Вариант A — code-supplied `contact_id` через `ToolContext` (РЕКОМЕНДУЮ)
Ровно по образцу `file_id`:
1. `ToolContext`: добавить `contact_id: int | None = None` (code-supplied,
   комментарий как у `file_id`).
2. `producer_dialog`: строить `ToolContext(..., contact_id=contact_id)` в ОБОИХ
   местах (`on_dialog_input` и `on_confirm`) — id уже есть в FSM.
3. Producer-инструменты: читать `ctx.contact_id` вместо `int(args["contact_id"])`;
   **убрать `contact_id` из `input_schema`** — мозг его больше не видит и не
   может ошибиться/подставить чужой.
4. НЕ трогать «другие» id, которые ДЕЙСТВИТЕЛЬНО решение мозга и остаются
   аргументами: `linked_contact_id` (какая ДРУГАЯ карточка совпала),
   `other_contact_id` (record_identity_pending), `search_identity` использует
   `ctx.contact_id` как `exclude_contact_id`.
5. `deliver_to_topic`: `contact_id` там опционален («omit for general question»)
   — использовать `ctx.contact_id`, а «общий вопрос без девушки» сигналить
   отдельным флагом/веткой (не подставлять чужой). Уточнить на Plan.

Плюсы: мозг физически не может ошибиться id; снимает целый класс багов;
совпадает с уже принятым паттерном `file_id`. Минус: правит 9 инструментов +
их схемы (механически).

### Вариант B — положить `CONTACT_ID` в промпт (ОТКЛОНЁН)
Добавить строку `CONTACT_ID: {id}` в STATE и научить мозг её использовать
(так сделан обход в харнессе приёмки). Отклонён: полагается на то, что мозг
не переврёт/не «додумает» id — а это ровно тот риск диспатча ЧУЖОЙ девушки,
ради устранения которого id/маршрутизацию по прецеденту `file_id` НИКОГДА не
делают аргументом модели.

## 5. Блок «почему тесты не поймали» → как закрыть
- Причина слепоты: E2E мокают мозг, а мок не подставляет реальные tool-args.
- Добавить:
  - unit/drift-lock: `producer_dialog` строит `ToolContext` с непустым
    `contact_id` в обоих хендлерах;
  - тест: `input_schema` каждого producer-инструмента, привязанного к текущей
    девушке, НЕ содержит ключ `contact_id` (после фикса), а `run()` берёт
    `ctx.contact_id`;
  - оставить **живой прогон приёмки** (`others/acceptance/conveyor-1/drive.py`)
    как smoke настоящего мозга перед деплоем — именно он и поймал баг.

## 6. Тест-план (TDD, на Plan детализировать)
1. RED: тест «send_to_lab берёт contact_id из ctx, не из args» — падает.
2. Правка `ToolContext` + `producer_dialog` + 9 инструментов + схемы.
3. GREEN + drift-locks §5.
4. Ре-прогон `drive.py v1`: `link_by_passport`/`send_to_lab` получают id=<реальный>
   без инъекции `CONTACT_ID` в промпт (убрать обход из харнесса).

## 7. Blast radius
`libs/llm/mcp/registry.py` (ToolContext) · `apps/potential/mcp_producer_tools.py`
(9 tools + schemas) · `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
(2 ToolContext) · тесты. Другие surface'ы (lab_operator/qa) не трогаем — их
инструменты живут на своих контекстах; `ToolContext.contact_id` для них остаётся
`None` (обратная совместимость).

## 8. Не в этой фазе
- Как показать ЗАПОЛНЕННЫЙ эспандбл в приёмке (успешная отправка) — нужна
  реальная лаб-группа для диспатча; это setup приёмки, не код-фикс.
- `deliver_to_topic` «общий вопрос без девушки» — уточнить ветку на Plan.

---

# Находка #2 — паспорт-подделка не ловится (+ арифметика дат в мозге)

## 2.1 Что видели живьём
Скормили ОДИН реальный узбекский паспорт, подделанный через PIL: в печатной
зоне ДР переписана `1991 → 1984` (наложение), MRZ не трогали (там 1991). Зрение
честно прочитало ОБЕ даты. Мозг-продюсер расхождение **заметил**, но подал его
НЕЙТРАЛЬНО — «дата не сходится, какую сохранять?», т.е. как выбор значения, а НЕ
как признак подделки. То есть поддельный документ мог быть принят по решению
менеджера. Расхождение печать↔MRZ — это `near-certain evidence of tampering`
(ICAO 9303 / форензика), а не «уточни поле».

## 2.2 Фикс (СДЕЛАНО в приёмке, в дереве — не закоммичено)
Новое ОБЩЕЕ правило `ai/common/rules/passport-authenticity.md` — руководство
(не шаблон), English, surface-neutral: перед доверием к паспорту сверить, при
провале — SUSPECT: не сохранять/не отправлять, `⚠️`, назвать проваленную
проверку, попросить сверить физический документ / переснять (для ID-карты —
сторону с MRZ). Пять сигналов с фото: печать↔MRZ (ФИО/№/ДР/срок/пол), форма MRZ
(OCR-B, число строк по типу: книжка 2 / ID 3), наложенное поле, вклеенное фото,
логика дат. Подключено ТОЛЬКО к `MANAGER_ANALYSES` (`NormalizerProvider.common`);
`TREATMENT` НЕ включает (паспорта не читает). Прогон: мозг теперь трактует
расхождение как «паспорт не проходит проверку подлинности», НЕ идёт дальше (ни
`search_identity`, ни `link_by_passport`), просит сверить. Логика на месте.

## 2.3 Остаток — арифметику дат ЗАБРАТЬ У МОЗГА В КОД (правильно)
В прогоне мозг ошибся в пункте «date logic»: назвал дату выдачи `06.10.2025`
«в будущем», хотя относительно сегодняшнего дня она в ПРОШЛОМ. Причина —
**модели ненадёжны в темпоральной арифметике** (раньше/позже, возраст,
просрочка). Навык «сравнить два значения на равенство» (печать `1984` ≠ MRZ
`1991`) — надёжен и остаётся в мозге; **относительные даты — нет**.

Правильный слой-сплит (dev-ai-brain Hard rule 4 — детерминированная математика в
код, суждение в мозг):
- **Код** считает по `business_today()` и отдаёт мозгу ГОТОВЫЕ факты:
  `{expired, issue_in_future, age, date_order_ok}`. Функция на входе `dob/issue/
  expiry` (уже извлекает зрение) — встраивается в путь фактов паспорта
  (vision → `DocumentFacts` / `read_file`); переиспользует `age_from_dob` +
  `business_today` из `libs/core`. MRZ-контрольные цифры уже в коде (`verify_mrz`
  / `mrz_ok`) — тот же слой.
- **Мозг** пункт «date logic» больше НЕ считает — озвучивает готовые факты:
  «Date checks are done for you in the facts (expired, issue-in-future, age,
  date order). State them from there — never compute dates yourself.» Остальные
  4 сигнала (печать↔MRZ, шрифт, наложение, фото) остаются суждением мозга.
- **Тесты:** unit на функцию дат (просрочен / выдан-в-будущем / возраст на
  границе / порядок) + drift-lock, что `passport-authenticity.md` в
  `NormalizerProvider.common` и НЕ в `TreatmentNormalizerProvider`.

## 2.4 Blast radius (#2)
`ai/common/rules/passport-authenticity.md` (новый) ·
`apps/potential/providers/normalizer.py` (common только у MANAGER_ANALYSES) ·
путь vision→facts для date-checks (`libs/vision/*` /
`libs/llm/mcp/tools/read_file.py` / `DocumentFacts`) · `8-producer.md` (ссылка на
готовые date-факты) · тесты. `TREATMENT` / lab / qa — не трогаем.

> Тёплая подача отказа (`ai/common/rules/refusal-tone.md`) — уже ОТДЕЛЬНЫЙ
> реальный файл, подключён к MANAGER_ANALYSES; lab/doctor добавят позже. Из
> плана вынесено — это не остаток, а сделанное.
