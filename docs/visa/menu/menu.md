# Меню visa_bot

## Зачем
Постоянное сообщение с inline-кнопками в топике. Точка входа для всех действий менеджера.

## Как выглядит
```
VISA Bot — Панель управления

Выберите действие:

[➕ Добавить девушку]
[📋 Список]
[🧹 Очистить]
```
Три кнопки, каждая на отдельной строке. Текст сообщения над кнопками.

## Кнопки

| Кнопка | Callback action | Что делает |
|--------|----------------|------------|
| ➕ Добавить девушку | `add_girl` | Начинает флоу добавления (→ `add-girl.md`) |
| 📋 Список | `girl_list` | Показывает список девушек (→ `girl-list.md`) |
| 🧹 Очистить | `clear` | Удаляет все сообщения + сбрасывает FSM |

## Сообщения
- **1 сообщение** — отправляется при `router.startup()`, удаляется при `router.shutdown()`
- Меню НЕ удаляется при "Очистить" — только рабочие сообщения
- Если бот перезапустился — старое меню остаётся (Telegram не удаляет), бот отправляет новое

## Код
- `visa_bot/features/topic/menu.py` — `build_menu_keyboard()`, `MENU_ITEMS`
- `visa_bot/features/topic/provide_menu.py` — `provide_menu(bot)` startup hook
- `visa_bot/features/topic/callbacks.py` — `TopicMenuCallback(CallbackData, prefix="visa_menu")`
- `visa_bot/features/topic/templates/menu.py` — `MenuTemplates` (header, button texts)
- Паттерн 1:1 с `call_bot/features/topic/` (provide_menu, menu, callbacks)

## Шаблоны
```python
@dataclass(frozen=True, slots=True)
class MenuTemplates:
    @staticmethod
    def header() -> str:
        return _t(ru="VISA Bot — Панель управления\n\nВыберите действие:")
```
