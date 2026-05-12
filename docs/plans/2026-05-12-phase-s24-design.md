# Phase S24 — Sub-filter back navigation, always-visible pagination & list performance

## §1. "Назад" из sub-filter → сразу к списку

### Текущее поведение (2 клика)
1. Trainee выбирает фильтр (Track D) → sub-filter (✈️ Вылет) → видит отфильтрованный список.
2. Клик "◀ Назад" → sub-filter сбрасывается, показывается меню фильтров (иконки категорий).
3. Клик "◀ Назад" ещё раз → возврат к списку.

### Новое поведение (1 клик)
1. Trainee выбирает фильтр → sub-filter → видит отфильтрованный список.
2. Клик "◀ Назад" → **сразу** возврат к основному списку.
3. Sub-filter **остаётся активным** в Redis-сессии — список по-прежнему показывает только отфильтрованные контакты.
4. Кнопка фильтра на клавиатуре списка показывает иконку sub-filter:
   - Было: `🎯 Track D` (зелёная)
   - Стало: `🎯 ✈️` (зелёная)
5. Для полного сброса trainee открывает фильтр → "✖ Сбросить".

### Файлы
- `filter_menu.py:185-201` — handler `on_back` при `current_sub is not None`: вместо перерисовки filter menu → рендерить list keyboard + text.
- `list_view.py:108-116` — `build_list_keyboard`: кнопка фильтра должна учитывать `sub_filter` из `ListPageData` и показывать иконку sub-filter вместо категории.
- `ListPageData` — добавить поле `sub_filter: SubFilterKind | None` для передачи в keyboard builder.

---

## §2. Card selection + пагинация всегда видны

### Проблема
На экранах фильтра и поиска **пропадают** кнопки выбора карточек `[1][2][3][4][5]` и пагинация `[⏮][◀][1/1][▶][⏭]`. Причина: `render_filter_keyboard_only` и `render_search_keyboard_only` не получают `data: ListPageData` — вызываются при открытии/навигации фильтра и рендерят только иконки категорий без card selection и pagination. Текст (список с записями) остаётся, а клавиатура теряет кнопки.

### Текущее поведение — когда скрыты
| Экран | Card selection | Pagination |
|---|---|---|
| Список (`list_view.py`) | всегда (если rows) | скрыта при 0 результатов |
| Фильтр (`filter_view.py`) | только когда `data is not None` | скрыта при ≤1 страницы |
| Поиск (`search_view.py`) | только когда `data is not None and query` | скрыта при ≤1 страницы |
| Фильтр keyboard-only | **нет** (`data` не передаётся) | **нет** |
| Поиск keyboard-only | **нет** (`data` не передаётся) | **нет** |

### Новое поведение
Card selection и пагинация **всегда видны** на всех экранах:
- Card selection — если есть записи на странице, показывать кнопки `[1]..[N]`.
- Пагинация — всегда. Если 1 страница или 0 результатов → кнопки красные (dead-end), счётчик `1/1`.
- **Все** render-функции (keyboard-only и with-list) **всегда** получают `data: ListPageData`.

### Файлы
- `filter_view.py` — `render_filter_keyboard_only` и `fire_and_forget_filter_keyboard` принимают `data: ListPageData`. Убрать условие `if data.total_pages > 1`.
- `search_view.py` — `render_search_keyboard_only` и `fire_and_forget_search_keyboard` принимают `data: ListPageData`. Убрать условие `if data.total_pages > 1`.
- `list_view.py:100` — убрать условие, всегда добавлять `build_pagination_row`.
- Все вызовы `render_*_keyboard_only` / `fire_and_forget_*_keyboard` в handlers — передавать `data`.

---

## §3. Оптимизация скорости списка, фильтра, поиска

### Принцип
Trainee не должен ждать ответа от Telegram API. Каждый handler: получить данные → **fire-and-forget** render → return.

### Текущие блокирующие вызовы (в scope S24)
| Файл | Строка | Вызов |
|---|---|---|
| `filter_menu.py` | 210 | `await edit_keyboard(...)` — "Назад" без sub-filter |
| `search.py` | 117 | `await edit_message(...)` — search pick |
| `search.py` | 151 | `await edit_message(...)` — search reset |
| `search.py` | 182 | `await edit_keyboard(...)` — search back |
| `search.py` | 222 | `await edit_message(...)` — search pagination |

### Замена
Каждый `await edit_message(...)` / `await edit_keyboard(...)` → `fire_and_forget_*` аналог. Паттерн проекта: `asyncio.create_task` + strong-ref set + `add_done_callback` для логирования ошибок.

### Redis pipeline
Где handler делает несколько последовательных Redis-вызовов (например `get_handler_state` + `save_ui_state` + `fetch_page`), объединить read-запросы в один `pipeline()` call по паттерну S22d.

---

## Scope
Фаза затрагивает **только** list/filter/search UI. Card handlers, flow handlers, track dispatchers — вне scope.
