# Phase S31 — Track A split + accordion isolation + unique index fix

## Summary table

| # | What's broken | Scope |
|---|---|---|
| 1 | Причина коков перетекает на строку месячных (и наоборот) | `track_state.py` model + `period.py` fold + `track_a_line.py` render + `sub_period.py` + `sub_coke.py` |
| 2 | Кнопка 🌙 Месячные / 💊 Коки переключается — нужно подменю 🌙💊 с двумя независимыми кнопками | `main_card.py` keyboard + new sub-menu render + callbacks + dispatcher |
| 3 | Unique index блокирует повторный ДИФ и повторный Вылет | migration: drop `idx_unique_dif_injected` + `idx_unique_flown` + service error handling cleanup |
| 4 | LLM prompt: теряет мед. детали + short_* слишком короткий + не знает домен (ДИФ→"дифференциация") | `llm_normalizer.py` prompt rules + glossary + examples + `llm.py` max_length |
| 5 | Нет popup после "Улетела" + название "Диферелин" (не "дифелин") | `fly_ok_picker.py` + `dif_ok_picker.py` + templates + словарь |

---

## Bug 1: Причина коков перетекает на строку месячных (и наоборот)

### Бизнес-правило
Track A имеет ДВА независимых подтрека: **месячные** (🌙) и **коки** (💊). Каждый может иметь свой текст причины (accordion `«...»`). Текст одного подтрека **НИКОГДА** не должен появляться на строке другого.

### Сейчас (сломано)

**Шаг 1 — Trainee пьёт коки, месячные уже пришли:**
```
Каримова Саида
29 лет 📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+) 👩‍👧 1

🎯 Сурмама

🟢 🌙 14 мая                       ← месячные пришли, текста НЕТ
🟡 💊 3 июн. 1/21                  ← коки активны, текста НЕТ

[🌙 Месячные]  [🧪 Анализы]
...
```

**Шаг 2 — Trainee продлевает коки, пишет: "Не хочет больше принимать препарат."**

LLM нормализует → `COKE_EXTENDED` event с `full_ru = "Не хочет больше принимать препарат."` →

**Шаг 3 — Главная карточка (СЛОМАНО):**
```
Каримова Саида
...

🟢 🌙 15 мая
  «Не хочет больше принимать препарат.» ❌ ЧУЖОЙ текст от коков!
❌ 💊 15 мая
  «Не хочет больше принимать препарат.»  ← это правильно, текст коков

[🌙 Месячные]  [🧪 Анализы]
...
```

### Как должно быть (фикс)
```
Каримова Саида
...

🟢 🌙 15 мая                           ← БЕЗ accordion (у месячных нет текста)
❌ 💊 15 мая
  «Не хочет больше принимать препарат.» ← только у коков

[🌙 Месячные]  [🧪 Анализы]
...
```

### Все сценарии перетекания (4 комбинации)

| Действие | Чей текст | Куда перетекает (БАГ) | Должно быть |
|---|---|---|---|
| 📅 Продлить коки | коков | строка 🌙 месячных | только строка 💊 коков |
| ❌ Перестала пить | коков | строка 🌙 месячных | только строка 💊 коков |
| 📅 Перенести месячные | месячных | строка 💊 коков | только строка 🌙 месячных |
| ❌ Отказ месячные | месячных | строка 💊 коков | только строка 🌙 месячных |

### Почему ломается — 3 слоя

**Слой 1 — Модель** (`potential/models/track_state.py:34-60`):
`PeriodTrackState` имеет **одну** пару `full_ru`/`full_uz`. Но Track A рендерит **две** строки (🌙 + 💊) с разными текстами.

Для сравнения: `DifTrackState` (строка 147-160) **правильно** разделяет `dif_full_ru` / `dif_full_uz` и `flight_full_ru` / `flight_full_uz` для своих двух подтреков.

**Слой 2 — Fold** (`potential/services/track_state/period.py`):
При `COKE_EXTENDED` (строка 127-145): `state = PeriodTrackState(full_ru=full_ru_ext)` → единственное `full_ru` перезаписывается текстом коков.
При `STOPPED_COKE` (строка 226-238): `state = PeriodTrackState(full_ru=full_ru)` → то же самое.
При `ACTION_EXTENDED` для месячных (строка 147-163): `full_ru` перезаписывается текстом месячных → попадает на строку коков.

**Слой 3 — Рендер** (`potential/features/potential_pipeline/render/track_a_line.py:87-101`):
```python
# COKE_ACTIVE: обе строки читают ОДИН state.full_ru
if state.period_date is not None:
    lines.append(_period_success_line(
        state.period_date, today,
        state.full_ru, state.full_uz,  # ← текст коков на строке месячных!
    ))
coke = build_coke_track_line(state, today)  # ← тот же state.full_ru
```

Та же проблема в `CLOSED_NEGATIVE` + `STOPPED_COKE` (строка 130-155) и `CLOSED_SUCCESS` (строка 103-128).

### Фикс

**1. Модель** — добавить отдельные поля для каждого подтрека (по аналогии с `DifTrackState.dif_full_ru` / `flight_full_ru`):
```python
@dataclass(frozen=True, slots=True)
class PeriodTrackState:
    ...
    # Месячные — accordion для строки 🌙
    period_full_ru: str = ""
    period_full_uz: str = ""

    # Коки — accordion для строки 💊
    coke_full_ru: str = ""
    coke_full_uz: str = ""
```
Старые `full_ru`/`full_uz` **удалить** (не нужны backward compat — они не в DB, это in-memory fold model).

**2. Fold** — писать в правильные поля:
- `ACTION_EXTENDED` (перенос месячных) → `period_full_ru` / `period_full_uz`
- `PERIOD_CANCELLED` → `period_full_ru` / `period_full_uz`
- `COKE_EXTENDED` → `coke_full_ru` / `coke_full_uz`
- `STOPPED_COKE` → `coke_full_ru` / `coke_full_uz`
- `PERIOD_STARTED` → carry `period_full_ru` forward
- `COKE_COURSE_FINISHED` → carry `coke_full_ru` forward
- `coke_course` (start) → carry `period_full_ru` forward, reset `coke_full_ru`

