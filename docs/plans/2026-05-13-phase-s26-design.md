# Phase S26 — Попапы + UX-улучшения flow «В обзвон» и «В архив»

## Краткая сводка (читай ПЕРВЫМ)

**Суть:** кнопки `🗑 В архив` и `↩️ В обзвон` после успешного действия молча переходят на список без обратной связи. S26 добавляет popup-toast и улучшает UX обоих flow.

**Что делаем (оба flow — возврат И архив):**
1. Popup `🗑 Перемещена в архив` на success path архивации
2. Popup `↩️ Возвращена в обзвон` на success path возврата
3. Preconfirm (оба flow): показывать ТОЛЬКО последний негативный event (одну track line), не все track lines
4. Preconfirm (оба flow): убрать текст «Выбери причину:»
5. LLM ввод (оба flow): унифицированный prompt `«Введите текст…»` из `libs/templates/flows.py`
6. Confirmation (оба flow): expandable `<blockquote>` вместо кавычек `"причина"`
7. Удалить мёртвый код: `text_confirm()`, `text_llm_failed()`, `text_manual_prompt()` в обоих шаблонах (не используются — LLM Сохранить/Исправить уже убран в коде)
8. Sub-filter навигация: `◀ Назад` из sub-filter (💊/🌙/🧪/🥼/🤒/🥼🥼/✈️/💉) → возврат на фильтры (row 0 + row 1), НЕ на полный список
9. Новый sub-filter `🥼🥼 2-й врач` для TRACK_B (сейчас 🥼 объединяет 1-й и 2-й — разделить)
10. Подменю (🌙💊 и 🧪🥼🤒): убрать `✏️ Изменить`, `↩️ В обзвон`, `🗑 В архив` — оставить только кнопки действий + `◀ Назад`
11. Разделить `PeriodTrackState` на независимые state machines: `PeriodState` (месячные) + `CokeState` (коки). Визуально подменю 🌙💊 НЕ меняется, но внутри кода — два независимых объекта без cross-зависимостей

**Что НЕ делаем:**
- LLM prompt (35 символов, "never drop") — **уже реализовано** в предыдущих фазах
- Логику статуса hot/warm при возврате — **не трогаем**, текущая логика верная

**Зависимости:** нет. S26 не зависит от других фаз.

---

## Негативные events — какие track lines бывают при отказах

На главной карточке каждый отказ рисуется как track line с иконкой ❌ или 🔴.

**Track A:**
```
❌ 🌙 14 мая                          ← period_cancelled (месячные отменены)
  «совет с мамой»

❌ 💊 14 мая 7/21                     ← stopped_coke (бросила коки)
  «таблетки горькие»
```

**Track B:**
```
❌ 🧪 10 мая                          ← no_show (не пришла на анализы)
  «ребёнок болеет»

🔴 🥼 15 мая                          ← doctor_reject → ТОЛЬКО АРХИВ, не обзвон
  «поликистоз яичников, ИМТ 36»

🔴 🧪 10 мая                          ← ANALYSIS_RESULT(rejected) — не подходит по анализам
  «не подходит по анализам»

🔴 🧪 10 мая                          ← ANALYSIS_DONOR_RESULT(rejected) — донор не подходит
  «донор не подходит»

❌ 🤒 10 июн.                         ← not_treated (не лечится)
  «бросила, таблетки горькие»
```

**Track C:**
```
❌ 🔖 14 мая                          ← other_cancelled (другое отменено)
  «совет с мамой»
```

**Track D:**
```
❌ 💉 20 мая                          ← DIF_SKIPPED (ДИФ пропущен)
  «побоялась укола»

❌ ✈️ 25 мая                          ← NOT_FLOWN (не улетела)
  «мать заболела»
```

---

## Негативные events для `📋 Готовая` — сводная таблица

Кнопка `📋 Готовая` на preconfirm ищет **последний** негативный event из истории. Его `short_ru/short_uz` подставляется как готовая причина.

| Event / ReasonCode | Описание | Для «В обзвон»? | Для «В архив»? |
|---|---|---|---|
| `period_cancelled` | Месячные отменены | да ✅ | да ✅ |
| `stopped_coke` | Бросила коки | да ✅ | да ✅ |
| `no_show` | Не пришла на анализы | да ✅ | да ✅ |
| `not_treated` | Не лечится | да ✅ | да ✅ |
| `other_cancelled` | Другое отменено | да ✅ | да ✅ |
| `DIF_SKIPPED` | ДИФ пропущен | да ✅ | да ✅ |
| `NOT_FLOWN` | Не улетела | да ✅ | да ✅ |
| `ANALYSIS_RESULT(rejected)` | Не подходит по анализам | да ✅ | да ✅ |
| `ANALYSIS_DONOR_RESULT(rejected)` | Донор не подходит | да ✅ | да ✅ |
| `doctor_reject` | Врач не взял | **нет** — режим REJECTED, `↩️` заблокирован | **не через `📋 Готовая`** — отдельный режим REJECTED |
| `period_started` | Месячные начались | нет — успех | нет — успех |
| `coke_course_finished` | Коки закончены | нет — успех | нет — успех |
| `done` | Другое выполнено | нет — успех | нет — успех |

---

## Flow «↩️ В обзвон» — полные экраны

### Сценарий A — есть негативный event (бросила коки)

**Шаг 1 — Главная карточка**

```
Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟢 🌙 10 мая
❌ 💊 14 мая 7/21
  «бросила, таблетки горькие»

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪🥼🤒      │
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │  ← СИНИЕ (ничего активного)
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

Trainee нажимает `↩️ В обзвон`.

**Шаг 2 — Preconfirm (выбор причины)**

Sub-card header (короткий: имя + возраст/город + программа). Показывается ТОЛЬКО последний негативный event — одна track line. Текста «Выбери причину:» нет.

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21
  «бросила, таблетки горькие»

↩️ В обзвон

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 СИНЯЯ (есть neg event)
├──────────────┴──────────────┤
│          ◀ Назад            │
└─────────────────────────────┘
```

- `📋 Готовая` — СИНЯЯ если есть негативный event, КРАСНАЯ если нет
- Нажатие КРАСНОЙ `📋 Готовая` → popup `⚠️ Нет готовой причины в истории`
- `✏️ Своя` — всегда СИНЯЯ, переход к LLM вводу
- `◀ Назад` — возврат на главную карточку

Trainee нажимает `📋 Готовая`.

**Шаг 3 — Confirmation**

Причина показывается в `<blockquote expandable>` (accordion, обозначается ▶).

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21
▶ бросила, таблетки горькие

↩️ Вернуть в обзвон?

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

- `✅ Да` — выполняет возврат, переход на список с popup
- `❌ Нет` — возврат на preconfirm

Trainee нажимает `✅ Да`.

**Шаг 4 — Список + popup**

Экран переходит на список контактов. Telegram показывает popup-toast ~3 секунды.

```
┌─────────────────────────────────────────┐
│  ↩️ Возвращена в обзвон                 │  ← popup ~3 сек
└─────────────────────────────────────────┘

1. Фотима — вылет назначен
   ↳ 🟡 ✈️ 19 мая через 2 дн.
...
```

Контакт Каримова **исчезла** из списка менеджера (`assigned_to = NULL`).

---

### Сценарий B — нет негативного event (менеджер решил вернуть сам)

**Шаг 1 — Главная карточка**

```
Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟡 🌙 20 мая через 5 дн.

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪🥼🤒      │  ← 🌙💊 ЗЕЛЁНАЯ
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │  ← 🔖 КРАСНАЯ
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │  ← КРАСНЫЕ (есть активное)
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

Trainee нажимает `↩️ В обзвон`.

**Шаг 2 — Preconfirm**

Нет негативных events → нет track line. `📋 Готовая` красная.

```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама

↩️ В обзвон

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 КРАСНАЯ (нет neg event)
├──────────────┴──────────────┤   popup: ⚠️ Нет готовой причины
│          ◀ Назад            │
└─────────────────────────────┘
```

Trainee нажимает `✏️ Своя`.

**Шаг 3 — LLM текст**

Унифицированный prompt `«Введите текст…»` (из `libs/templates/flows.py`).

```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама

↩️ В обзвон

«Введите текст…»

┌─────────────────────────────┐
│          ◀ Отмена           │
└─────────────────────────────┘
```

Trainee пишет: `муж против`

LLM нормализует → `муж против программы`. **Шага подтверждения LLM (Сохранить/Исправить) НЕТ** — сразу переход к confirmation.

**Шаг 4 — Confirmation**

```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама

↩️ Вернуть в обзвон?

▶ муж против программы

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

Trainee нажимает `✅ Да`.

**Шаг 5 — Список + popup**

```
┌─────────────────────────────────────────┐
│  ↩️ Возвращена в обзвон                 │  ← popup ~3 сек
└─────────────────────────────────────────┘

1. Фотима — вылет назначен
   ↳ 🟡 ✈️ 19 мая через 2 дн.
...
```

---

## Flow «🗑 В архив» — полные экраны

### Причины архивации

6 кнопок на preconfirm. 4 из них — «красные» когда условие НЕ выполнено (popup предупреждает, но нажать МОЖНО):

| Кнопка | Причина | СИНЯЯ когда | КРАСНАЯ когда (popup) |
|---|---|---|---|
| `📋 Готовая` | Последний негативный event | Есть neg event | Нет → `⚠️ Нет готовой причины в истории` |
| `✏️ Своя` | Своя причина через LLM | Всегда СИНЯЯ | — |
| `👴 Возраст` | Слишком молодая/старая | Возраст вне нормы | В норме → `⚠️ Возраст в норме` |
| `✂️ Кесарево` | ≥2 кесаревых | ≥2 | <2 → `⚠️ Меньше 2 кесаревых` |
| `👶 Без детей` | Нет детей | `children_count=0` | Есть дети → `⚠️ Есть дети` |
| `◀ Назад` | Вернуться на карточку | Всегда СИНЯЯ | — |

**Особый случай — `doctor_rejected` (🔴 🥼 врач не взял):**

Это НЕ кнопка на preconfirm, а отдельный **режим карточки** `REJECTED`. Когда врач отказал:
- Все кнопки на главной карточке КРАСНЫЕ
- `↩️ В обзвон` — КРАСНАЯ, при нажатии popup `⚠️ Нельзя вернуть — врач запретил, только в архив`
- `🗑 В архив` — **СИНЯЯ** (ожидаемое действие)

### Правила цветов sub-card архива

| Кнопка | СИНЯЯ | КРАСНАЯ (popup) |
|---|---|---|
| `📋 Готовая` | Есть neg event | Нет → `⚠️ Нет готовой причины в истории` |
| `✏️ Своя` | Всегда | Никогда |
| `👴 Возраст` | Возраст вне нормы | В норме → `⚠️ Возраст в норме` |
| `✂️ Кесарево` | ≥2 кесаревых | <2 → `⚠️ Меньше 2 кесаревых` |
| `👶 Без детей` | `children_count = 0` | Есть дети → `⚠️ Есть дети` |
| `◀ Назад` | Всегда | Никогда |

**Sub-card архива — вариант 1 (есть neg event, возраст в норме, <2 кесаревых, есть дети):**

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21
  «бросила, таблетки горькие»

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 СИНЯЯ, ✏️ СИНЯЯ
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← обе КРАСНЫЕ
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← ◀ СИНЯЯ, 👶 КРАСНАЯ
└──────────────┴──────────────┘
```

**Sub-card архива — вариант 2 (нет neg event, возраст 42, ≥2 кесаревых, нет детей):**

```
👩 Саида
42 года  📍 Ташкент

🎯 Сурмама

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 КРАСНАЯ, ✏️ СИНЯЯ
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← обе СИНИЕ
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← обе СИНИЕ
└──────────────┴──────────────┘
```

**Sub-card архива — вариант 3 (doctor_rejected, возраст в норме, <2 кесаревых, есть дети):**

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🔴 🥼 15 мая
  «поликистоз яичников, ИМТ 36»

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 СИНЯЯ (есть neg event)
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← обе КРАСНЫЕ
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← ◀ СИНЯЯ, 👶 КРАСНАЯ
└──────────────┴──────────────┘
```

---

### Сценарий C — архив при doctor_rejected

**Шаг 1 — Главная карточка (режим REJECTED)**

Все кнопки КРАСНЫЕ кроме `🗑 В архив` (СИНЯЯ — ожидаемое действие). `↩️ В обзвон` заблокирован popup'ом.

```
Каримова Саида
29 лет  📍 Ташкент
📏 165/58 (ИМТ 21)
🩸 II(+)  👶 1

📞 +998901110001⭐️🔮🟢
@anora_empty

🎯 Сурмама

🟢 🧪 10 мая
🔴 🥼 15 мая
  «поликистоз яичников, ИМТ 36»

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪🥼🤒      │  ← обе КРАСНЫЕ (doctor_rejected)
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │  ← обе КРАСНЫЕ
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │  ← ✈️ КРАСНАЯ
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │  ← ↩️ КРАСНАЯ, 🗑 СИНЯЯ
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

- Нажатие `↩️ В обзвон` → popup `⚠️ Нельзя вернуть — врач запретил, только в архив`
- Trainee нажимает `🗑 В архив`

**Шаг 2 — Preconfirm архива**

Sub-card header. Показывается ТОЛЬКО последний негативный event — одна track line (🔴 🥼). НЕ показывается 🟢 🧪.

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🔴 🥼 15 мая
  «поликистоз яичников, ИМТ 36»

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 СИНЯЯ (есть neg event)
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← обе КРАСНЫЕ (в норме)
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← ◀ СИНЯЯ, 👶 КРАСНАЯ (есть дети)
└──────────────┴──────────────┘
```

Trainee нажимает `📋 Готовая`.

**Шаг 3 — Confirmation**

Причина в `<blockquote expandable>`.

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🔴 🥼 15 мая
▶ поликистоз яичников, ИМТ 36

🗑 Архивировать?

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

- `✅ Да` — выполняет архивацию, переход на список с popup
- `❌ Нет` — возврат на preconfirm

Trainee нажимает `✅ Да`.

**Шаг 4 — Список + popup**

```
┌─────────────────────────────────────────┐
│  🗑 Перемещена в архив                  │  ← popup ~3 сек
└─────────────────────────────────────────┘

1. Фотима — вылет назначен
   ↳ 🟡 ✈️ 19 мая через 2 дн.
...
```

Контакт Каримова **удалена** из `contacts`, скопирована в `contacts_trash` (тот же `id`). `candidate_events` сохранены.

---

### Сценарий D — обычная архивация (бросила коки)

**Шаг 1 — Главная карточка**

```
Зулфия
29 лет  📍 Ташкент
📏 160/55 (ИМТ 21)
🩸 III(+)  👶 2

📞 +998901110002⭐️🔮🟢

🎯 Сурмама

🟢 🌙 10 мая
❌ 💊 14 мая 7/21
  «таблетки горькие»

┌──────────┬──────────────┐
│ 🌙💊     │ 🧪🥼🤒      │
├──────────┼──────────────┤
│ 🔖 Другое│ 💉 ДИФ       │
├──────────┼──────────────┤
│ ✈️ Вылет │ ✏️ Изменить  │
├──────────┼──────────────┤
│ ↩️ В обзвон│ 🗑 В архив │  ← СИНИЕ (ничего активного)
├──────────┴──────────────┤
│       ◀ К списку        │
└─────────────────────────┘
```

Trainee нажимает `🗑 В архив`.

**Шаг 2 — Preconfirm архива**

ТОЛЬКО последний негативный event — ❌ 💊. НЕ показывается 🟢 🌙.

```
👩 Зулфия
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21
  «таблетки горькие»

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 СИНЯЯ (есть neg event)
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← обе КРАСНЫЕ (в норме, <2)
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← ◀ СИНЯЯ, 👶 КРАСНАЯ (есть дети)
└──────────────┴──────────────┘
```

Trainee нажимает `📋 Готовая`.

**Шаг 3 — Confirmation**

