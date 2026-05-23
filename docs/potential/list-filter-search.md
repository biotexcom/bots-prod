# Список / фильтр / поиск — визуальная спецификация

> Owner: trainee-facing UX in потенциальные pipeline (`potential/features/potential_pipeline/`).

## Заголовок списка

`<b>🗓 {weekday}, {day} {month}</b>  <b>{shown}/{total}</b>` + горизонтальный разделитель из 12 символов `┈` на отдельной строке. Разделитель помещается в одну линию на телефоне.

## Строка кандидата

```
3. Амина
   ↳ 🧪 20 мая через 2 дн.
   <blockquote expandable>перенос из-за болезни</blockquote>
```

- Имя — жирное (`<b>`). `⚠️` перед именем если любой трек просрочен.
- Одна `↳` строка — трек с наивысшим приоритетом.
- `<blockquote expandable>` — полный текст (`full_ru`/`full_uz`) через HTML-escape. Без иконки для основного трека, с иконкой для вторичных.
- `🆕` суффикс для новых. `💤` префикс для idle.

## Кнопка поиска

| Состояние | Цвет | Лейбл |
|---|---|---|
| На списке, поиск НЕ открыт | 🔵 primary | `🔍 Поиск` / `🔍 Qidiruv` |
| Внутри поиска, запрос НЕ введён | ⚪ default (без цвета) | `🔍 Поиск` / `🔍 Qidiruv` |
| Запрос введён, поиск активен | 🟢 success | `🔍 «{query}»` |

При нулевом результате поиска: `<b>«Ничего не найдено»</b>` / `<b>«Hech narsa topilmadi»</b>`.

## Кнопки фильтра — порядок иконок

Порядок иконок L→R = порядок сортировки группы (см. S22 design §11).

| Категория | Лейбл | Сортировка |
|---|---|---|
| Новые | `🆕` | по `pipeline_added_at` desc (S30: `is_fresh_cycle=True`) |
| Track A | `💊🌙` | коки → месячные |
| Track B | `🤒🥼🧪` | лечение → доктор → анализы |
| Track C | `🔖` | по дате track-C |
| Track D | `✈️💉` | вылет → ДИФ |
| Idle | `💤` | по `pipeline_added_at` desc |

## Фильтр-зависимая сортировка (S22b §8/§11)

Без фильтра — базовая сортировка по приоритету (NEW → FINAL → DIF → ... → IDLE), внутри группы по дате.

С фильтром — сортировка по подгруппе иконок. Порядок иконок на кнопке (L→R) = порядок подгрупп (сверху вниз):

| Фильтр | Подгруппы (top→bottom) | Сортировка внутри |
|---|---|---|
| `💊🌙` | 💊 коки → 🌙 месячные | по дате (просрочено → сегодня → будущее) |
| `🤒🥼🧪` | 🤒 лечение → 🥼 доктор → 🧪 анализы | по дате |
| `✈️💉` | ✈️ вылет → 💉 ДИФ | по дате |
| `🆕` | одна группа | по `pipeline_added_at` desc |
| `🔖` | одна группа | по дате track-C |
| `💤` | одна группа | по `pipeline_added_at` desc |

Тай-брейкер для всех фильтров: `-pipeline_added_at`, `-id`.

## Промоция строки при фильтре (S22b §9/§12)

Без фильтра — `↳` линии упорядочены по базовому приоритету треков:
```
FINAL(1) → DIF(2) → DONOR_VERDICT(3) → ANALYSES(4) → TREATMENT(5) → WAITING_PERIOD(6) → COKE(7) → OTHER(8)
```

С фильтром — совпавший трек ПЕРВЫМ, остальные по базовому приоритету:
```
Фильтр [💊🌙] + контакт с A+B:
   ↳ 💊 23 мая 6/21             ← совпал (coke) — ПЕРВЫЙ
   ↳ 🤒 12 мая через 5 дн.     ← по базовому приоритету

Фильтр [🤒🥼🧪] + контакт с B+A:
   ↳ 🧪 10 мая через 2 дн.     ← совпал (анализы) — ПЕРВЫЙ
   ↳ 💊 23 мая 6/21             ← по базовому приоритету
```

