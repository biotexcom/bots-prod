# Phase S18 — Design Spec: Унификация preconfirm UX для В архив + В обзвон

**Status:** Design complete (всё закрыто session 2026-05-03).
**Authoritative source:** this document; `.claude/rules/development-plan.md` references it.
**Author:** session 2026-05-03.
**Implementation plan:** `docs/plans/2026-05-03-phase-s18.md` (to be written after `/clear`).
**Sequencing:** depends on S14 (button color states), S15 (donor events), S17 (dif_skipped + not_flown events). Recommended order: **S16 → S14 → S15 → S17 → S18**.

## 0. Why this phase exists

Текущее состояние (после S6 Phase 8/9):
- `[🗑 В архив]` имеет preconfirm с auto-criteria suggestions (возраст / кесарево / нет детей / последний отказ врача) + `[✏️ Своя причина]` LLM
- `[↩️ В обзвон]` имеет preconfirm только с LLM (без suggestions из истории)

Inconsistent UX между двумя похожими действиями. Новая модель:
- ОБЕ кнопки используют единый preconfirm паттерн
- Suggestion-кнопки **ВСЕГДА показываются** (red если condition не met, blue если met)
- Confirmation Yes/No экран после выбора причины
- Main-card buttons `[↩️ В обзвон]` / `[🗑 В архив]` 🔴 если есть активные действия

## 1. Main-card button color (новое)

`[↩️ В обзвон]` и `[🗑 В архив]` теперь conditional:

| Состояние | Цвет |
|-----------|------|
| Все track'и закрыты/empty | 🔵 (можно действовать) |
| Любая категория (A/B/C/D) активна | 🔴 (popup `⚠️ Завершите активные действия`) |

Раньше эти кнопки были «всегда 🔵» — теперь они тоже подчиняются «🟢 always wins / 🔴 if locked» правилу из S14 §7.6.

## 2. Preconfirm Архив

**Layout — 6 кнопок в 3×2 grid:**

```
<b>👩 Маша Иванова</b>
28 лет  📍 Ташкент
🎯 Сурмама

🗑 Архив

Выбери причину:

[📋 Готовая причина]    [👴 Возраст]
[✂️ Кесаревых]          [👶 Без детей]
[✏️ Своя причина]       [◀ Назад]
```

**Цвет каждой suggestion-кнопки** (рассчитывается в render time):

| Кнопка | 🔵 если | 🔴 popup |
|--------|---------|---------|
| `[📋 Готовая причина]` | есть негативное событие в истории | `⚠️ Нет готовой причины в истории` |
| `[👴 Возраст]` | `age < 18` OR `age > 38` | `⚠️ Возраст в норме` |
| `[✂️ Кесаревых]` | `cesarean_count ≥ 2` | `⚠️ Меньше 2 кесаревых` |
| `[👶 Без детей]` | `children_count == 0` | `⚠️ Есть дети` |
| `[✏️ Своя причина]` | всегда 🔵 | — |
| `[◀ Назад]` | всегда 🔵 | — |

## 3. Preconfirm Обзвон

**Layout — 3 кнопки линейно:**

```
<b>👩 Маша Иванова</b>
28 лет  📍 Ташкент
🎯 Сурмама

↩️ В обзвон

Выбери причину:

[📋 Готовая причина]
[✏️ Своя причина]
[◀ Назад]
```

**Цвет:**

| Кнопка | 🔵 если | 🔴 popup |
|--------|---------|---------|
| `[📋 Готовая причина]` | есть негативное событие в истории | `⚠️ Нет готовой причины в истории` |
| `[✏️ Своя причина]` | всегда 🔵 | — |
| `[◀ Назад]` | всегда 🔵 | — |

Обзвон не имеет архив-специфичных кнопок (Возраст / Кесаревых / Без детей не показываются).

## 4. «Готовая причина» — what it pulls

Кнопка `[📋 Готовая причина]` 🔵 когда есть LATEST негативное событие в истории контакта. Использует `«short»` от того события для display + `«full»` для confirmation.

Какие события считаются негативными:
- `analysis_result(verdict='rejected')` — врач отказал по анализам
- `analysis_donor_result(verdict='rejected')` — донор-врач отказал (S15)
- `closed_treatment_failed` — лечение не пройдено
- `dif_skipped` — не уколола ДИФ (S17)
- `not_flown` — не улетела (S17)

При тапе → берёт LATEST из этого набора → его `short_*`/`full_*` используются как причина архива/возврата.

## 5. «Своя причина» — LLM input

Тап `[✏️ Своя причина]` → стандартный LLM text input flow per S13 §E:
- Prompt: `«Введите текст…»` (`FlowPrompts.text_input()`)
- Manager печатает текст → SAVE
- LLM normalize → возвращает `short_*` + `full_*`
- Сразу к confirmation card

## 6. Auto-criteria suggestion buttons — упрощённые тексты

Сейчас `auto_criteria.py` имеет тексты типа `Возраст 32 — не подходит`, `2 кесарева — не подходит`, `Нет детей`. Упрощаем под S18 per user request (без чисел и суффиксов):

| Suggestion | Текст для confirmation + storage |
|-----------|----------------------------------|
| Возраст | `Возраст` |
| Кесаревых | `Кесаревых` |
| Без детей | `Без детей` |

`short_*` = `full_*` для этих (готовый текст без LLM).