```
👩 Зулфия
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21
▶ таблетки горькие

🗑 Архивировать?

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

Trainee нажимает `✅ Да`.

**Шаг 4 — Список + popup**

```
┌─────────────────────────────────────────┐
│  🗑 Перемещена в архив                  │  ← popup ~3 сек
└─────────────────────────────────────────┘

1. Фотима — вылет назначен
   ↳ 🟡 ✈️ 19 мая через 2 дн.
...
```

Контакт Зулфия **удалена** из `contacts`, скопирована в `contacts_trash` (тот же `id`). `candidate_events` сохранены.

---

### Сценарий E — архив через `📋 Готовая` (есть neg event)

**Шаг 1 — Preconfirm**

```
👩 Зулфия
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21
  «таблетки горькие»

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 СИНЯЯ (есть neg event)
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← обе КРАСНЫЕ (в норме, <2)
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← ◀ СИНЯЯ, 👶 КРАСНАЯ (есть дети)
└──────────────┴──────────────┘
```

Trainee нажимает `📋 Готовая`. Причина берётся из последнего neg event: `«таблетки горькие»`.

**Шаг 2 — Confirmation**

Причина в `<blockquote expandable>` (accordion, ▶).

```
👩 Зулфия
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21
▶ таблетки горькие

🗑 Архивировать?

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

- `✅ Да` — архивирует, переход на список с popup
- `❌ Нет` — возврат на preconfirm

Trainee нажимает `✅ Да`.

**Шаг 3 — Список + popup**

```
┌─────────────────────────────────────────┐
│  🗑 Перемещена в архив                  │  ← popup ~3 сек
└─────────────────────────────────────────┘

1. Фотима — вылет назначен
   ↳ 🟡 ✈️ 19 мая через 2 дн.
...
```

---

### Сценарий F — архив через `✏️ Своя` (ручной ввод причины)

**Шаг 1 — Preconfirm** — как сценарий E.

Trainee нажимает `✏️ Своя`.

**Шаг 2 — LLM текст**

Унифицированный prompt `«Введите текст…»` (из `libs/templates/flows.py`).

```
👩 Зулфия
29 лет  📍 Ташкент

🎯 Сурмама

🗑 В архив

«Введите текст…»

┌─────────────────────────────┐
│          ◀ Отмена           │
└─────────────────────────────┘
```

Trainee пишет: `переехала в Россию`

LLM нормализует → `переехала в Россию`. **Шага подтверждения LLM (Сохранить/Исправить) НЕТ** — сразу confirmation.

**Шаг 3 — Confirmation**

```
👩 Зулфия
29 лет  📍 Ташкент

🎯 Сурмама

🗑 Архивировать?

▶ переехала в Россию

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

Trainee нажимает `✅ Да`.

**Шаг 4 — Список + popup**

```
┌─────────────────────────────────────────┐
│  🗑 Перемещена в архив                  │  ← popup ~3 сек
└─────────────────────────────────────────┘

1. Фотима — вылет назначен
   ↳ 🟡 ✈️ 19 мая через 2 дн.
...
```

---

### Сценарий G — архив через `👴 Возраст` (авто-критерий)

Контакту 42 года (вне нормы), нет neg events.

**Шаг 1 — Preconfirm**

```
👩 Мадина
42 года  📍 Самарканд

🎯 Сурмама

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 КРАСНАЯ (нет neg event), ✏️ СИНЯЯ
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← 👴 СИНЯЯ (42 — вне нормы), ✂️ КРАСНАЯ (<2)
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← ◀ СИНЯЯ, 👶 КРАСНАЯ (есть дети)
└──────────────┴──────────────┘
```

Trainee нажимает `👴 Возраст`. Причина фиксированная: `«Возраст»` / `«Yosh»`.

**Шаг 2 — Confirmation**

```
👩 Мадина
42 года  📍 Самарканд

🎯 Сурмама

🗑 Архивировать?

▶ Возраст

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

Trainee нажимает `✅ Да`.

**Шаг 3 — Список + popup**

```
┌─────────────────────────────────────────┐
│  🗑 Перемещена в архив                  │  ← popup ~3 сек
└─────────────────────────────────────────┘
```

---

### Сценарий H — архив через `✂️ Кесарево` (авто-критерий)

Контакт с ≥2 кесаревыми.

**Шаг 1 — Preconfirm**

```
👩 Нодира
30 лет  📍 Бухара

🎯 Сурмама

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 КРАСНАЯ (нет neg event), ✏️ СИНЯЯ
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← 👴 КРАСНАЯ (в норме), ✂️ СИНЯЯ (≥2)
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← ◀ СИНЯЯ, 👶 КРАСНАЯ (есть дети)
└──────────────┴──────────────┘
```

Trainee нажимает `✂️ Кесарево`. Причина фиксированная: `«Кесарево»` / `«Kesarcha»`.

**Шаг 2 — Confirmation**

```
👩 Нодира
30 лет  📍 Бухара

🎯 Сурмама

🗑 Архивировать?

▶ Кесарево

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

Trainee нажимает `✅ Да`.

**Шаг 3 — Список + popup**

```
┌─────────────────────────────────────────┐
│  🗑 Перемещена в архив                  │  ← popup ~3 сек
└─────────────────────────────────────────┘
```

---

### Сценарий I — архив через `👶 Без детей` (авто-критерий)

Контакт с `children_count = 0`.

**Шаг 1 — Preconfirm**

```
👩 Гулноза
25 лет  📍 Фергана

🎯 Сурмама

🗑 Архив

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │  ← 📋 КРАСНАЯ (нет neg event), ✏️ СИНЯЯ
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │  ← 👴 КРАСНАЯ (в норме), ✂️ КРАСНАЯ (<2)
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │  ← ◀ СИНЯЯ, 👶 СИНЯЯ (нет детей)
└──────────────┴──────────────┘
```

Trainee нажимает `👶 Без детей`. Причина фиксированная: `«Без детей»` / `«Bolalar yo'q»`.

**Шаг 2 — Confirmation**

```
👩 Гулноза
25 лет  📍 Фергана

🎯 Сурмама

🗑 Архивировать?

▶ Без детей

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

Trainee нажимает `✅ Да`.

**Шаг 3 — Список + popup**

```
┌─────────────────────────────────────────┐
│  🗑 Перемещена в архив                  │  ← popup ~3 сек
└─────────────────────────────────────────┘
```

---

## Popup-toast — шаблоны

| Шаблон | ru | uz |
|---|---|---|
| `popup_archived()` | `🗑 Перемещена в архив` | `🗑 Arxivga ko'chirildi` |
| `popup_returned_to_queue()` | `↩️ Возвращена в обзвон` | `↩️ Qo'ng'iroqqa qaytarildi` |

Паттерн добавления (эталон — `popup_flown()` в `fly_ok_picker.py`):
```python
fire_and_forget_list_render(bot, telegram_id, page_data, msg_id=entry_msg_id)
if callback_answer is not None:
    callback_answer.text = MainCardTemplates.popup_archived()  # или popup_returned_to_queue()
```

---

## Бизнес-логика: что происходит с контактом

### При возврате в обзвон (`↩️ В обзвон`)

Контакт **остаётся** в таблице `contacts`. Меняются поля:

| Поле | Значение | Зачем |
|---|---|---|
| `status` | `hot` или `warm` | По диспозиции из обзвона (см. таблицу ниже) |
| `assigned_to` | `NULL` | Менеджер отвязывается |
| `assigned_at` | `NULL` | Дата назначения стирается |
| `available_from` | `today + 30 дней` | Контакт доступен через месяц |

**Маппинг диспозиции → статус** (функция `_resolve_status_from_last_added` в `callback_service.py`):

| Диспозиция при обзвоне | Статус при возврате |
|---|---|
| `wants_program` | `hot` |
| `manually_added` | `hot` |
| `thinking` | `warm` |
| Неизвестная / отсутствует | `hot` (fallback) |

Логика: ищет **последний** event `added_to_pipeline` в `candidate_events`, берёт `payload.disposition` и маппит. `wants_program` = девушка хочет → hot. `manually_added` = менеджер добавил вручную через webapp → hot. `thinking` = думает → warm.