**3. Рендер** — каждая строка читает СВОИ поля:
- `_period_success_line()` → `period_full_ru` / `period_full_uz`
- `build_coke_track_line()` → `coke_full_ru` / `coke_full_uz`
- `CLOSED_NEGATIVE` + `STOPPED_COKE` → period line: `period_full_ru`, coke line: `coke_full_ru`
- `CLOSED_NEGATIVE` + `PERIOD_CANCELLED` → `period_full_ru`
- `CLOSED_SUCCESS` → period line: `period_full_ru`, coke line: `coke_full_ru`

**4. Суб-карточки** — каждая читает СВОИ поля:
- `sub_period.py` строка 44: `state.full_ru` → `state.period_full_ru`
- `sub_coke.py` строка 44: `state.full_ru` → `state.coke_full_ru`

### Files affected

| File | Change |
|---|---|
| `potential/models/track_state.py` | `PeriodTrackState`: удалить `full_ru`/`full_uz`, добавить `period_full_ru`/`period_full_uz` + `coke_full_ru`/`coke_full_uz` |
| `potential/services/track_state/period.py` | Fold: все 8 переходов используют правильные поля (period vs coke) |
| `potential/.../render/track_a_line.py` | `_period_success_line` → `period_full_*`, `build_coke_track_line` → `coke_full_*`, все 6 мест в `build_track_a_lines` |
| `potential/.../render/sub_period.py` | строка 44: `state.full_ru` → `state.period_full_ru` |
| `potential/.../render/sub_coke.py` | строка 44: `state.full_ru` → `state.coke_full_ru` |
| Tests: `test_period.py` | Fold: verify `period_full_*` и `coke_full_*` изолированы при всех 4 комбинациях + carry forward |
| Tests: `test_track_a_line.py` | Render: verify 🌙 line показывает period text, 💊 line показывает coke text, перекрёстное загрязнение отсутствует |
| Tests: `test_sub_period_render.py` | `period_full_ru` используется |
| Tests: `test_sub_coke_render.py` | `coke_full_ru` используется |

### What stays unchanged
- Event payload structure — не меняется (DB не трогаем)
- Service methods (`period_service.py`) — не меняются (уже пишут правильные events)
- Handler flows (`coke_extend_flow.py`, `coke_stop_flow.py`, `period_cancel_flow.py`, `period_reschedule_flow.py`) — не меняются
- Callback actions — не меняются

### Tests

- Fold: `COKE_EXTENDED` пишет в `coke_full_ru`, `period_full_ru` остаётся пустой
- Fold: `ACTION_EXTENDED` (месячные) пишет в `period_full_ru`, `coke_full_ru` остаётся пустой
- Fold: `STOPPED_COKE` пишет в `coke_full_ru`, `period_full_ru` сохраняется от предыдущего переноса
- Fold: `PERIOD_CANCELLED` пишет в `period_full_ru`, `coke_full_ru` остаётся пустой
- Fold: carry forward: `PERIOD_STARTED` → `period_full_ru` сохраняется
- Fold: carry forward: `COKE_COURSE_FINISHED` → `coke_full_ru` сохраняется
- Render: `COKE_ACTIVE` — 🌙 line показывает `period_full_ru`, 💊 line показывает `coke_full_ru`
- Render: `CLOSED_NEGATIVE` + `STOPPED_COKE` — period line: `period_full_ru`, coke line: `coke_full_ru`
- Sub-period card: `period_full_ru` используется
- Sub-coke card: `coke_full_ru` используется

---

## Bug 2: Кнопка 🌙 Месячные / 💊 Коки → подменю 🌙💊 с двумя независимыми кнопками

### Бизнес-правило

Сейчас на главной карточке одна кнопка Track A которая **переключается**: сначала `🌙 Месячные`, потом (когда месячные пришли) `💊 Коки`. Месячные и коки привязаны друг к другу.

**Новый дизайн:** одна объединённая кнопка `🌙💊` (без слов) на главной карточке. Нажимаешь → открывается **подменю** с двумя отдельными кнопками: `🌙 Месячные` и `💊 Коки`. Каждое действие живёт **независимо** друг от друга — как ДИФ, Другое, Вылет. Можно делать в любом порядке: сначала коки, потом месячные, или наоборот.

### Архитектурное решение: два отдельных kind (Вариант A)

Сейчас `PeriodTrackState.kind` — один enum с линейной цепочкой: `EMPTY → WAITING_PERIOD → WAITING_COKE → COKE_ACTIVE → CLOSED_*`. Невозможно иметь `WAITING_PERIOD` и `COKE_ACTIVE` одновременно.

**Решение:** заменить один `kind` на два независимых поля (по аналогии с `DifTrackState.dif_phase` / `flight_phase`):
```python
class PeriodKind(StrEnum):
    EMPTY = "empty"
    WAITING = "waiting"       # 🟡/🟠 ждём месячные
    STARTED = "started"       # 🟢 пришли
    CANCELLED = "cancelled"   # ❌ отказ

class CokeKind(StrEnum):
    EMPTY = "empty"
    ACTIVE = "active"         # 🟡/🟠 пьёт коки
    FINISHED = "finished"     # 🟢 закончила
    STOPPED = "stopped"       # ❌ перестала

@dataclass(frozen=True, slots=True)
class PeriodTrackState:
    period_kind: PeriodKind = PeriodKind.EMPTY
    coke_kind: CokeKind = CokeKind.EMPTY
    ...
```
Старый `kind: TrackStateKind` **удалить**. Все проверки `state.kind == TrackStateKind.WAITING_PERIOD` → `state.period_kind == PeriodKind.WAITING`. Все проверки `state.kind == TrackStateKind.COKE_ACTIVE` → `state.coke_kind == CokeKind.ACTIVE`.

### Решения по открытым вопросам

1. **Sub-card `◀ Назад`** → ведёт на **подменю** (не на главную карточку). Меняется callback target в `sub_period.py` и `sub_coke.py`.
2. **SAVE flow** (после продления/переноса/отказа) → рендерит **главную карточку** (как сейчас).
3. **active_count** → считает `period_kind` и `coke_kind` отдельно:
   ```python
   if state.period_kind == PeriodKind.WAITING: count += 1
   if state.coke_kind == CokeKind.ACTIVE: count += 1
   ```