Маппинг фильтр → совпавший трек: TRACK_A→"A", TRACK_B→"B", TRACK_C→"C", TRACK_D→"D". Фильтры NEW и IDLE не имеют активных треков → промоции нет.

### S30: NEW = `is_fresh_cycle`

**Before S30:** 🆕 NEW matched contacts with all empty tracks (no events at all).
**After S30:** 🆕 NEW matches contacts where the most recent `added_to_pipeline` event is NOT followed by any track action event. This means:
- Contact returned to queue + re-added → shows as 🆕 NEW even with old track history.
- First track action after re-add (ДИФ, Месячные, etc.) → no longer NEW, moves to appropriate category.
- Contacts with no `added_to_pipeline` event → IDLE (not NEW).

## Пагинация и выбор карточки на всех экранах (S22c §2/§13/§16, S24 §2)

Кнопки выбора карточки `[1][2][3][4][5]` и пагинация `[⏮][◀] N/M [▶][⏭]` отображаются на ВСЕХ экранах списка **всегда, когда есть записи** (S24: убрано условие `total_pages > 1`). Пустой список (0 записей) скрывает обе строки.

| Экран | Выбор карточки | Пагинация | Callback prefix |
|---|---|---|---|
| Основной список | ✅ | ✅ | `lp:` (PotListPage) |
| Меню фильтра (overlay) | ✅ | ✅ | `fp:` (PotFilterPage) |
| Поисковый overlay | ✅ | ✅ | `sp:` (PotSearchPage) |

Каждый экран использует свой callback prefix для пагинации, чтобы хендлер рисовал правильную клавиатуру (фильтрную, поисковую или основную).

Overlay-рендеры (`fire_and_forget_filter_keyboard`, `fire_and_forget_search_keyboard`) получают `data: ListPageData` и передают его в keyboard builder, чтобы card selection и pagination не исчезали при переключении overlay.

### Клавиатура фильтра (фильтр активен, >5 результатов)
```
[1] [2] [3] [4] [5]           ← выбор карточки
[⏮] [◀]  1/4  [▶] [⏭]       ← пагинация (fp: callback)
[🆕] [💊🌙] [🤒🥼🧪]         ← кнопки фильтра
[🔖] [✈️💉] [💤]
[◀ Назад] [🗑 Сбросить]
```

### Клавиатура поиска (запрос введён, >5 результатов)
```
[1] [2] [3] [4] [5]           ← выбор карточки
[⏮] [◀]  1/4  [▶] [⏭]       ← пагинация (sp: callback)
[🔍 «query» 🟢]               ← статус поиска
[◀ Назад] [🗑 Сбросить]
```

### Возврат из карточки
`PotCard(BACK_TO_LIST)` всегда рисует основную клавиатуру списка. Фильтр и поисковый запрос сохраняются в Redis UI state.

## Счётчик в заголовке (S22c §15)

Заголовок `<b>🗓 пн, 12 мая</b>  <b>N/M</b>`:
- Без фильтра/поиска: `N = M = total` (e.g. `34/34`)
- С фильтром: `N = filtered_count`, `M = total_unfiltered` (e.g. `4/34`)
- С поиском: `N = matched_count`, `M = total_unfiltered` (e.g. `2/34`)

## Взаимоисключение фильтра и поиска (S22c §17)

- Открыть поиск → сбросить фильтр
- Открыть фильтр → сбросить поиск
- Возврат из карточки → фильтр/поиск сохраняются

## Двухуровневый подфильтр (S22d §14)

Мульти-иконочные кнопки фильтра (`💊🌙`, `🥼🤒🧪`, `✈️💉`) имеют два уровня:

### Level 1 — категория (тап на `[💊🌙]`)
Фильтрует по обоим подтрекам (💊 ИЛИ 🌙). Клавиатура:
```
[1] [2] [3] [4] [5]
[⏮] [◀]  1/4  [▶] [⏭]
[💊🔵] [🌙🔵]              ← подфильтры, все синие
[◀ Назад] [🗑 Сбросить]
```

### Level 2 — подфильтр (тап на `[💊]`)
Фильтрует по одному подтреку. Выбранная кнопка зелёная:
```
[1] [2] [3] [4] [5]
[⏮] [◀]  1/4  [▶] [⏭]
[💊🟢] [🌙🔵]
[◀ Назад] [🗑 Сбросить]
```