**Эту логику S26 НЕ меняет.**

### При архивации (`🗑 В архив`)

Контакт **удаляется** из `contacts`. Атомарно в одной транзакции:

1. INSERT event `contact_archived` в `candidate_events`
2. UPDATE `contacts SET status = 'archived'`
3. Копия контакта в `contacts_trash` + телефоны в `contact_phones_trash`
4. DELETE оригинала из `contacts`

`contacts_trash.id` = оригинальный `contacts.id` (миграция 005 сохраняет ID). `candidate_events` **сохраняются** (нет CASCADE на `contact_id`) — история действий менеджера доступна для аналитики. Можно JOIN'ить `contacts_trash.id ↔ candidate_events.contact_id`.

### При `✈️ Улетела на программу`

`status = 'in_program'`, `in_program_at = now()`. `assigned_to` **остаётся** — менеджер остаётся привязан к контакту.

---

## СЕЙЧАС vs ДОЛЖНО БЫТЬ (точное сравнение)

### Preconfirm — ВОЗВРАТ (`↩️ В обзвон`)

**СЕЙЧАС** (код: `return_flow.py::enter_return_flow`):
```
👩 Саида                              ← subcard header (имя + возраст/город)
29 лет  📍 Ташкент

🎯 Сурмама                            ← программа

↩️ В обзвон                           ← preconfirm_prompt()

Выбери причину:                        ← ← ← УБРАТЬ

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │
├──────────────┴──────────────┤
│          ◀ Назад            │
└─────────────────────────────┘
```
Track lines НЕ показываются. Neg event НЕ показывается.

**ДОЛЖНО БЫТЬ:**
```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21                      ← ← ← ДОБАВИТЬ: последний neg event (одна track line)
  «таблетки горькие»                   ← ← ← ДОБАВИТЬ: short текст neg event

↩️ В обзвон                           ← оставить

                                       ← «Выбери причину:» УБРАНА

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │
├──────────────┴──────────────┤
│          ◀ Назад            │
└─────────────────────────────┘
```
Если нет neg event → track line не показывается (пустое место).

### Preconfirm — АРХИВ (`🗑 В архив`)

**СЕЙЧАС** (код: `archive_flow.py::enter_archive_flow`):
```
👩 Саида                              ← subcard header
29 лет  📍 Ташкент

🎯 Сурмама

🗑 Архив                               ← preconfirm_prompt()

Выбери причину:                        ← ← ← УБРАТЬ

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │
└──────────────┴──────────────┘
```
Track lines НЕ показываются. Neg event НЕ показывается.

**ДОЛЖНО БЫТЬ:**
```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21                      ← ← ← ДОБАВИТЬ: последний neg event
  «таблетки горькие»                   ← ← ← ДОБАВИТЬ: short текст

🗑 Архив                               ← оставить

                                       ← «Выбери причину:» УБРАНА

┌──────────────┬──────────────┐
│ 📋 Готовая    │ ✏️ Своя      │
├──────────────┼──────────────┤
│ 👴 Возраст   │ ✂️ Кесарево  │
├──────────────┼──────────────┤
│ ◀ Назад      │ 👶 Без детей │
└──────────────┴──────────────┘
```

### Confirmation — ОБА flow

**СЕЙЧАС** (код: `_show_confirmation` в обоих flow):
```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама

↩️ Вернуть в обзвон?                   (или 🗑 Архивировать?)

"таблетки горькие"                     ← причина в КАВЫЧКАХ

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```
Текст: `f'{header}\n\n{prompt}\n\n"{reason}"'` — кавычки вокруг причины.

**ДОЛЖНО БЫТЬ:**
```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама

❌ 💊 14 мая 7/21                      ← ← ← ДОБАВИТЬ: track line neg event (если 📋 Готовая)
▶ таблетки горькие                     ← ← ← ЗАМЕНИТЬ: <blockquote expandable> вместо кавычек

↩️ Вернуть в обзвон?                   (или 🗑 Архивировать?)

┌──────────────┬──────────────┐
│ ✅ Да         │ ❌ Нет       │
└──────────────┴──────────────┘
```

### LLM ввод — ОБА flow

**СЕЙЧАС** (код: `text_prompt()` в `callback_flow.py` и `archive_flow.py`):
```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама

↩️ В обзвон                            (или 🗑 В архив)

Напиши причину                         ← ← ← кастомный текст

┌─────────────────────────────┐
│          ◀ Отмена           │
└─────────────────────────────┘
```

**ДОЛЖНО БЫТЬ:**
```
👩 Саида
29 лет  📍 Ташкент

🎯 Сурмама                            ← программа: «Сурмама» или «Сурмама + донор» или пусто (нет программы)

↩️ В обзвон                            (или 🗑 В архив)

«Введите текст…»                      ← ← ← унифицированный prompt из libs/templates/flows.py

┌─────────────────────────────┐
│          ◀ Отмена           │
└─────────────────────────────┘
```

### LLM после нормализации — ОБА flow

**СЕЙЧАС:** `on_input_save` → LLM нормализует → **сразу** `_show_confirmation()`. Шага Сохранить/Исправить **УЖЕ НЕТ** в коде (правильно).

`text_confirm()`, `text_llm_failed()`, `text_manual_prompt()` в шаблонах обоих flow — **мёртвый код**, не вызывается. Удалить.

### Popup на success — ОБА flow

**СЕЙЧАС:** после `fire_and_forget_list_render()` popup **НЕТ** — молчаливый переход на список.

**ДОЛЖНО БЫТЬ:**
```python
if callback_answer is not None:
    callback_answer.text = MainCardTemplates.popup_archived()       # архив
    callback_answer.text = MainCardTemplates.popup_returned_to_queue()  # возврат
```

---

## Разделение PeriodTrackState → PeriodState + CokeState

### Проблема (СЕЙЧАС)

`PeriodTrackState` — одна state machine с двумя перемешанными подсистемами: `period_kind` (месячные) и `coke_kind` (коки). Зависимости в `compute_track_a()` (`period.py`):

1. `ACTION_SCHEDULED(kind=coke_course)` → ставит `period_kind=STARTED` (строка 127-128). Начало коки **принудительно** помечает период как STARTED
2. `ACTION_COMPLETED(coke_course_finished)` → ставит `period_kind=STARTED` (строка 206). Коки закончились, период остаётся STARTED
3. `ACTION_SCHEDULED(kind=period_waiting)` → обнуляет `coke_event_id = None` (строка 105). Новый период ожидания **сбрасывает** привязку к коки

Для сравнения: `DifTrackState` тоже хранит ДИФ + Вылет в одном объекте, но в `compute_track_d()` они **не влияют друг на друга**. Каждый обрабатывает свои event types независимо.

### Решение (ДОЛЖНО БЫТЬ)

Разделить `PeriodTrackState` на два **полностью независимых** state:

**`PeriodState`** (только месячные):
```python
@dataclass(frozen=True, slots=True)
class PeriodState:
    kind: PeriodKind = PeriodKind.EMPTY
    expected: date | None = None
    overdue_days: int = 0
    extension_count: int = 0
    waiting_event_id: int | None = None
    period_date: date | None = None
    closed_at: date | None = None
    closed_reason_code: str | None = None
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""
    full_ru: str = ""
    full_uz: str = ""
```

**`CokeState`** (только коки):
```python
@dataclass(frozen=True, slots=True)
class CokeState:
    kind: CokeKind = CokeKind.EMPTY
    coke_start: date | None = None
    coke_day: int = 0
    coke_event_id: int | None = None
    closed_at: date | None = None
    coke_total_days: int = 0
    closed_reason_code: str | None = None
    closed_reason_ru: str = ""
    closed_reason_uz: str = ""
    extension_count: int = 0
    full_ru: str = ""
    full_uz: str = ""
```

### Что менять в `compute_track_a` (`period.py`)

Разделить на `compute_period(events)` → `PeriodState` и `compute_coke(events)` → `CokeState`. Каждая функция обрабатывает ТОЛЬКО свои event types:

**`compute_period`** реагирует на:
- `ACTION_SCHEDULED(kind=period_waiting)` → `PeriodKind.WAITING`
- `ACTION_EXTENDED` (с `previous_event_id` в chain) → продление
- `ACTION_COMPLETED(period_started)` → `PeriodKind.STARTED`
- `ACTION_CANCELLED(period_cancelled)` → `PeriodKind.CANCELLED`

**`compute_coke`** реагирует на:
- `ACTION_SCHEDULED(kind=coke_course)` → `CokeKind.ACTIVE`
- `COKE_EXTENDED` → продление
- `ACTION_COMPLETED(coke_course_finished)` → `CokeKind.FINISHED`
- `ACTION_CANCELLED(stopped_coke)` → `CokeKind.STOPPED`

**Ключевое изменение:** `ACTION_SCHEDULED(coke_course)` **НЕ** ставит `period_kind=STARTED`. `ACTION_SCHEDULED(period_waiting)` **НЕ** обнуляет `coke_event_id`.

### Файлы для рефакторинга (43 файла)

**Модели:**
- `potential/models/track_state.py` — разделить `PeriodTrackState` на `PeriodState` + `CokeState`
- `potential/models/card_data.py` — `track_a: PeriodTrackState` → `period: PeriodState` + `coke: CokeState`
- `potential/models/list_page.py` — `CandidateRow.track_a` → `.period` + `.coke`
- `potential/models/__init__.py` — обновить экспорты

**Track state compute:**
- `potential/services/track_state/period.py` — разделить `compute_track_a` на `compute_period` + `compute_coke`
- `potential/services/track_state/__init__.py` — обновить экспорты
- `potential/services/track_state/card_mode.py` — `track_a` → `period` + `coke`
- `potential/services/track_state/filter_predicates.py` — `row.track_a.coke_kind` → `row.coke.kind`
- `potential/services/track_state/priority.py` — `group_for_track("A")` → отдельно для period + coke
- `potential/services/track_state/sort_key.py` — обновить ссылки

**Services:**
- `potential/services/card_service.py` — `compute_track_a` → `compute_period` + `compute_coke`
- `potential/services/list_service.py` — обновить ссылки
- `potential/services/filter_counts_service.py` — обновить ссылки

**Handlers (Track A):**
- `potential/features/potential_pipeline/handlers/card.py` — dispatch `PERIOD` / `PERIOD_MENU`
- `potential/features/potential_pipeline/handlers/track_a/dispatcher.py` — `card.track_a` → `card.period` / `card.coke`
- `potential/features/potential_pipeline/handlers/track_a/coke_extend_flow.py`
- `potential/features/potential_pipeline/handlers/track_a/coke_finish_picker.py`
- `potential/features/potential_pipeline/handlers/track_a/coke_start_picker.py`
- `potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py`
- `potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py`
- `potential/features/potential_pipeline/handlers/track_a/period_reschedule_flow.py`
- `potential/features/potential_pipeline/handlers/track_a/period_started_picker.py`
- `potential/features/potential_pipeline/handlers/track_a/sub_card_buttons.py`

**Handlers (other tracks that read track_a):**
- `potential/features/potential_pipeline/handlers/finale/dispatcher.py`
- `potential/features/potential_pipeline/handlers/track_c/dispatcher.py`
- `potential/features/potential_pipeline/handlers/track_d/dif_ok_picker.py`
- `potential/features/potential_pipeline/handlers/track_d/fly_ok_picker.py`

**Render:**
- `potential/features/potential_pipeline/render/main_card.py` — `card.track_a` → `card.period` / `card.coke`
- `potential/features/potential_pipeline/render/sub_period.py`
- `potential/features/potential_pipeline/render/sub_coke.py`
- `potential/features/potential_pipeline/render/sub_track_a_menu.py`
- `potential/features/potential_pipeline/render/track_a_line.py`
- `potential/features/potential_pipeline/render/track_a_list_line.py`
- `potential/features/potential_pipeline/render/formatting.py`
- `potential/features/potential_pipeline/render/idle_line.py`
- `potential/features/potential_pipeline/render/flow_screen.py`
- `potential/features/potential_pipeline/render/track_line.py`

**Templates:**
- `potential/features/potential_pipeline/templates/main_card.py`

### Точный код: `compute_period` (НОВЫЙ — заменяет часть `compute_track_a`)

```python
_PERIOD_SCHEDULED_KINDS: Final[frozenset[str]] = frozenset({"period_waiting"})
_PERIOD_REASON_CODES: Final[frozenset[str]] = frozenset({
    ReasonCode.PERIOD_STARTED.value,
    ReasonCode.PERIOD_CANCELLED.value,
})

def _is_period_event(event: CandidateEvent) -> bool:
    p = event.payload
    et = event.event_type
    if et == EventType.ACTION_SCHEDULED:
        return p.get("kind") in _PERIOD_SCHEDULED_KINDS
    if et in (EventType.ACTION_COMPLETED, EventType.ACTION_CANCELLED):
        return p.get("reason_code") in _PERIOD_REASON_CODES
    return et == EventType.ACTION_EXTENDED  # chain-filtered inside fold

def compute_period(events: Iterable[CandidateEvent], *, now: date) -> PeriodState:
    track_events = [e for e in events if _is_period_event(e)]
    if not track_events:
        return PeriodState()

    state = PeriodState()
    waiting_event_id: int | None = None
    waiting_chain_ids: set[int] = set()
    extension_count = 0
    expected: date | None = None
    period_date: date | None = None
    full_ru = ""
    full_uz = ""

    for ev in track_events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED and p.get("kind") == "period_waiting":
            waiting_event_id = ev.id
            waiting_chain_ids = {ev.id}
            extension_count = 0
            expected = date.fromisoformat(str(p["expected_date"]))
            period_date = None
            full_ru = ""
            full_uz = ""
            state = PeriodState(
                kind=PeriodKind.WAITING,
                expected=expected,
                waiting_event_id=waiting_event_id,
            )

        elif et == EventType.ACTION_EXTENDED:
            prev = p.get("previous_event_id")
            if prev in waiting_chain_ids and expected is not None:
                extension_count += 1
                waiting_chain_ids.add(ev.id)
                expected = date.fromisoformat(str(p["new_expected_date"]))
                full_ru = str(p.get("full_ru", ""))
                full_uz = str(p.get("full_uz", ""))
                state = PeriodState(
                    kind=PeriodKind.WAITING,
                    expected=expected,
                    extension_count=extension_count,
                    waiting_event_id=waiting_event_id,
                    full_ru=full_ru,
                    full_uz=full_uz,
                )

        elif et == EventType.ACTION_COMPLETED:
            rc = p.get("reason_code")
            if rc == ReasonCode.PERIOD_STARTED.value and waiting_event_id is not None:
                raw_pd = p.get("period_date")
                period_date = date.fromisoformat(str(raw_pd)) if raw_pd else expected
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0
                state = PeriodState(
                    kind=PeriodKind.STARTED,
                    period_date=period_date,
                    full_ru=full_ru,
                    full_uz=full_uz,
                )

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            if rc == ReasonCode.PERIOD_CANCELLED.value and waiting_event_id is not None:
                raw_cancel = p.get("cancel_date")
                closed_at = date.fromisoformat(str(raw_cancel)) if raw_cancel else ev.created_at.date()
                full_ru = str(p.get("full_ru", ""))
                full_uz = str(p.get("full_uz", ""))
                state = PeriodState(
                    kind=PeriodKind.CANCELLED,
                    expected=expected,
                    closed_at=closed_at,
                    closed_reason_code=rc,
                    closed_reason_ru=str(p.get("short_ru", "")),
                    closed_reason_uz=str(p.get("short_uz", "")),
                    full_ru=full_ru,
                    full_uz=full_uz,
                )
                waiting_event_id = None
                waiting_chain_ids = set()
                expected = None
                extension_count = 0

    if state.kind == PeriodKind.WAITING and state.expected is not None:
        overdue = max(0, (now - state.expected).days)
        if overdue != state.overdue_days:
            state = replace(state, overdue_days=overdue)
    return state
```

### Точный код: `compute_coke` (НОВЫЙ — заменяет часть `compute_track_a`)