4. **Webhook re-render** (WebApp save) → перерисовывает **тот же экран** где trainee сейчас находится. В `RedisPotentialSession` хранить поле `current_screen: str` (`"main"` / `"submenu"` / `"sub_period"` / `"sub_coke"`). При каждом переходе между экранами — обновлять. Webhook читает это поле и рендерит соответствующий экран. По умолчанию (если поля нет) → главная карточка.

### Что значит "активно" для цвета кнопки

**Активно** = действие В ПРОЦЕССЕ (ждём результата):
- 🌙 активно: `WAITING_PERIOD` (🟡/🟠 — ждём или просрочены)
- 💊 активно: `COKE_ACTIVE` (🟡/🟠 — пьёт коки, ждём завершения)

**НЕ активно** (кнопка СИНЯЯ):
- 🟢 🌙 15 мая — месячные **пришли** (завершено)
- 🟢 💊 4 июн. 21/21 — коки **закончила** (завершено)
- ❌ 🌙 / ❌ 💊 — отказ/стоп (закрыто)
- Ничего нет — EMPTY

### Текущая логика цветов кнопок (ОСТАЁТСЯ)

Логика `_action_btn_style()` из `main_card.py` **не меняется**:
```python
def _action_btn_style(card, *, is_active, active_count):
    if doctor_rejected → КРАСНАЯ
    if Другое активно → КРАСНАЯ
    if своё действие активно → ЗЕЛЁНАЯ
    if active_count >= 2 → КРАСНАЯ
    иначе → СИНЯЯ

def _compute_other_style(card, active_count):
    if doctor_rejected → КРАСНАЯ
    if active_count > 0 → КРАСНАЯ  ← хоть 1 действие = Другое красная
    if Другое само активно → ЗЕЛЁНАЯ
    иначе → СИНЯЯ
```

**Ключевое правило:** `active_count` теперь считает 🌙 и 💊 **отдельно**. Если оба активны → `active_count = 2` → все остальные красные.

---

### Экран 1 — Главная карточка (ничего не активно, active_count=0)

```
👩 Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │  ← 🌙💊 СИНЯЯ (ничего не активно)
├──────────┼──────────────┤    🧪 СИНЯЯ
│ 🔖 Другое│ 💉 ДИФ       │  ← 🔖 СИНЯЯ, 💉 СИНЯЯ
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │  ← ✈️ СИНЯЯ
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

### Экран 2 — Главная карточка (только месячные активны, active_count=1)

```
👩 Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟡 🌙 20 мая через 5 дн.

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │  ← 🌙💊 ЗЕЛЁНАЯ (своё активно)
├──────────┼──────────────┤    🧪 СИНЯЯ, 💉 СИНЯЯ, ✈️ СИНЯЯ
│ 🔖 Другое│ 💉 ДИФ       │  ← 🔖 КРАСНАЯ (active_count>0 → Другое всегда красная)
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

### Экран 2а — Главная карточка (месячные просрочены, active_count=1)

```
...
🎯 Сурмама

🟠 🌙 10 мая ⚠️ 5 дн. назад

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │  ← 🌙💊 ЗЕЛЁНАЯ
├──────────┼──────────────┤    🧪 СИНЯЯ, 💉 СИНЯЯ, ✈️ СИНЯЯ
│ 🔖 Другое│ 💉 ДИФ       │  ← 🔖 КРАСНАЯ
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

### Экран 3 — Главная карточка (оба активны, active_count=2)

Месячные ЖДЁМ + коки ПЬЁТ одновременно:

```
👩 Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟡 🌙 20 мая через 5 дн.
🟡 💊 4 июн. 1/21

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │  ← 🌙💊 ЗЕЛЁНАЯ (своё активно)
├──────────┼──────────────┤    🧪 КРАСНАЯ (active_count>=2)
│ 🔖 Другое│ 💉 ДИФ       │  ← 🔖 КРАСНАЯ, 💉 КРАСНАЯ
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │  ← ✈️ КРАСНАЯ
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

### Экран 3а — Главная карточка (только коки активны, active_count=1)

```
...
🎯 Сурмама

🟡 💊 4 июн. 1/21

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │  ← 🌙💊 ЗЕЛЁНАЯ (своё активно)
├──────────┼──────────────┤    🧪 СИНЯЯ, 💉 СИНЯЯ, ✈️ СИНЯЯ
│ 🔖 Другое│ 💉 ДИФ       │  ← 🔖 КРАСНАЯ (active_count>0)
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

### Экран 3б — Главная карточка (оба закрыты — история, active_count=0)

Месячные пришли + коки закончила — оба завершены, НЕ активны:

```
...
🎯 Сурмама

🟢 🌙 15 мая
🟢 💊 4 июн. 21/21

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │  ← всё СИНЕЕ (active_count=0)
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

### Экран 3в — Варианты строки программы

```
🎯 Сурмама                  ← program_type = "surrogate"
🎯 Сурмама + донор          ← program_type = "surrogate_donor"
(строка отсутствует)         ← program_type = None
```

---

### Экран 4 — Подменю 🌙💊 (ничего не активно)

Trainee нажимает `🌙💊` на главной → видит **полный header** (как на главной) + два действия:

```
👩 Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │  ← обе СИНИЕ (ничего не активно)
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
└──────────────┴──────────────┘
```

### Экран 5 — Подменю 🌙💊 (только месячные активны)

```
👩 Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟡 🌙 20 мая через 5 дн.

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │  ← 🌙 ЗЕЛЁНАЯ, 💊 СИНЯЯ
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
└──────────────┴──────────────┘
```

### Экран 5а — Подменю 🌙💊 (месячные просрочены)

```
...
🎯 Сурмама

🟠 🌙 10 мая ⚠️ 5 дн. назад

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │  ← 🌙 ЗЕЛЁНАЯ, 💊 СИНЯЯ
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
└──────────────┴──────────────┘
```

### Экран 6 — Подменю 🌙💊 (оба активны)

```
👩 Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟡 🌙 20 мая через 5 дн.
🟡 💊 4 июн. 1/21

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │  ← обе ЗЕЛЁНЫЕ (оба активны)
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
└──────────────┴──────────────┘
```

### Экран 7 — Подменю 🌙💊 (только коки активны)

```
👩 Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟡 💊 4 июн. 1/21

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │  ← 🌙 СИНЯЯ, 💊 ЗЕЛЁНАЯ
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
└──────────────┴──────────────┘
```

### Экран 8 — Подменю 🌙💊 (оба закрыты — история видна)