### Подфильтры по категориям

| Категория | Подфильтры | Callback prefix |
|---|---|---|
| `💊🌙` (TRACK_A) | `💊` coke, `🌙` period | `sf:` (PotSubFilterPick) |
| `🤒🥼🧪` (TRACK_B) | `🤒` treatment, `🥼` doctor, `🧪` analyses, `🥼🥼` donor | `sf:` |
| `✈️💉` (TRACK_D) | `✈️` flight, `💉` dif | `sf:` |

Одноиконочные (`🆕`, `🔖`, `💤`) не имеют подфильтров.

### Навигация (S24 §1 + S26)

| Откуда | `[◀ Назад]` | `[🗑 Сбросить]` |
|---|---|---|
| Level 2 (подфильтр) | **Назад к filter overlay** (S26: очищает sub_filter, рендерит filter keyboard с подфильтр-кнопками). Не к полному списку. | Убрать всё → основной список |
| Level 1 (категория) | Основной список (фильтр сохранён) | Убрать всё → основной список |

**Кнопка фильтра на списке:**
| Состояние | Лейбл | Цвет |
|---|---|---|
| Нет фильтра | `🎯 Фильтр` | 🔵 primary |
| Фильтр без подфильтра | `🎯 ✈️💉` (иконки категории) | 🟢 success |
| Фильтр + подфильтр | `🎯 ✈️` (иконка подфильтра) | 🟢 success |

### Красная кнопка при пустом подфильтре (S22d §18)
Подфильтр-кнопка с 0 контактами → 🔴 красная. Тап → popup «Нет кандидаток в этой категории».

## Красная кнопка поиска (S22d §18)
Кнопка поиска `[🔍 «query»]` при 0 результатах → 🔴 красная (danger). При >0 → 🟢 зелёная (success).

## Fire-and-forget рендеры (S24 §3)

Все рендеры в handlers фильтра и поиска — fire-and-forget (`asyncio.create_task` + strong-ref set). Handler: получить данные → fire-and-forget render → return. Trainee не ждёт ответа от Telegram API.

| Handler | Render |
|---|---|
| `handle_open_filter_menu` | `fire_and_forget_filter_keyboard` |
| `handle_pot_filter_pick` | `fire_and_forget_filter_with_list` |
| `handle_pot_filter_reset` | `fire_and_forget_list_render` |
| `handle_pot_filter_back_to_list` | S48: 3 уровня — sub_filter → overlay (fire_and_forget_filter_with_list); filter active → categories overlay (fire_and_forget_filter_with_list); no filter → main list (fire_and_forget_list_render) |
| `handle_pot_sub_filter_pick` | `fire_and_forget_filter_with_list` |
| `handle_pot_filter_page` | `fire_and_forget_filter_with_list` |
| `handle_open_search` | `fire_and_forget_search_keyboard` |
| `handle_search_text_input` | `fire_and_forget_search_with_list` |
| `handle_search_reset` | `fire_and_forget_search_with_list` |
| `handle_search_back` | `fire_and_forget_list_render` |
| `handle_pot_search_page` | `fire_and_forget_search_with_list` |

## Навигация кнопки «Назад» при фильтре (S48)

3 уровня (от вложенного к верхнему):
1. Если выбран подфильтр → очистить подфильтр, показать кнопки подфильтров + список с текущим фильтром
2. Если фильтр активен, подфильтр нет → очистить фильтр, показать 6-категорийный оверлей
3. Если ни фильтр, ни подфильтр → показать основной список

## Пустой фильтр (S48)

Если при пагинации или повторном входе в фильтр данные изменились и категория стала пустой → popup «Нет кандидаток в этой категории» вместо пустого списка.

## Блокировка переключения вкладок с карточки (S48)

- На списке / фильтре / поиске → кнопка 📞 Обзвон синяя (primary), переключение работает
- На карточке / подкарточке / flow → кнопка 📞 Обзвон красная (danger), клик → popup «Сначала вернитесь на список»
- Определение: `opened_contact_id is not None` в `RedisPotentialSession`

## Redis pipeline (S22d §19)
`RedisPotentialSession.get_handler_state(tid)` читает `main_msg_id` + `pot:session:{tid}` за один pipeline round-trip (~10ms вместо ~20ms).