```python
_COKE_SCHEDULED_KINDS: Final[frozenset[str]] = frozenset({"coke_course"})
_COKE_REASON_CODES: Final[frozenset[str]] = frozenset({
    ReasonCode.COKE_COURSE_FINISHED.value,
    ReasonCode.STOPPED_COKE.value,
})

def _is_coke_event(event: CandidateEvent) -> bool:
    p = event.payload
    et = event.event_type
    if et == EventType.ACTION_SCHEDULED:
        return p.get("kind") in _COKE_SCHEDULED_KINDS
    if et in (EventType.ACTION_COMPLETED, EventType.ACTION_CANCELLED):
        return p.get("reason_code") in _COKE_REASON_CODES
    return et == EventType.COKE_EXTENDED

def compute_coke(events: Iterable[CandidateEvent], *, now: date) -> CokeState:
    track_events = [e for e in events if _is_coke_event(e)]
    if not track_events:
        return CokeState()

    state = CokeState()
    coke_event_id: int | None = None
    coke_start: date | None = None
    extension_count = 0
    full_ru = ""
    full_uz = ""

    for ev in track_events:
        et = ev.event_type
        p = ev.payload

        if et == EventType.ACTION_SCHEDULED and p.get("kind") == "coke_course":
            coke_event_id = ev.id
            coke_start = date.fromisoformat(str(p["start_date"]))
            extension_count = 0
            full_ru = ""
            full_uz = ""
            state = CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=coke_start,
                coke_event_id=coke_event_id,
            )

        elif et == EventType.COKE_EXTENDED:
            full_ru = str(p.get("full_ru", ""))
            full_uz = str(p.get("full_uz", ""))
            if coke_event_id is not None:
                extension_count += 1
            else:
                coke_start = date.fromisoformat(str(p["start_date"]))
                extension_count = 0
            coke_event_id = ev.id
            state = CokeState(
                kind=CokeKind.ACTIVE,
                coke_start=coke_start,
                coke_event_id=coke_event_id,
                extension_count=extension_count,
                full_ru=full_ru,
                full_uz=full_uz,
            )

        elif et == EventType.ACTION_COMPLETED:
            rc = p.get("reason_code")
            if rc == ReasonCode.COKE_COURSE_FINISHED.value and coke_event_id is not None and coke_start is not None:
                raw_end = p.get("end_date")
                closed_at = date.fromisoformat(str(raw_end)) if raw_end else ev.created_at.date()
                total_days = (closed_at - coke_start).days + 1
                state = CokeState(
                    kind=CokeKind.FINISHED,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=rc,
                    extension_count=extension_count,
                    full_ru=full_ru,
                    full_uz=full_uz,
                )
                coke_event_id = None

        elif et == EventType.ACTION_CANCELLED:
            rc = p.get("reason_code")
            if rc == ReasonCode.STOPPED_COKE.value and coke_event_id is not None and coke_start is not None:
                raw_stop = p.get("stop_date")
                closed_at = date.fromisoformat(str(raw_stop)) if raw_stop else ev.created_at.date()
                total_days = (closed_at - coke_start).days + 1
                full_ru = str(p.get("full_ru", ""))
                full_uz = str(p.get("full_uz", ""))
                state = CokeState(
                    kind=CokeKind.STOPPED,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=rc,
                    closed_reason_ru=str(p.get("short_ru", "")),
                    closed_reason_uz=str(p.get("short_uz", "")),
                    extension_count=extension_count,
                    full_ru=full_ru,
                    full_uz=full_uz,
                )
                coke_event_id = None

    if state.kind == CokeKind.ACTIVE and state.coke_start is not None:
        day = (now - state.coke_start).days + 1
        state = replace(state, coke_day=max(1, day))
    return state
```

### Ключевые отличия от текущего `compute_track_a`

| Текущий код (СЕЙЧАС) | Новый код (ДОЛЖНО БЫТЬ) |
|---|---|
| `ACTION_SCHEDULED(coke_course)` ставит `period_kind=STARTED` | `compute_coke` НЕ трогает PeriodState. `compute_period` НЕ знает о коки |
| `ACTION_SCHEDULED(period_waiting)` обнуляет `coke_event_id=None`, `coke_start=None` | `compute_period` НЕ трогает CokeState. Коки продолжают жить |
| Один объект `PeriodTrackState` с `period_kind` + `coke_kind` | Два объекта: `PeriodState.kind` + `CokeState.kind` |
| `_is_track_a` проверяет ОБА набора kinds/reason_codes | `_is_period_event` и `_is_coke_event` — каждый свой набор |
| `ACTION_EXTENDED` может попасть в оба — фильтруется по `previous_event_id in waiting_chain_ids` | `ACTION_EXTENDED` попадает ТОЛЬКО в `compute_period` (коки используют `COKE_EXTENDED`) |

### Визуально ничего НЕ меняется

Подменю 🌙💊 выглядит так же. Track lines на карточке — так же. Фильтры — так же. Это **чисто внутренний рефакторинг** для устранения cross-зависимостей.

---

## Подменю карточки — убрать лишние кнопки

### Текущее поведение (СЕЙЧАС)

Подменю 🌙💊 и 🧪🥼🤒 показывают `✏️ Изменить`, `↩️ В обзвон`, `🗑 В архив` — лишние на этом уровне навигации. Trainee должен вернуться на главную карточку чтобы использовать эти действия.

### Новое поведение (ДОЛЖНО БЫТЬ)

Только кнопки действий + `◀ Назад`. Без `✏️`, без `↩️`, без `🗑`.

**🌙💊 подменю — СЕЙЧАС:**

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 17 мая 14/21

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │  ← ← ← УБРАТЬ ✏️
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │  ← ← ← УБРАТЬ целый ряд
└──────────────┴──────────────┘
```

**🌙💊 подменю — ДОЛЖНО БЫТЬ:**

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟢 🌙 10 мая
🟡 💊 17 мая 14/21

┌──────────────┬──────────────┐
│ 🌙 Месячные  │ 💊 Коки      │
├──────────────┴──────────────┤
│          ◀ Назад            │
└─────────────────────────────┘
```

**🧪🥼🤒 подменю — СЕЙЧАС:**

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟢 🧪 10 мая
🟡 🥼 18 мая завтра

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение   │ 🥼🥼 2-й врач│
├──────────────┼──────────────┤
│ ◀ Назад      │ ✏️ Изменить  │  ← ← ← УБРАТЬ ✏️
├──────────────┼──────────────┤
│ ↩️ В обзвон  │ 🗑 В архив   │  ← ← ← УБРАТЬ целый ряд
└──────────────┴──────────────┘
```

**🧪🥼🤒 подменю — ДОЛЖНО БЫТЬ:**

```
👩 Каримова Саида
29 лет  📍 Ташкент

🎯 Сурмама

🟢 🧪 10 мая
🟡 🥼 18 мая завтра

┌──────────────┬──────────────┐
│ 🧪 Анализы   │ 🥼 1-й врач  │
├──────────────┼──────────────┤
│ 🤒 Лечение   │ 🥼🥼 2-й врач│
├──────────────┴──────────────┤
│          ◀ Назад            │
└─────────────────────────────┘
```

---

## Sub-filter навигация — `◀ Назад` возвращает на фильтры, не на полный список

### Текущее поведение (СЕЙЧАС)

`◀ Назад` из sub-filter (💊/🌙) → возвращает на полный список без фильтра. Trainee теряет контекст.

### Новое поведение (ДОЛЖНО БЫТЬ)

`◀ Назад` из sub-filter → возвращает на фильтры (row 0 + row 1) с тем же основным фильтром (💊🌙 ЗЕЛЁНАЯ).

### Полный flow на примере 💊 Коки

**Шаг 1 — Trainee нажимает `💊🌙` в фильтрах**

Список отфильтрован по TRACK_A. Кнопки фильтров заменяются на sub-filter row: 💊 и 🌙.

```
📋 Вс, 17 мая  8/20  💊🌙

1. Барно Азимова
   ↳ 🟡 💊 17 мая 21/21
   ↳ 🟡 🤒 10 июн. через 24 дн.
      «хламидиоз, доксициклин»