Месячные пришли + коки закончила — оба НЕ активны:

```
👩 Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟢 🌙 15 мая
🟢 💊 4 июн. 21/21

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │  ← обе СИНИЕ (оба закрыты = не активны)
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
└──────────────┴──────────────┘
```

### Экран 8а — Подменю с accordion текстом (перенос месячных + продление коков)

```
...
🎯 Сурмама

🟡 🌙 25 мая через 10 дн.
  «муж в командировке»
🟡 💊 4 июн. 1/42
  «врач назначил ещё месяц»

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │  ← обе ЗЕЛЁНЫЕ
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │
└──────────────┴──────────────┘
```

Каждый accordion показывает СВОЙ текст (Bug 1 fix): `«муж в командировке»` — текст месячных, `«врач назначил ещё месяц»` — текст коков. **Не перемешиваются.**

---

### Цвета кнопок в подменю — утилитарные кнопки

| Кнопка | Цвет | Логика |
|---|---|---|
| `◀ Назад` | всегда СИНЯЯ | — |
| `✏️ Изменить` | всегда СИНЯЯ | — |
| `↩️ В обзвон` | КРАСНАЯ / СИНЯЯ | Та же логика что на главной (`_archive_callback_buttons`). Если любой трек активен (ДИФ, Другое, Анализы, Вылет, период, коки) → КРАСНАЯ. Иначе → СИНЯЯ. Поведение не меняется. |
| `🗑 В архив` | КРАСНАЯ / СИНЯЯ | Та же логика что `↩️ В обзвон`. |

### Dispatch из подменю — поведение НЕ МЕНЯЕТСЯ, только точка входа

Вся логика dispatch копируется из текущей. Единственное изменение: точка входа теперь из подменю, а не из главной карточки.

**🌙 Месячные:**

| period_kind | Клик 🌙 Месячные → |
|---|---|
| EMPTY | Календарь → `period_waiting` event (entry) |
| WAITING | Суб-карточка месячных (Начались / Перенести / Отказ / Назад) |
| STARTED | Календарь → новый `period_waiting` event (re-entry) |
| CANCELLED | Календарь → новый `period_waiting` event (re-entry) |

**💊 Коки:**

| coke_kind | Клик 💊 Коки → |
|---|---|
| EMPTY | Календарь → `coke_course` event (entry) |
| ACTIVE | Суб-карточка коков (Готово / Продлить / Перестала / Назад) |
| FINISHED | Календарь → новый `coke_course` event (re-entry) |
| STOPPED | Календарь → новый `coke_course` event (re-entry) |

### Webhook во время FSM flow

Если trainee в процессе ввода текста или выбора даты (FSM state != None) и приходит webhook (WebApp save) → **не перерисовывать сообщение**. Иначе flow сломается. Правило: webhook проверяет FSM state, если активен → пропустить re-render.

### Навигация

```
Главная карточка
  └─ [🌙💊] → Подменю (полный header + track lines + кнопки)
       ├─ [🌙 Месячные] → Суб-карточка месячных (НЕ ТРОГАЕМ — уже работает)
       │    └─ [◀ Назад] → Подменю
       ├─ [💊 Коки] → Суб-карточка коков (НЕ ТРОГАЕМ — уже работает)
       │    └─ [◀ Назад] → Подменю
       └─ [◀ Назад] → Главная карточка
```

### Правила цвета кнопок — полная таблица

**На главной карточке:**

| 🌙 активно | 💊 активно | active_count | 🌙💊 | 🧪 | 🔖 | 💉 | ✈️ |
|---|---|---|---|---|---|---|---|
| нет | нет | 0 | СИНЯЯ | СИНЯЯ | СИНЯЯ | СИНЯЯ | СИНЯЯ |
| да | нет | 1 | ЗЕЛЁНАЯ | СИНЯЯ | КРАСНАЯ | СИНЯЯ | СИНЯЯ |
| нет | да | 1 | ЗЕЛЁНАЯ | СИНЯЯ | КРАСНАЯ | СИНЯЯ | СИНЯЯ |
| да | да | 2 | ЗЕЛЁНАЯ | КРАСНАЯ | КРАСНАЯ | КРАСНАЯ | КРАСНАЯ |

**В подменю 🌙💊:**

| 🌙 активно | 💊 активно | 🌙 Месячные | 💊 Коки |
|---|---|---|---|
| нет | нет | СИНЯЯ | СИНЯЯ |
| да | нет | ЗЕЛЁНАЯ | СИНЯЯ |
| нет | да | СИНЯЯ | ЗЕЛЁНАЯ |
| да | да | ЗЕЛЁНАЯ | ЗЕЛЁНАЯ |

### Что считается "активным" для Track A (новые kind'ы)

**Месячные (🌙):**

| PeriodKind | 🌙 активно? | Что видит trainee |
|---|---|---|
| EMPTY | нет | ничего |
| WAITING | **да** | 🟡/🟠 🌙 дата |
| STARTED | нет | 🟢 🌙 дата |
| CANCELLED | нет | ❌ 🌙 дата |

**Коки (💊):**

| CokeKind | 💊 активно? | Что видит trainee |
|---|---|---|
| EMPTY | нет | ничего |
| ACTIVE | **да** | 🟡/🟠 💊 дата counter |
| FINISHED | нет | 🟢 💊 дата counter |
| STOPPED | нет | ❌ 💊 дата counter |

Любая комбинация `period_kind` × `coke_kind` допустима. Например: `WAITING` + `ACTIVE` = оба активны, `active_count = 2`.

### Files affected

