# Phase S26 — Попапы при архивации и возврате в обзвон

## Краткая сводка (читай ПЕРВЫМ)

**Суть:** две кнопки на карточке — `🗑 В архив` и `↩️ В обзвон` — после успешного действия молча переходят на список. Trainee не получает обратной связи. S26 добавляет popup-toast (как `✈️ Улетела на программу`).

**Что делаем:**
1. Popup `🗑 Перемещена в архив` на success path архивации
2. Popup `↩️ Возвращена в обзвон` на success path возврата в обзвон

**Что НЕ делаем:**
- LLM prompt (35 символов, "never drop") — **уже реализовано** в предыдущих фазах
- Логику статуса hot/warm при возврате — **не трогаем**, текущая логика верная

---

## 1. Popup-toast при архивации и возврате

### Бизнес-проблема

Trainee нажимает `🗑 В архив` или `↩️ В обзвон` → preconfirm → подтверждение → экран мгновенно переходит на список контактов **без какой-либо обратной связи**. Trainee не уверена, что действие прошло. Это UX-проблема — в других flow (например `✈️ Улетела на программу`) уже есть popup.

### Решение

Добавить `callback_answer.text` popup-toast на success path. Telegram показывает его ~3 секунды, потом автоматически скрывает. Паттерн идентичен `popup_flown()`.

### Тексты попапов

| Шаблон | ru | uz |
|---|---|---|
| `popup_archived()` | `🗑 Перемещена в архив` | `🗑 Arxivga ko'chirildi` |
| `popup_returned_to_queue()` | `↩️ Возвращена в обзвон` | `↩️ Qo'ng'iroqqa qaytarildi` |

### Существующий паттерн (эталон — `popup_flown`)

В `fly_ok_picker.py` после успешного сохранения:
```python
fire_and_forget_list_render(bot, telegram_id, page_data, msg_id=entry_msg_id)
if callback_answer is not None:
    callback_answer.text = MainCardTemplates.popup_flown()
```

Шаблон в `templates/main_card.py`:
```python
@staticmethod
def popup_flown() -> str:
    return _t(
        ru="✈️ Улетела на программу",
        uz="✈️ Dasturga uchib ketdi",
    )
```

### Где добавить попапы

**Архив** — `potential/.../handlers/archive/archive_flow.py`, функция `_archive_and_render()`:
- Сейчас: после `fire_and_forget_list_render()` **нет** popup
- Добавить: `callback_answer.text = MainCardTemplates.popup_archived()` на success path
- Error path (`ArchiveWriteError`) уже показывает `popup_save_failed_retry()` — не трогаем

**Возврат** — `potential/.../handlers/callback/return_flow.py`, функция `_return_and_render()`:
- Сейчас: после `fire_and_forget_list_render()` **нет** popup
- Добавить: `callback_answer.text = MainCardTemplates.popup_returned_to_queue()` на success path
- Error path (`CallbackQueueWriteError`) уже показывает `popup_save_failed_retry()` — не трогаем
- `CallbackAlreadyReturned` (дубль-тап) — тоже показывает popup (идемпотентно, возврат уже произошёл)

### Поведение

- Popup — это Telegram callback answer toast, авто-скрытие ~3 сек
- Только на **success path** — error paths уже обработаны
- `CallbackAnswerMiddleware(pre=True)` автоматически отвечает на callback; но обработчики с `@flags.callback_answer(pre=False)` и параметром `callback_answer: CallbackAnswer` перехватывают ответ и ставят свой текст

---

## 2. Бизнес-логика: что происходит с контактом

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

Логика: ищет **последний** event `added_to_pipeline`, берёт из его `payload.disposition` значение и маппит. Если нет event'а или диспозиция неизвестна — fallback `hot` + warning в лог.

**Эту логику S26 НЕ меняет.** Она верная: `wants_program` = девушка хочет → hot, `manually_added` = менеджер добавил вручную через webapp → hot, `thinking` = думает → warm.

### При архивации (`🗑 В архив`)

Контакт **удаляется** из `contacts`. Атомарно в одной транзакции:

1. INSERT event `contact_archived` в `candidate_events`
2. UPDATE `contacts SET status = 'archived'`
3. Копия в `contacts_trash` (данные контакта + телефоны в `contact_phones_trash`)
4. DELETE из `contacts`

`candidate_events` **сохраняются** (нет CASCADE на `contact_id`) — история действий менеджера доступна для аналитики.

Менеджер автоматически "теряет" контакт — строки в `contacts` больше нет. Отдельно обнулять `assigned_to` не нужно.

---

## Файлы

| Файл | Изменение |
|---|---|
| `potential/.../templates/main_card.py` | Добавить `popup_archived()`, `popup_returned_to_queue()` |
| `potential/.../handlers/archive/archive_flow.py` | Добавить popup на success path в `_archive_and_render` |
| `potential/.../handlers/callback/return_flow.py` | Добавить popup на success path в `_return_and_render` |
| `docs/potential/main-card.md` | Добавить секцию popup'ов |

## Тесты

- Popup архив: verify `callback_answer.text` == `popup_archived()` на success path
- Popup возврат: verify `callback_answer.text` == `popup_returned_to_queue()` на success path
- Popup идемпотентность: verify `CallbackAlreadyReturned` тоже показывает popup

## Spec sync

- `docs/potential/main-card.md` — добавить секцию popup'ов для архива и возврата