2. Лайло Мирзаева
   ↳ 🟡 💊 23 мая 15/21
3. Хуршида Юлдашева
   ↳ 🟡 🌙 22 мая через 5 дн.
4. Мафтуна Собирова
   ↳ 🟡 🌙 20 мая через 3 дн.
5. Рахима Турсунова
   ↳ 🟡 🌙 18 мая завтра

┌────┬────┬────┬────┬────┐
│  1 │  2 │  3 │  4 │  5 │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/2 │ ▶  │ ⏭ │
├────────────┼────────────┤
│    💊      │    🌙      │  ← обе СИНИЕ (ничего не выбрано)
├────────────┼────────────┤
│  ◀ Назад   │ 🗑 Сбросить│
└────────────┴────────────┘
```

Trainee нажимает `💊`.

**Шаг 2 — Список отфильтрован по 💊 Коки**

💊 ЗЕЛЁНАЯ. Только контакты с активными коки.

```
📋 Вс, 17 мая  2/20  💊🌙

1. Барно Азимова
   ↳ 🟡 💊 17 мая 21/21
   ↳ 🟡 🤒 10 июн. через 24 дн.
      «хламидиоз, доксициклин»
2. Лайло Мирзаева
   ↳ 🟡 💊 23 мая 15/21

┌────┬────┬────┬────┬────┐
│  1 │  2 │    │    │    │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/1 │ ▶  │ ⏭ │
├────────────┼────────────┤
│    💊      │    🌙      │  ← 💊 ЗЕЛЁНАЯ, 🌙 СИНЯЯ
├────────────┼────────────┤
│  ◀ Назад   │ 🗑 Сбросить│
└────────────┴────────────┘
```

Trainee нажимает `◀ Назад`.

**Шаг 3 — Назад к фильтрам (💊🌙 ЗЕЛЁНАЯ)**

Sub-filter сброшен, но основной фильтр TRACK_A остаётся. Кнопки фильтров вернулись (row 0 + row 1). 💊🌙 ЗЕЛЁНАЯ.

```
📋 Вс, 17 мая  8/20  💊🌙

1. Барно Азимова
   ↳ 🟡 💊 17 мая 21/21
   ↳ 🟡 🤒 10 июн. через 24 дн.
      «хламидиоз, доксициклин»
2. Лайло Мирзаева
   ↳ 🟡 💊 23 мая 15/21
3. Хуршида Юлдашева
   ↳ 🟡 🌙 22 мая через 5 дн.
4. Мафтуна Собирова
   ↳ 🟡 🌙 20 мая через 3 дн.
5. Рахима Турсунова
   ↳ 🟡 🌙 18 мая завтра

┌────┬────┬────┬────┬────┐
│  1 │  2 │  3 │  4 │  5 │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/2 │ ▶  │ ⏭ │
├─────┼──────┼───────┼────┤
│ 🆕  │ 💊🌙 │ 🧪🥼🤒│ 🔖 │  ← 💊🌙 ЗЕЛЁНАЯ, остальные СИНИЕ
├─────┼──────┼───────┼────┤
│✈️💉 │  💤  │       │    │
├────────────┼────────────┤
│  ◀ Назад   │ 🗑 Сбросить│
└────────────┴────────────┘
```

Тут trainee может:
- Нажать другой фильтр (🧪🥼🤒, 🔖, и т.д.) → переключиться
- Нажать `💊🌙` ещё раз → зайти в sub-filter 💊/🌙
- Нажать `◀ Назад` → вернуться на полный список без фильтра
- Нажать `🗑 Сбросить` → сброс фильтра, полный список

### Правило навигации `◀ Назад`

| Экран | `◀ Назад` → |
|---|---|
| Sub-filter (💊/🌙/🧪/🥼/🤒/✈️/💉) | Фильтры (row 0 + row 1), основной фильтр остаётся |
| Фильтры (row 0 + row 1) | Полный список без фильтра |
| Полный список без фильтра | Обзвон (tab switch) |

### Правила цветов sub-filter кнопок (все группы)

| Цвет | Условие |
|---|---|
| КРАСНАЯ | 0 записей с этим sub-filter |
| СИНЯЯ | ≥1 записей, не выбрана |
| ЗЕЛЁНАЯ | Выбрана (активный sub-filter) |

### Применяется ко всем sub-filter группам

| Основной фильтр | Sub-filter кнопки |
|---|---|
| 💊🌙 (TRACK_A) | 💊 Коки / 🌙 Месячные |
| 🧪🥼🤒 (TRACK_B) | 🧪 Анализы / 🥼 1-й врач / 🤒 Лечение / 🥼🥼 2-й врач (**НОВЫЙ** sub-filter: добавить `SubFilterKind.DONOR`, `_SUB_ICON[DONOR]="🥼🥼"`, `CATEGORY_SUBS`, `matches_sub_filter`) |
| ✈️💉 (TRACK_D) | ✈️ Вылет / 💉 ДИФ |

---

### Полный flow 🧪🥼🤒 (TRACK_B) — 4 sub-filter кнопки

**Шаг 1 — Trainee нажимает `🧪🥼🤒` в фильтрах**

Список отфильтрован по TRACK_B. Кнопки фильтров заменяются на 4 sub-filter кнопки.

```
📋 Вс, 17 мая  5/20  🧪🥼🤒

1. Шахло — анализы назначены
   ↳ 🟡 🧪 20 мая через 3 дн.
2. Дилноза — ожидание врача
   ↳ 🟡 🥼 18 мая завтра
3. Саида — лечение идёт
   ↳ 🟡 🤒 10 июн. через 24 дн.
      «антибиотики»
4. Барно Азимова
   ↳ 🟡 🤒 10 июн. через 24 дн.
      «хламидиоз, доксициклин»
5. Раъно — отказ врача
   ↳ 🔴 🥼 15 мая

┌────┬────┬────┬────┬────┐
│  1 │  2 │  3 │  4 │  5 │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/1 │ ▶  │ ⏭ │
├────┼────┼────┼──────┤
│ 🧪 │ 🥼 │ 🤒 │ 🥼🥼 │  ← цвет по количеству записей (0=КРАСНАЯ, ≥1=СИНЯЯ, выбрана=ЗЕЛЁНАЯ)
├────────────┼───────────┤
│  ◀ Назад   │🗑 Сбросить│
└────────────┴───────────┘
```

Trainee нажимает `🧪`.

**Шаг 2 — Список отфильтрован по 🧪 Анализы**

🧪 ЗЕЛЁНАЯ. Только контакты с активными анализами.

```
📋 Вс, 17 мая  1/20  🧪🥼🤒

1. Шахло — анализы назначены
   ↳ 🟡 🧪 20 мая через 3 дн.

┌────┬────┬────┬────┬────┐
│  1 │    │    │    │    │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/1 │ ▶  │ ⏭ │
├────┼────┼────┼──────┤
│ 🧪 │ 🥼 │ 🤒 │ 🥼🥼 │  ← 🧪 ЗЕЛЁНАЯ, остальные СИНИЕ/КРАСНЫЕ
├────────────┼───────────┤
│  ◀ Назад   │🗑 Сбросить│
└────────────┴───────────┘
```

Trainee нажимает `◀ Назад`.

**Шаг 3 — Назад к фильтрам (🧪🥼🤒 ЗЕЛЁНАЯ)**

Sub-filter сброшен, основной фильтр TRACK_B остаётся. Кнопки фильтров вернулись (row 0 + row 1).

```
📋 Вс, 17 мая  5/20  🧪🥼🤒

1. Шахло — анализы назначены
   ↳ 🟡 🧪 20 мая через 3 дн.
2. Дилноза — ожидание врача
   ↳ 🟡 🥼 18 мая завтра
...