| File | Change |
|---|---|
| `potential/models/track_state.py` | Удалить `kind: TrackStateKind`. Добавить `period_kind: PeriodKind` + `coke_kind: CokeKind`. Новые enums `PeriodKind` и `CokeKind` в `potential/models/enums.py`. |
| `potential/services/track_state/period.py` | Fold переписать: вместо одного `kind` → два независимых `period_kind` / `coke_kind`. Каждое event меняет только СВОЙ kind. |
| `potential/.../render/main_card.py` | Кнопка `🌙💊` вместо `_track_a_label()`. `count_active_actions()` считает `period_kind==WAITING` и `coke_kind==ACTIVE` отдельно. `_is_track_abc_active()` → `is_period_active() or is_coke_active()`. |
| `potential/.../render/sub_track_a_menu.py` | **Новый файл**: подменю 🌙💊. Полный header (`build_main_card_header`) + track A lines + кнопки `🌙 Месячные` / `💊 Коки` (ЗЕЛЁНАЯ если своё активно, СИНЯЯ иначе) + `◀ Назад` / `✏️ Изменить` + `↩️ В обзвон` / `🗑 В архив`. Fire-and-forget render. |
| `potential/.../callbacks.py` | Новый `PotCard.PERIOD_MENU` action для кнопки `🌙💊` + `PeriodMenuSub` / `PeriodMenuAction` для кнопок подменю |
| `potential/.../handlers/card.py` | Новый handler: `PotCard(PERIOD_MENU)` → render подменю. `PeriodMenuSub(PERIOD)` → render суб-карточку месячных. `PeriodMenuSub(COKE)` → render суб-карточку коков. `PeriodMenuSub(BACK)` → render главную карточку. |
| `potential/.../render/sub_period.py` | `◀ Назад` callback → ведёт на **подменю** (не на главную карточку). Keyboard callback target меняется. |
| `potential/.../render/sub_coke.py` | `◀ Назад` callback → ведёт на **подменю** (не на главную карточку). Keyboard callback target меняется. |
| `potential/.../render/track_a_line.py` | Все проверки `state.kind == X` → `state.period_kind` / `state.coke_kind` |
| `potential/.../templates/period_templates.py` | Label для `🌙💊` кнопки + labels подменю |
| `potential/services/track_state/filter_predicates.py` | Все проверки `track_a.kind` → `period_kind` / `coke_kind` |
| `potential/services/track_state/card_mode.py` | Проверки `track_a.kind` → `period_kind` / `coke_kind` |
| `potential/services/track_state/coke_counter.py` | Проверки `track_a.kind` → `coke_kind` |
| `potential/services/track_state/fresh_cycle.py` | Проверки `track_a.kind` → `period_kind` / `coke_kind` |
| `potential/.../render/track_a_list_line.py` | Проверки `state.kind` → `period_kind` / `coke_kind` |
| `potential/services/redis_session.py` (или аналог) | Добавить поле `current_screen: str` в `RedisPotentialSession`. Значения: `"main"` / `"submenu"` / `"sub_period"` / `"sub_coke"`. Обновлять при каждом переходе между экранами. |
| `call_bot/api/routes/webapp/` (webhook) | Читать `current_screen` из session → рендерить соответствующий экран вместо всегда-главной. |
| All flow handlers | `card.track_a.kind == WAITING_PERIOD` → `card.track_a.period_kind == PeriodKind.WAITING` и т.д. |
| Tests | Все тесты Track A: обновить kind → period_kind/coke_kind. Подменю: все состояния цвета. Навигация: sub-card back → подменю → back → главная. active_count с двумя kind'ами. |

### What stays unchanged
- Суб-карточки (`sub_period.py`, `sub_coke.py`) — text + кнопки действий **не трогаем** (только `◀ Назад` callback target)
- Event types и payloads — **не трогаем** (DB не меняется)
- Service methods (`period_service.py`) — **не трогаем**
- Flow handler logic (extend, stop, cancel, reschedule) — меняем только проверки `kind` → `period_kind`/`coke_kind`
- Flow SAVE → рендерит **главную карточку** (как сейчас)
- Webhook re-render → перерисовывает тот же экран (как сейчас)

---

## Bug 3: Unique index блокирует повторный ДИФ и повторный Вылет

### Проблема

Migration `006_track_d_unique_indexes.sql` создала:
```sql
CREATE UNIQUE INDEX idx_unique_dif_injected
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'dif_injected';

CREATE UNIQUE INDEX idx_unique_flown
    ON call_bot.candidate_events (contact_id)
    WHERE event_type = 'flown';
```

Это значит: **один** `dif_injected` и **один** `flown` event на контакт — максимум. Но менеджер может назначать ДИФ и Вылет **сколько угодно раз** (новый цикл, повторное назначение). Unique index блокирует повторную запись → `UniqueViolationError` → `DifEventAlreadyExists` → trainee нажимает "Уколола" / "Улетела" и **ничего не происходит**.

### Как воспроизвести

1. Контакт уже имеет `dif_injected` event в базе (от старого бага S30 Bug 6, или от первого цикла)
2. Менеджер назначает ДИФ заново → `DIF_RESCHEDULED` event ✅
3. Менеджер открывает суб-карточку ДИФ → нажимает `🟢 Уколола` → календарь → выбирает дату
4. Сервис пытается записать `DIF_INJECTED` → unique constraint → **блокировка**
5. Handler ловит `DifEventAlreadyExists` → перерисовывает карточку без изменений
6. Trainee видит: ДИФ всё ещё активен, ничего не изменилось

То же самое для `flown` — повторный "Улетела" заблокирован.

### Фикс

**1. Migration** — удалить оба unique index:
```sql
-- NNN_drop_track_d_unique_indexes.sql
DROP INDEX IF EXISTS call_bot.idx_unique_dif_injected;
DROP INDEX IF EXISTS call_bot.idx_unique_flown;
```

**2. Service** — удалить `except UniqueViolationError` → `DifEventAlreadyExists` из:
- `dif_service.py::mark_dif_injected()` (строка 212-220)
- `dif_service.py::mark_flown()` (аналогичный блок)

**3. Handler** — удалить `except DifEventAlreadyExists` из:
- `dif_ok_picker.py::handle_dif_ok_save()` (строка 71-90)
- `fly_ok_picker.py` (аналогичный блок)

**4. Error class** — удалить `DifEventAlreadyExists` из `potential/errors.py` (строка 70) если больше нигде не используется.

### Полный flow ДИФ — entry → перенос → готово (10 экранов)

**Шаг 1 — Главная карточка (ДИФ не назначен):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟢 🌙 15 мая
  «Менструация ещё не началась.»
❌ 🔖 15 мая
  «Не отвечает на звонки.»

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │  ← trainee нажимает 💉 ДИФ (СИНЯЯ)
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

**Шаг 2 — Календарь (entry, сразу без суб-карточки):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