## 7. Confirmation card

После выбора любой 🔵 причины:

```
<b>👩 Маша Иванова</b>
28 лет  📍 Ташкент

🗑 Архивировать?              ← или ↩️ Вернуть в обзвон?

{full text причины}

[✅ Да]    [❌ Нет]
```

**Layout: 1 ряд × 2 кнопки.**

**Тексты causes confirmation:**

| Источник причины | Confirmation text |
|------------------|-------------------|
| `[📋 Готовая причина]` | `full` от source event |
| `[👴 Возраст]` / `[✂️ Кесаревых]` / `[👶 Без детей]` | hardcoded `Возраст` / `Кесаревых` / `Без детей` |
| `[✏️ Своя причина]` | `full` (LLM-generated) — БЕЗ short |

**Действия:**
- `[✅ Да]` → write event (`contact_archived` или `contact_returned_to_queue`) → close to list
- `[❌ Нет]` → возврат на preconfirm (по правилу back-stack из S14 §2.8 — back navigates to previous surface)

**Дата:** auto `now()`. Никаких datepicker'ов на confirmation.

## 8. Files affected

| File | Change |
|------|--------|
| `potential/features/potential_pipeline/handlers/archive/archive_flow.py` | Preconfirm 6-button 3×2 layout; button color logic; confirmation card edits |
| `potential/features/potential_pipeline/handlers/callback/return_flow.py` | Preconfirm 3-button linear layout; добавить `[📋 Готовая причина]` (сейчас только LLM); confirmation card |
| `potential/features/potential_pipeline/handlers/archive/auto_criteria.py` | Упростить тексты suggestion-кнопок: `Возраст` (без числа), `Кесаревых` (без count), `Без детей`. Расширить триггер «возраст» с >38 на `<18 OR >38` |
| `potential/services/history_suggestion.py` | Расширить «готовая причина» — теперь pulls LATEST негативное событие из 5 типов (analysis_result rejected / donor rejected / treatment failed / dif_skipped / not_flown), не только doctor reject |
| `potential/features/potential_pipeline/templates/archive_flow.py` | Новые popup-тексты, button labels, confirmation text builders |
| `potential/features/potential_pipeline/templates/callback_flow.py` | Same — добавить «Готовая причина» button + popup + confirmation |
| `potential/features/potential_pipeline/render/main_card.py::build_main_card_keyboard` | Color logic для `[↩️ В обзвон]` / `[🗑 В архив]` — 🔴 если any track active, popup `⚠️ Завершите активные действия` |
| `potential/services/archive_service.py` / `callback_service.py` | Минимальные правки — handlers будут писать другие payloads (`short`/`full` теперь могут быть hardcoded для auto-criteria) |

## 9. Drift-locks

| ID | Contract | How |
|---|---|---|
| **DL-S18-1** | All 6 archive preconfirm buttons present (regardless of contact data) | unit test asserts 6 InlineKeyboardButton entries in keyboard |
| **DL-S18-2** | Suggestion buttons color matches contact data | parametrized tests over (age, cesarean, children, has_negative_event) → expected color |
| **DL-S18-3** | Confirmation [❌ Нет] returns to preconfirm (not main card) | source-grep handler |
| **DL-S18-4** | Main-card archive/callback buttons 🔴 when any track active | render-layer test |

## 10. Pre-mortem

| ID | Risk | Mitigation |
|---|---|---|
| **PM-S18-1** | «Готовая причина» pulls wrong event (e.g., very old одно негативное событие из истории, manager хочет недавнее) | Always LATEST by created_at — explicit ORDER BY DESC LIMIT 1 |
| **PM-S18-2** | Auto-criteria conditions could conflict (e.g., age < 18 AND cesarean ≥ 2 AND children = 0) → all 3 buttons 🔵 | OK — manager выбирает один. Multi-criteria contact = больше выбора |
| **PM-S18-3** | Manager taps `[📋 Готовая причина]` 🔵 → но source event payload пустое (`short=""` `full=""`) | Defensive: проверять non-empty short/full перед отображением кнопки 🔵 — если пустое, кнопка 🔴 with popup |
| **PM-S18-4** | После archive contact возвращается случайно (race) | Existing partial unique index `idx_unique_contact_archived` (S6) — двойной archive не попадёт |

## 11. Out of scope (deferred)

- Manual datepicker для archived_at / returned_to_queue_at — не нужен per user
- Multi-event «Готовая причина» history (показать N последних negative events на выбор) — не нужно, всегда LATEST
- Archive comment/note editing после save — не нужно

## 12. Workflow to implementation

1. This design-doc commits.
2. After S16/S14/S15/S17 land — `/clear`, write implementation plan via `superpowers:writing-plans`.
3. Plan goes to `docs/plans/2026-05-03-phase-s18.md`.
4. Execute in main context (no subagents per §3.1).
5. Post-work cycle per `development-plan.md §3.2`.
6. Spec updates per rule 1.1:
   - `docs/potential/archive-flow.md` — preconfirm 6-button UX + color rules
   - `docs/potential/callback-flow.md` — preconfirm 3-button UX + готовая причина
   - `docs/potential/main-card.md` — main-card button color rules для archive/callback
   - `CLAUDE.md` — append S18 DONE bullet
   - `.claude/rules/development-plan.md` — move S18 from PENDING to DONE