┌────┬────┬────┬────┬────┐
│  1 │  2 │  3 │  4 │  5 │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/1 │ ▶  │ ⏭ │
├─────┼──────┼───────┼────┤
│ 🆕  │ 💊🌙 │ 🧪🥼🤒│ 🔖 │  ← 🧪🥼🤒 ЗЕЛЁНАЯ
├─────┼──────┼───────┼────┤
│✈️💉 │  💤  │       │    │
├────────────┼────────────┤
│  ◀ Назад   │ 🗑 Сбросить│
└────────────┴────────────┘
```

---

### Полный flow ✈️💉 (TRACK_D) — 2 sub-filter кнопки

**Шаг 1 — Trainee нажимает `✈️💉` в фильтрах**

```
📋 Вс, 17 мая  3/20  ✈️💉

1. Камола — золотой путь
   ↳ ✈️ 23 мая через 6 дн.
      «Ташкент—Москва UZ205»
2. Лола — ДИФ назначен
   ↳ 🟡 💉 20 мая через 3 дн.
3. Саида — лечение идёт
   ↳ 🟢 💉 15 мая

┌────┬────┬────┬────┬────┐
│  1 │  2 │  3 │    │    │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/1 │ ▶  │ ⏭ │
├────────────┼────────────┤
│    ✈️      │    💉      │  ← ✈️ СИНЯЯ(1), 💉 СИНЯЯ(2)
├────────────┼────────────┤
│  ◀ Назад   │ 🗑 Сбросить│
└────────────┴────────────┘
```

Trainee нажимает `✈️`.

**Шаг 2 — Список отфильтрован по ✈️ Вылет**

```
📋 Вс, 17 мая  1/20  ✈️💉

1. Камола — золотой путь
   ↳ ✈️ 23 мая через 6 дн.
      «Ташкент—Москва UZ205»

┌────┬────┬────┬────┬────┐
│  1 │    │    │    │    │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/1 │ ▶  │ ⏭ │
├────────────┼────────────┤
│    ✈️      │    💉      │  ← ✈️ ЗЕЛЁНАЯ, 💉 СИНЯЯ
├────────────┼────────────┤
│  ◀ Назад   │ 🗑 Сбросить│
└────────────┴────────────┘
```

Trainee нажимает `◀ Назад`.

**Шаг 3 — Назад к фильтрам (✈️💉 ЗЕЛЁНАЯ)**

```
📋 Вс, 17 мая  3/20  ✈️💉

1. Камола — золотой путь
   ↳ ✈️ 23 мая через 6 дн.
      «Ташкент—Москва UZ205»
2. Лола — ДИФ назначен
   ↳ 🟡 💉 20 мая через 3 дн.
3. Саида — лечение идёт
   ↳ 🟢 💉 15 мая

┌────┬────┬────┬────┬────┐
│  1 │  2 │  3 │    │    │
├────┼────┼────┼────┼────┤
│ ⏮ │ ◀  │1/1 │ ▶  │ ⏭ │
├─────┼──────┼───────┼────┤
│ 🆕  │ 💊🌙 │ 🧪🥼🤒│ 🔖 │
├─────┼──────┼───────┼────┤
│✈️💉 │  💤  │       │    │  ← ✈️💉 ЗЕЛЁНАЯ
├────────────┼────────────┤
│  ◀ Назад   │ 🗑 Сбросить│
└────────────┴────────────┘
```

---

## Итого — что менять в коде

| # | Что | Где | Действие |
|---|---|---|---|
| 1 | Popup архив | `archive_flow.py::_archive_and_render` | Добавить `callback_answer.text = popup_archived()` на success path |
| 2 | Popup возврат | `return_flow.py::_return_and_render` | Добавить `callback_answer.text = popup_returned_to_queue()` на success path |
| 3 | Popup шаблоны | `templates/main_card.py` | Добавить `popup_archived()`, `popup_returned_to_queue()` |
| 4 | «Выбери причину:» возврат | `templates/callback_flow.py::preconfirm_prompt()` | Убрать `\n\nВыбери причину:` из строки |
| 5 | «Выбери причину:» архив | `templates/archive_flow.py::preconfirm_prompt()` | Убрать `\n\nВыбери причину:` из строки |
| 6 | Neg event track line на preconfirm | `return_flow.py::enter_return_flow` + `archive_flow.py::enter_archive_flow` | В `text` добавить track line последнего neg event между header и prompt |
| 7 | Neg event track line на confirmation | `return_flow.py::_show_confirmation` + `archive_flow.py::_show_confirmation` | В `text` добавить track line последнего neg event |
| 8 | Expandable вместо кавычек | `return_flow.py::_show_confirmation` + `archive_flow.py::_show_confirmation` | `<blockquote expandable>reason</blockquote>` вместо `"reason"` |
| 9 | LLM prompt | `templates/callback_flow.py::text_prompt()` + `templates/archive_flow.py::text_prompt()` | Заменить на `FlowPrompts.text_input()` из `libs/templates/flows.py` |
| 10 | Мёртвый код | `templates/callback_flow.py` + `templates/archive_flow.py` | Удалить `text_confirm()`, `text_llm_failed()`, `text_manual_prompt()` |
| 11 | Sub-filter `◀ Назад` | `filter_menu.py::handle_pot_filter_meta` (BACK_TO_LIST action) | `◀ Назад` из sub-filter → возврат на фильтры (row 0 + row 1) с сохранением основного фильтра, НЕ на полный список |
| 12 | Sub-filter 🥼🥼 2-й врач | `enums.py`, `filter_predicates.py`, `filter_menu.py` | Добавить `SubFilterKind.DONOR`, `_SUB_ICON[DONOR]="🥼🥼"`, в `CATEGORY_SUBS[TRACK_B]` добавить `DONOR`, в `matches_sub_filter` — `WAITING_DONOR_VERDICT` |
| 13 | Подменю: убрать лишние кнопки | `render/main_card.py` (подменю 🌙💊 + 🧪🥼🤒) | Убрать `✏️ Изменить`, `↩️ В обзвон`, `🗑 В архив` из подменю. Оставить только кнопки действий + `◀ Назад` |
| 14 | Разделить PeriodTrackState | `track_state.py`, `period.py`, `card_data.py`, `list_page.py` + 43 файла | Разделить на `PeriodState` + `CokeState`. `compute_track_a` → `compute_period` + `compute_coke`. Убрать cross-зависимости. Визуально ничего не меняется |

---

## Файлы

| Файл | Изменение |
|---|---|
| `potential/.../templates/main_card.py` | Добавить `popup_archived()`, `popup_returned_to_queue()` |
| `potential/.../templates/callback_flow.py` | Убрать «Выбери причину:» из `preconfirm_prompt()`. Заменить LLM prompt на `FlowPrompts.text_input()`. Удалить мёртвый код: `text_confirm()`, `text_llm_failed()`, `text_manual_prompt()` |
| `potential/.../templates/archive_flow.py` | Убрать «Выбери причину:» из `preconfirm_prompt()`. Заменить LLM prompt на `FlowPrompts.text_input()`. Удалить мёртвый код: `text_confirm()`, `text_llm_failed()`, `text_manual_prompt()` |
| `potential/.../handlers/callback/return_flow.py` | Добавить popup на success path. Добавить track line последнего neg event на preconfirm и confirmation. Expandable вместо кавычек в confirmation |
| `potential/.../handlers/archive/archive_flow.py` | Добавить popup на success path. Добавить track line последнего neg event на preconfirm и confirmation. Expandable вместо кавычек в confirmation |
| `docs/potential/main-card.md` | Добавить секцию popup'ов |

## Тесты

- Popup архив: verify `callback_answer.text` == `popup_archived()` на success path
- Popup возврат: verify `callback_answer.text` == `popup_returned_to_queue()` на success path
- Popup идемпотентность: `CallbackAlreadyReturned` тоже показывает popup
- Preconfirm (оба flow): verify track line = ТОЛЬКО последний neg event (одна строка)
- Preconfirm (оба flow): verify текст НЕ содержит «Выбери причину:»
- LLM (оба flow): verify prompt = `«Введите текст…»`
- Confirmation (оба flow): verify `<blockquote expandable>` вместо кавычек `"причина"`
- Confirmation (оба flow): verify track line neg event показывается

## Spec sync

- `docs/potential/main-card.md` — popup'ы для архива и возврата
- `docs/potential/return-flow.md` — полное описание flow с мокапами
- `docs/potential/archive-flow.md` — полное описание flow с мокапами