«Выбери дату»
📅 < Май 2026 >
...
┌─────────────────────────┐
│       ◀ Отмена          │
└─────────────────────────┘
```
Trainee выбирает 13 мая → `DIF_RESCHEDULED` event →

**Шаг 3 — Главная карточка (ДИФ назначен):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟢 🌙 15 мая
  «Менструация ещё не началась.»
❌ 🔖 15 мая
  «Не отвечает на звонки.»
🟠 💉 13 мая ⚠️ 2 дн. назад          ← ДИФ НАЗНАЧЕН (просрочен)

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │  ← 💉 ЗЕЛЁНАЯ (active), 🔖 КРАСНАЯ
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```
Trainee нажимает 💉 ДИФ →

**Шаг 4 — Суб-карточка ДИФ:**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

💉 13 мая ⚠️ 2 дн. назад

┌──────────────┬──────────────┐
│ 🟢 Уколола   │ 📅 Перенести │  ← trainee нажимает 📅 Перенести
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Отменить  │
└──────────────┴──────────────┘
```

**Шаг 5 — LLM экран (текст ввод):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

🟠 💉 13 мая ⚠️ 2 дн. назад

«Введите текст…»
┌─────────────────────────┐
│       ◀ Отмена          │
└─────────────────────────┘
```
Trainee пишет "Ожидаем ответа врача." → LLM нормализует →

**Шаг 6 — Календарь (stage 2, с accordion):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

🟠 💉 13 мая ⚠️ 2 дн. назад
  «Ожидаем ответа врача.»

«Выбери дату»
📅 < Май 2026 >
...
┌─────────────────────────┐
│       ◀ Отмена          │
└─────────────────────────┘
```
Trainee выбирает 20 мая → `DIF_RESCHEDULED` (новая дата + accordion) →

**Шаг 7 — Главная карточка (ДИФ перенесён):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟢 🌙 15 мая
  «Менструация ещё не началась.»
❌ 🔖 15 мая
  «Не отвечает на звонки.»
🟡 💉 20 мая через 5 дн.              ← дата обновилась
  «Ожидаем ответа врача.»              ← accordion от переноса

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │  ← 💉 ЗЕЛЁНАЯ
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```
Trainee нажимает 💉 ДИФ →

**Шаг 8 — Суб-карточка ДИФ (с accordion):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

💉 20 мая через 5 дн.
  «Ожидаем ответа врача.»

┌──────────────┬──────────────┐
│ 🟢 Уколола   │ 📅 Перенести │  ← trainee нажимает 🟢 Уколола
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Отменить  │
└──────────────┴──────────────┘
```

**Шаг 9 — Календарь (Уколола):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

💉 20 мая через 5 дн.
  «Ожидаем ответа врача.»

«Выбери дату»
📅 < Май 2026 >
...
┌─────────────────────────┐
│       ◀ Отмена          │
└─────────────────────────┘
```
Trainee выбирает 20 мая → `DIF_INJECTED` event →

**Шаг 10 — Главная карточка (ДИФ готово):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟢 🌙 15 мая
  «Менструация ещё не началась.»
❌ 🔖 15 мая
  «Не отвечает на звонки.»
🟢 💉 20 мая                          ← ДИФ ГОТОВО (зелёная)
  «Ожидаем ответа врача.»              ← accordion СОХРАНИЛСЯ от переноса

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │  ← 💉 СИНЯЯ (injected = не активен)
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

### Полный flow ДИФ — entry → сразу готово (6 экранов)

**Шаги 1-3** — те же что Flow 1 (entry → `DIF_RESCHEDULED` → главная с активным ДИФ)

**Шаг 4 — Суб-карточка ДИФ (без accordion):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

💉 13 мая ⚠️ 2 дн. назад

┌──────────────┬──────────────┐
│ 🟢 Уколола   │ 📅 Перенести │  ← trainee нажимает 🟢 Уколола
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Отменить  │
└──────────────┴──────────────┘
```

**Шаг 5 — Календарь → выбирает 15 мая → `DIF_INJECTED` →**

**Шаг 6 — Главная карточка (ДИФ готово, без accordion):**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟢 🌙 15 мая
  «Менструация ещё не началась.»
❌ 🔖 15 мая
  «Не отвечает на звонки.»
🟢 💉 15 мая                          ← ДИФ ГОТОВО (без accordion)

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪 Анализы   │
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │  ← 💉 СИНЯЯ
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

### Повторное назначение ДИФ после готово

Trainee нажимает 💉 ДИФ на шаге 10 (или 6) → **сразу календарь** (entry, как шаг 2) → новый `DIF_RESCHEDULED` → fold использует last-event-wins → новый цикл. **Без ограничений на количество циклов.**

### Files affected

| File | Change |
|---|---|
| `db/migrations/potential/NNN_drop_track_d_unique_indexes.sql` | **Новая migration**: `DROP INDEX IF EXISTS call_bot.idx_unique_dif_injected; DROP INDEX IF EXISTS call_bot.idx_unique_flown;` |
| `potential/services/dif_service.py` | `mark_dif_injected()`: удалить `except UniqueViolationError → DifEventAlreadyExists`. `mark_flown()`: то же самое. |
| `potential/features/.../handlers/track_d/dif_ok_picker.py` | `handle_dif_ok_save()`: удалить `except DifEventAlreadyExists` блок (строки 71-90) |
| `potential/features/.../handlers/track_d/fly_ok_picker.py` | Аналогично: удалить `except DifEventAlreadyExists` блок |
| `potential/errors.py` | Удалить `DifEventAlreadyExists` class (строка 70) если больше нигде не используется |
| Tests | Verify: повторный `DIF_INJECTED` для того же контакта проходит без ошибки. Повторный `FLOWN` тоже. |

### What stays unchanged
- Event types и payloads — не меняются
- Fold logic (`dif.py`) — не меняется (last-event-wins уже работает)
- Sub-card UI — не меняется
- Entry/reschedule/skip flows — не меняются

---

## Bug 4: LLM prompt — preserve details + increase short_* to 35 chars + domain glossary (moved from S26)

Целиком перенесено из `docs/plans/2026-05-13-phase-s26-design.md` §4 + новое дополнение: доменный словарь.

### Problem
1. LLM иногда теряет медицинские детали (названия лекарств, дозировки, инструкции врача) из `full_*` полей.
2. `short_*` ≤25 символов слишком мало — trainee не может отличить контакты в списке. 35 символов помещается в одну строку на 99% мобильных экранов (с обёрткой `«»` = 37 визуальных символов).
3. **НОВОЕ:** LLM не знает доменные термины. "ДИФ" → пишет "дифференциация" вместо "дифелин" (препарат). "Коки" → может написать "кокаин" вместо "КОК" (комбинированные оральные контрацептивы).

### Solution
1. Усилить правила 1 и 3 для контракта "never drop".
2. Увеличить лимит `short_*` с 25 до 35.
3. Обновить все 19 примеров.
4. **НОВОЕ:** Добавить доменный словарь (`DOMAIN GLOSSARY`) в `_SYSTEM_PROMPT_FULL` — список терминов которые LLM должен понимать правильно.

### Rule changes in `_SYSTEM_PROMPT_FULL`

**Rule 1 — add "never drop":**
```
1. Never ADD information that is not in the source text. Never DROP
   medical details from the source text. If something is unclear,
   write a faithful neutral interpretation; never invent diagnoses,
   names, dosages, or dates.
