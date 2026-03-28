# Правила написания спеков call_bot

Каждый файл `docs/call/*.md` — полный спек одной фичи/экрана.
Перед написанием спека — обсудить с пользователем ВСЕ обязательные вопросы ниже.
Вопросы задаются **по одному**. Решили — переходим к следующему.

## Структура каждого спека

1. **Зачем** — бизнес-контекст (1-2 предложения)
2. **Как выглядит** — что видит трейни в Telegram (пример сообщения)
3. **Кнопки** — что при нажатии, куда переходим
4. **Флоу** — пошаговый сценарий (основной + альтернативные)
5. **Ошибки** — таблица: тип, что видит трейни, что дальше
6. **Данные** — Redis (call state, session), БД (contacts)
7. **Код** — handlers, templates, services, protocols, providers
8. **Сообщения** — сколько, какие edit'ятся, что обновляется

## Обязательные вопросы

### А. Точка входа
- Что триггерит фичу? (callback кнопка, /start)
- Фича начинает новый флоу или продолжает существующий?

### Б. Сообщения
- Сколько сообщений? (call_bot использует одно сообщение, которое edit'ится)
- Какие строки добавляются/убираются при смене состояния?
- **Текст каждого состояния** — согласовать формулировку
- **Кнопки** — какие показываются, какие скрываются

### В. Результат
- Что показываем после завершения? (обновлённая карточка, список)
- Карточка edit'ится или создаётся заново?

### Г. Ошибки
- Какие ошибки ожидаемые (пользовательские)?
- Какие ошибки инфраструктурные (API, Redis)?
- Что видит трейни при каждом типе ошибки?
- Может ли повторить или надо перейти к следующему?

### Д. Состояние
- Что хранится в `RedisCallState` (per-contact, 72ч TTL)?
- Что хранится в `RedisTraineeSession` (batch, msg_id, cursor)?
- Что переживает перезапуск бота?

### Е. Навигация
- Как вернуться назад? (◀️ К списку)
- Что происходит при /start?

## Общие правила call_bot

### Два фронтенда — trainee (private) + topic (group)
- **Trainee:** приватный чат, одно edit'ящееся сообщение, callback-кнопки, `_t(ru=..., uz=...)`
- **Topic:** топик в группе, FSMMessageTracker, Content Filter, только русский `_t(ru=...)`
- Trainee НЕ использует FSM — состояние в Redis (`RedisCallState`, `RedisTraineeSession`)
- Topic использует FSM (`TopicSG`) для multi-step flows

### Одно сообщение, много состояний (trainee)
- Сообщение 2 от `/start` — единственное рабочее сообщение
- `_edit_or_send()` — edit; если не получилось — send новое, обновить `msg_id` в Redis
- Состояния: onboarding → batch list → contact card → calling → result → batch list
- Все переходы через `edit_message_text` одного и того же сообщения

### Шаблоны (i18n)
- Все тексты через `_t(ru=..., uz=...)` из `libs/i18n.py`
- `@dataclass(frozen=True, slots=True)`, методы `@staticmethod`, возвращают `str`
- Хардкод строк в хендлерах запрещён
- Trainee: обязательно оба языка (ru + uz)
- Topic: только русский `_t(ru=...)`

### Redis
- `RedisTraineeSession` — `call:session:{telegram_id}` (batch, msg_id, last_contact_id)
- `RedisCallState` — `call:state:{telegram_id}` → JSON blob per contact_id
- `call:calling:{telegram_id}` — flag key с коротким TTL (1 мин)
- Все состояния переживают перезапуск бота

### Callback кнопки
- `TraineeAction(CallbackData, prefix="trainee")` с полями `action: str`, `contact_id: int | None`
- Все trainee-действия через единый CallbackData, различаются по `action`

## Порядок написания спеков

### trainee/ (приватный чат)
1. `onboarding.md` — /start, инструкция, "Понятно"
2. `batch.md` — список контактов (10 шт), навигация, "Новый список"
3. `call.md` — звонок через Unitalk, ожидание, результаты
4. `edit-contact.md` — редактирование полей контакта (✏️, FSM, валидация, кнопки выбора)
5. `call-refresh.md` — кнопка 🔄 Обновить (fallback при пропущенном webhook, 15 сек таймаут, History API)
6. `call-status-sheets.md` — выбор статуса звонка + Google Sheets + deep link + sync при редактировании
7. `telegram-message.md` — автосообщение в Telegram после звонка (Telethon)
8. `telegram-folders.md` — автоперемещение чата в папку "Biotexcom"

### topic/ (топик в группе)
5. `menu.md` — меню с кнопками (provide_menu)
6. `upload-csv.md` — загрузка CSV контактов
7. `add-trainee.md` — добавление трейни (5 шагов: ID → паспорт → псевдоним → email → пароль)
8. `trainee-list.md` — список трейни, карточка, активация/деактивация

### system/
9. `webhook.md` — Unitalk webhook (CALL_END), FastAPI endpoint