```

**Rule 2 — change limit 25 → 35:**
```
2. "short_*" must be ≤ 35 characters total ...
```

**Rule 3 — add sub-rule 3e (after 3d):**
```
  e) NEVER drop, paraphrase away, or merge distinct medical details.
     Drug names, dosages, frequencies, durations, test names,
     organ names, diagnoses, and doctor instructions MUST appear
     verbatim in "full_*". You may fix grammar, spelling, and
     punctuation; you may reorder for clarity; you MUST NOT
     delete any medical fact the trainee wrote. If unsure whether
     a detail is meaningful, keep it.
```

**НОВОЕ — Domain glossary (добавить в начало промпта после правил):**
```
DOMAIN GLOSSARY — these are medical / program terms the trainee uses.
Always use the correct expansion, never guess a different meaning:

| Term (trainee writes) | Correct meaning (RU) | Correct meaning (UZ) |
|---|---|---|
| ДИФ, диф | Диферелин, инъекция | Diferelin, in'ektsiya |
| Коки, коки, КОК | комбинированные оральные контрацептивы | kombinirlangan oral kontratseptivlar |
| ИМТ | индекс массы тела | tana massa indeksi |
| ТТГ | тиреотропный гормон | tireotrop gormon |
| ХГЧ | хорионический гонадотропин | xorionik gonadotropin |
| ЭКО | экстракорпоральное оплодотворение | ekstrakorporal urug'lantirish |
| сурмама | суррогатная мать | surrogat ona |
```

### Updated `short_ru` examples (all 19)

| # | Was (≤25) | Now (≤35) |
|---|---|---|
| A | `ТТГ + терапевт` | `эутирокс, терапевт, пересдача` (30) |
| B | `3 препарата на месяц` | `утрожестан, фолиевая, витамин D` (32) |
| C | `2 врача + гормоны` | `гинеколог, эндокринолог, гормоны` (34) |
| D | `свадьба сестры` | `свадьба сестры в Самарканде` (28) |
| E | `хламидиоз` | `хламидиоз, доксициклин 14 дней` (32) |
| F | `забыла паспорт` | `забыла паспорт, переоформит` (29) |
| 1 | `муж против` | `муж против программы` (21) |
| 2 | `побочки` | `тошнота и головокружение` (25) |
| 3 | `ребёнок болеет` | `ребёнок болеет, не с кем оставить` (34) |
| 4 | `хламидиоз` | `хламидиоз, доксициклин 14 дней` (32) |
| 5 | `поликистоз, ИМТ 36` | `поликистоз яичников, ИМТ 36` (29) |
| 6 | `+ витамин Д` | `пьёт витамин D, ещё месяц` (27) |
| 7 | `плохо переносила` | `бросила, таблетки горькие` (27) |
| 8 | `уехала к родне` | `уехала к родителям, Самарканд` (30) |
| 9 | `вернулась` | `вернулась, причина была работа` (31) |
| 10 | `муж без работы` | `муж потерял работу, переезжают` (31) |
| 11 | `не отвечает` | `не отвечает месяц, телефон выкл.` (33) |
| 12 | `сама написала` | `сама написала, готова снова` (29) |
| 13 | `плохо` | `плохо` (5) — edge case, no change |
| 14 | `муж против` | `муж против, не переносит лекарства` (35) |

All `short_uz` examples must also be updated to ≤35 chars with matching content.

### Files affected

| File | Change |
|---|---|
| `potential/services/llm_normalizer.py` | Update rules 1, 2, 3e in `_SYSTEM_PROMPT_FULL`. Add DOMAIN GLOSSARY block. Update all 19 `short_ru`/`short_uz` examples. Update `_SYSTEM_PROMPT_SHORT` limit. Update `_SHORT_MAX = 35`. |
| `potential/models/llm.py` | `Field(max_length=25)` → `Field(max_length=35)` on `short_ru`/`short_uz` |
| `libs/flows/text_input_llm.py` | `_MANUAL_SHORT_MAX = 20` → `_MANUAL_SHORT_MAX = 35` (or keep 20 if manual-only) |
| Tests | Run `scripts/probe_full_text_format_v2.py` before and after. Verify "ДИФ" → "дифелин", "коки" → "КОК", medical details preserved. |

### Validation
Run `scripts/probe_full_text_format_v2.py` before and after to verify:
- "ДИФ" → "Диферелин" (not "дифференциация")
- "коки" → "КОК" (not "кокаин" or other)
- Medical details preserved in `full_*`
- `short_*` ≤35 chars in all examples

---

## Bug 5: Нет popup-уведомления после "Улетела" + исправление названия Диферелин

### Проблема 1 — popup не появляется

После `🟢 Улетела` → календарь → выбор даты → `FLOWN` event → trainee видит список **без** toast-уведомления. Должна быть нотификация сверху экрана: `✈️ Улетела на программу` (пропадает через ~3 сек).

### Причина

`fly_ok_picker.py` строка 248: `on_date_selected` вызывает `handle_fly_ok_save()` **без** параметра `callback_answer`. Default = `None` → строка 139 `if callback_answer is not None` → False → popup не ставится.

`callback_answer` недоступен в calendar handler потому что `CallbackAnswerMiddleware(pre=True)` уже ответил на callback к моменту обработки. Для calendar-based flows нужно вызывать `cb.answer(text)` напрямую.

### Фикс

**ВАЖНО:** Нельзя просто вызвать `cb.answer()` после `handle_fly_ok_save()` — `CallbackAnswerMiddleware(pre=True)` уже ответил на callback до handler'а, повторный `cb.answer()` вернёт ошибку "query already answered".

Правильный способ (тот же паттерн что используется во всех handler'ах проекта с динамическим popup текстом):

1. Добавить `@flags.callback_answer(pre=False)` между `@parent.callback_query(...)` и `@inject` — middleware **не** будет авто-отвечать на этот handler
2. Добавить параметр `callback_answer: CallbackAnswer` в `on_date_selected`
3. Передать его в `handle_fly_ok_save(callback_answer=callback_answer)`
4. Строка 139 уже ставит `callback_answer.text = popup_flown()` → middleware ответит **после** handler'а с текстом toast

Промежуточные клики календаря (навигация ◀/▶ по месяцам) — `calendar.process_selection()` сам вызывает `cb.answer()` на них → не "зависнут".

Порядок декораторов КРИТИЧЕН: `@router` → `@flags` → `@inject` → `async def`.

```python
@parent.callback_query(
    StateFilter(FlyOkSG.waiting_date),
    CalendarCallback.filter(),
)
@flags.callback_answer(pre=False)      # ← НОВОЕ: не авто-отвечать
@inject
async def on_date_selected(
    cb: CallbackQuery,
    callback_data: CalendarCallback,
    state: FSMContext,
    callback_answer: CallbackAnswer,   # ← НОВОЕ: получаем объект
    marker: FromDishka[FlownMarker],
    ...
) -> None:
    ...
    await handle_fly_ok_save(
        ...,
        callback_answer=callback_answer,  # ← НОВОЕ: передаём
    )
```

Существующий `handle_fly_ok_save()` строка 140 уже ставит `callback_answer.text = MainCardTemplates.popup_joined_program_recorded()` → `✅ Записано в программу`. Заменить на новый метод с правильным текстом:
```python
@staticmethod
def popup_flown() -> str:
    return _t(
        ru="✈️ Улетела на программу",
        uz="✈️ Dasturga uchib ketdi",
    )
```
Popup должен быть **toast** (не alert): `cb.answer(text, show_alert=False)` — появляется сверху экрана и пропадает через ~3 секунды. `show_alert=True` показывает модальное окно с кнопкой OK — это НЕ то что нужно.

**Аналогичная проблема** может быть в `dif_ok_picker.py::on_date_selected` — проверить и починить там тоже если popup не передаётся.

### Проблема 2 — название препарата

В доменном словаре (Bug 4) было написано "дифелин". Правильное название: **Диферелин** (Diphereline, трипторелин). Это препарат для инъекций в гинекологии/репродуктологии.

### Исправление словаря (Bug 4)

| Term (trainee writes) | Correct meaning (RU) | Correct meaning (UZ) |
|---|---|---|
| ДИФ, диф | Диферелин, инъекция | Diferelin, in'ektsiya |

### Экран — после "Улетела" (как должно быть)

**Шаг 1 — Суб-карточка Вылет:**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

✈️ 10 июня через 27 дн.

┌──────────────┬──────────────┐
│ 🟢 Улетела   │ 📅 Перенести │  ← trainee нажимает 🟢 Улетела
├──────────────┼──────────────┤
│ ◀ Назад      │ ❌ Не улетела│
└──────────────┴──────────────┘
```

**Шаг 2 — Календарь:**
```
👩 Анора — пустая карточка
25 лет  📍 Ташкент

🎯 Сурмама

✈️ 10 июня через 27 дн.

«Выбери дату»
📅 < Июнь 2026 >
...
┌─────────────────────────┐
│       ◀ Отмена          │
└─────────────────────────┘
```
Trainee выбирает 10 июня → `FLOWN` event →

**Шаг 3 — Сразу СПИСОК + toast popup:**
```
┌─────────────────────────────────────┐
│ ✈️ Улетела на программу            │  ← toast сверху, пропадает ~3 сек
└─────────────────────────────────────┘

📋 Пт, 15 мая  11/11

1. Фотима — вылет назначен
   ↳ ✈️ 19 мая через 4 дн.
   «Ташкент—Москва UZ101»

2. Камола — золотой путь
   ...

[1] [2] [3] [4] [5]
[⏮] [◀] 1/3 [▶] [⏭]
[🔍 Фильтр] [🔄 Обновить]
[🔎 Поиск]
```

Контакт исчез из списка (status = in_program). Trainee продолжает работу.

### Files affected

| File | Change |
|---|---|
| `potential/.../handlers/track_d/fly_ok_picker.py` | `on_date_selected`: добавить `cb.answer(popup_flown())` после `handle_fly_ok_save()` |
| `potential/.../templates/main_card.py` | Новый метод `popup_flown()` → `✈️ Улетела на программу` / `✈️ Dasturga uchib ketdi` |
| `potential/.../handlers/track_d/dif_ok_picker.py` | Проверить и починить аналогичную проблему с popup в `on_date_selected` |
| `potential/services/llm_normalizer.py` | Словарь: "дифелин" → "Диферелин" |
| Tests | Verify popup text set after flown. Verify "ДИФ" → "Диферелин" in LLM output. |

---

## Spec sync

| File | Changes |
|---|---|
| `docs/potential/main-card.md` | Bug 1: accordion изоляция period/coke. Bug 2: кнопка `🌙💊` → подменю → `🌙 Месячные` / `💊 Коки`, полная таблица цветов, active_count считает 🌙 и 💊 отдельно |
| `docs/potential/dif-flow.md` | Bug 3: unique index удалён, повторное назначение ДИФ разрешено. Полный flow с экранами. |
| `docs/potential/flight-flow.md` | Bug 3: unique index удалён, повторный Вылет разрешён. |
| `docs/potential/llm-normalization.md` | Bug 4: 35-char limit, "never drop" rule, domain glossary (ДИФ, Коки, ИМТ, ТТГ, ХГЧ, ЭКО, сурмама) |

| File | Changes |
|---|---|
| `docs/potential/main-card.md` | Bug 1: accordion изоляция period/coke. Bug 2: кнопка `🌙💊` → подменю → `🌙 Месячные` / `💊 Коки`, полная таблица цветов, active_count считает 🌙 и 💊 отдельно |
