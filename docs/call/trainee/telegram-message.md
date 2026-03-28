# Автосообщение в Telegram

## Зачем
После успешного звонка (ANSWER) трейни нажимает кнопку — система автоматически отправляет шаблонное сообщение контакту в Telegram от имени аккаунта менеджера. Контакт получает сообщение с именем трейни, ссылкой на сайт и Instagram клиники.

## Кастомные эмодзи (Bot API 9.4+)

Используем кастомные эмодзи из Telegram-стикерпаков для брендинга:

| Где | Что | Как |
|-----|-----|-----|
| Кнопка "Написать в Telegram" | Логотип Telegram | `icon_custom_emoji_id` на `InlineKeyboardButton` |
| Кнопка "Повторить отправку" | Логотип Telegram | `icon_custom_emoji_id` на `InlineKeyboardButton` |
| Текст "Отправлено в Telegram" | Логотип Telegram | `MessageEntity(type="custom_emoji")` |
| Текст "Telegram недоступен" | Иконка блокировки/🚫 | `MessageEntity(type="custom_emoji")` |

**Требование:** владелец бота должен иметь Telegram Premium.

**Как получить `custom_emoji_id`:** отправить кастомный эмодзи в чат → прочитать через Bot API `getUpdates` → поле `entities[].custom_emoji_id`. Сохранить ID в конфиге `Settings.call.tg_emoji_id` / `Settings.call.tg_unavailable_emoji_id`.

**Fallback:** если Premium нет или ID не настроен — использовать обычные Unicode: ✈️ и 🚫.

## Как выглядит

### Карточка после звонка (ANSWER) — до отправки
```
📋 Карточка контакта
📞 +998901234567
👤 Иванова Мария
🏙 Ташкент
🎂 Возраст: 28
📏 Рост: 168 см
⚖️ Вес: 55 кг

✅ Дозвонилась (45 сек)

[⟨TG-лого⟩ Написать в Telegram]
[◀️ К списку]
```

### После успешной отправки
```
📋 Карточка контакта
📞 +998901234567
👤 Иванова Мария
...

✅ Дозвонилась (45 сек)
⟨TG-лого⟩ Отправлено в Telegram

[◀️ К списку]
```
Кнопка "Написать в Telegram" исчезает. Статус с логотипом Telegram остаётся на карточке.

### После ошибки отправки
```
📋 Карточка контакта
📞 +998901234567
👤 Иванова Мария
...

✅ Дозвонилась (45 сек)
⟨🚫-лого⟩ Telegram недоступен

[⟨TG-лого⟩ Повторить отправку]
[◀️ К списку]
```
Кнопка меняется на "Повторить отправку". Трейни может попросить контакта открыть доступ (она ещё разговаривает по телефону) и нажать повторно.

## Кнопки

| Кнопка | Callback action | Когда видна | Что делает |
|--------|----------------|-------------|------------|
| ⟨TG⟩ Написать в Telegram | `send_tg` | Результат = ANSWER, сообщение ещё не отправлено | Telethon: import contact → send message |
| ⟨TG⟩ Повторить отправку | `send_tg` | Результат = ANSWER, предыдущая попытка неудачна | Повторная попытка отправки |
| ◀️ К списку | `back` | Всегда | Возврат к batch list |

Один и тот же callback `send_tg` — хендлер не различает первую попытку и повтор.

## Флоу А: Успешная отправка

```
1. Webhook CALL_END → result = ANSWER
2. Карточка edit'ится: добавляется "✅ Дозвонилась" + кнопка [✈️ Написать в Telegram]
3. Трейни нажимает ✈️
4. Хендлер: читает phone из Contact, pseudonym из Manager
5. TelegramSenderService.send_message(phone, pseudonym)
   → Telethon: contacts.importContacts(phone)
   → Telethon: send_message(user, text)
6. RedisCallState: сохраняем tg_sent = true
7. Карточка edit'ится: "✅ Отправлено в Telegram", кнопка ✈️ убирается
```

## Флоу Б: Контакт не найден в Telegram

```
1–4. Как в Флоу А
5. TelegramSenderService.send_message(phone, pseudonym)
   → Telethon: contacts.importContacts(phone)
   → контакт не найден (нет Telegram или номер не привязан)
6. RedisCallState: сохраняем tg_sent = false, tg_error = "not_found"
7. Карточка edit'ится: "❌ Telegram недоступен", кнопка → [✈️ Повторить отправку]
```

## Флоу В: Приватность контакта запрещает сообщения

```
1–4. Как в Флоу А
5. TelegramSenderService.send_message(phone, pseudonym)
   → Telethon: contacts.importContacts(phone) → пользователь найден
   → Telethon: send_message(user, text) → UserPrivacyRestrictedError
6. RedisCallState: tg_sent = false, tg_error = "privacy"
7. Карточка edit'ится: "❌ Telegram недоступен", кнопка → [✈️ Повторить отправку]
8. Трейни по телефону: "Откройте пожалуйста доступ к сообщениям в Telegram"
9. Трейни нажимает [✈️ Повторить отправку] → Флоу А или Б
```

## Флоу Г: Telethon сервис недоступен

```
1–4. Как в Флоу А
5. TelegramSenderService.send_message(phone, pseudonym)
   → ConnectionError / AuthKeyError / SessionExpiredError
6. logger.error("telethon_send_failed", ...) → TelegramErrorHandler → алерт менеджеру
7. Карточка: "⚠️ Сервис временно недоступен"
8. Кнопка остаётся [✈️ Написать в Telegram]
```

## Флоу Д: Результат звонка ≠ ANSWER

```
1. Webhook CALL_END → result = NOANSWER / BUSY / FAIL
2. Карточка edit'ится: "📵 Абонент не ответил" (или другой статус)
3. Кнопка ✈️ НЕ показывается — нет смысла писать если не дозвонились
```

## Шаблон сообщения

Текст, который получает контакт в Telegram:

```
Здравствуйте! Это {псевдоним}, мы только что с вами общались 😊
Менеджер репродуктивной клиники Biotexcom.

Подписывайтесь, чтобы быть на связи:
🌐 biotexcom.com
📸 instagram.com/biotexcom
```

- `{псевдоним}` — поле `pseudonym` из таблицы `public.managers`
- Ссылки на сайт и Instagram — из конфига (`Settings.call.company_website`, `Settings.call.company_instagram`)
- Текст шаблона — в `TelegramMessageTemplates.outgoing_message(pseudonym, website, instagram)`

## Ошибки

| Ошибка | Тип | Что видит трейни | Что дальше |
|--------|-----|------------------|------------|
| Контакт не найден в Telegram | Ожидаемая (UserError) | `❌ Telegram недоступен` | Кнопка "Повторить" |
| Приватность запрещает | Ожидаемая (UserError) | `❌ Telegram недоступен` | Кнопка "Повторить", трейни просит открыть |
| Telethon disconnect / auth error | Инфра (InfraError) | `⚠️ Сервис временно недоступен` | Кнопка остаётся, logger.error → алерт |
| PeerFloodError (rate limit) | Инфра (InfraError) | `⚠️ Сервис временно недоступен` | logger.error → алерт, ждать |

Трейни **не** видит технических деталей ошибки. "Telegram недоступен" — для пользовательских, "Сервис недоступен" — для инфраструктурных.

## Данные

### RedisCallState — новые поля в JSON blob
```json
{
  "started_at": 1711612800.0,
  "phone": "+998901234567",
  "result": "ANSWER",
  "seconds_talk": 45,
  "before_call_error": null,
  "lang": "ru",
  "tg_sent": true,
  "tg_error": null
}
```

| Поле | Тип | Описание |
|------|-----|----------|
| `tg_sent` | `bool \| None` | `null` — не пытались, `true` — отправлено, `false` — ошибка |
| `tg_error` | `str \| None` | `null` — нет ошибки, `"not_found"` / `"privacy"` / `"infra"` |

### Settings — новые поля
```python
class CallBotConfig(BaseModel):
    # ... существующие ...
    # Telethon (автосообщения в Telegram)
    telethon_api_id: int = 0
    telethon_api_hash: str = ""
    telethon_session_path: str = ""
    # Шаблон сообщения
    company_website: str = "biotexcom.com"
    company_instagram: str = "instagram.com/biotexcom"
    # Кастомные эмодзи (Bot API 9.4+, требует Premium)
    tg_emoji_id: str = ""              # custom_emoji_id логотипа Telegram
    tg_unavailable_emoji_id: str = ""  # custom_emoji_id иконки "недоступен" (🚫/🔒)
```

### Manager.pseudonym — существующее поле
Поле `pseudonym` уже есть в таблице `public.managers` (заполняется при добавлении трейни, шаг 3).

## Сообщения

| # | Сообщение | Что меняется |
|---|-----------|-------------|
| Карточка (msg_id) | Одно сообщение, edit'ится | Добавляется строка "✅ Отправлено в Telegram" или "❌ Telegram недоступен" |

Новых сообщений не создаётся. Всё через edit существующей карточки.

## Архитектура

### Новые файлы
```
libs/
  telethon_client.py              # TelethonClient — connect/disconnect/send_message/import_contact

call_bot/
  services/
    telegram_sender.py            # TelegramSenderService — бизнес-логика отправки
    protocols.py                  # + TelegramMessageSender protocol
  providers/
    telethon.py                   # TelethonProvider (APP: TelethonClient, TelegramSenderService)
  features/trainee/
    templates/
      telegram_message.py         # TelegramMessageTemplates — outgoing_message, статусы, кнопки

scripts/
  create_session.py               # Одноразовый скрипт авторизации Telethon
```

### Слои
```
card.py (handler)
  → on_send_telegram(callback)
  → TelegramMessageSender.send(phone, pseudonym)    # Protocol
    → TelegramSenderService.send(phone, pseudonym)   # Реализация
      → TelethonClient.send_message(phone, text)     # Инфра
  → RedisCallState.set_tg_result(telegram_id, contact_id, sent, error)
  → render_card(...)  # re-render с новым состоянием
```

### TelethonClient (libs/)
```python
class TelethonClient:
    """Async Telethon wrapper — APP scope, one instance."""

    __slots__ = ("_client", "_connected")

    async def connect(self) -> None: ...
    async def disconnect(self) -> None: ...
    async def send_message(self, phone: str, text: str) -> None:
        """Import contact by phone → send message. Raises on failure."""
        ...
```

- APP scope (один инстанс на весь процесс)
- `connect()` в `main.py startup`, `disconnect()` в `finally` block
- `@stamina.retry` на `send_message` для transient ошибок

### TelegramSenderService (call_bot/)
```python
class TelegramSenderService:
    """Send template message via Telethon."""

    __slots__ = ("_client", "_website", "_instagram")

    async def send(self, phone: str, pseudonym: str) -> None:
        """Build message from template, send via TelethonClient."""
        text = TelegramMessageTemplates.outgoing_message(
            pseudonym=pseudonym,
            website=self._website,
            instagram=self._instagram,
        )
        await self._client.send_message(phone, text)
```

### Dishka wiring
```python
class TelethonProvider(Provider):
    scope = Scope.APP

    @provide
    async def telethon_client(self, settings: Settings) -> AsyncIterator[TelethonClient]:
        client = TelethonClient(
            api_id=settings.call.telethon_api_id,
            api_hash=settings.call.telethon_api_hash,
            session_path=settings.call.telethon_session_path,
        )
        await client.connect()
        yield client
        await client.disconnect()

    @provide
    def sender(self, client: TelethonClient, settings: Settings) -> TelegramSenderService:
        return TelegramSenderService(
            client=client,
            website=settings.call.company_website,
            instagram=settings.call.company_instagram,
        )
```

### Handler (в card.py)
```python
@router.callback_query(TraineeAction.filter(F.action == "send_tg"))
@inject
async def on_send_telegram(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    sender: FromDishka[TelegramMessageSender],
    call_state: FromDishka[RedisCallState],
    card_fetcher: FromDishka[CardDataFetcher],
    session: FromDishka[RedisTraineeSession],
    manager_reader: FromDishka[ManagerAuthChecker],
) -> None: ...
```

## Отмена и прерывание

- Трейни нажала ◀️ К списку — карточка с текущим tg_sent/tg_error сохраняется в Redis
- Трейни вернулась к контакту — видит тот же статус (отправлено/ошибка/кнопка)
- /start — сбрасывает call state (tg_sent тоже), начинает заново

## Условия показа кнопки

Кнопка ✈️ показывается **только** при совпадении ВСЕХ условий:
1. `result == ANSWER` (дозвонились)
2. `tg_sent != true` (ещё не отправлено)
3. `tg_error != "not_found"` после 2-й попытки НЕ блокируем — трейни может попросить зарегистрироваться

Упрощённо: кнопка видна при ANSWER и `tg_sent != true`.

## Авторизация Telethon (одноразовая настройка)

```bash
# 1. Получить api_id и api_hash на my.telegram.org
# 2. Запустить скрипт:
python scripts/create_session.py
# 3. Ввести номер менеджера + код из Telegram
# 4. Файл sessions/manager.session создан
# 5. Добавить в .env:
CALL__TELETHON_API_ID=12345678
CALL__TELETHON_API_HASH=abc123...
CALL__TELETHON_SESSION_PATH=./sessions/manager.session
CALL__COMPANY_WEBSITE=biotexcom.com
CALL__COMPANY_INSTAGRAM=instagram.com/biotexcom
```

Session файл добавить в `.gitignore`.

## Обновление инструкции

Добавить в `OnboardingTemplates.help_instruction()`:

**RU:**
```
━━ Сообщение в Telegram ━━
14. После дозвона нажмите «✈️ Написать в Telegram»
15. Бот отправит сообщение контакту от вашего имени
16. Если Telegram недоступен — попросите открыть доступ
```

**UZ:**
```
━━ Telegramga xabar ━━
14. Qo'ng'iroqdan keyin «✈️ Telegramga yozish» bosing
15. Bot kontaktga sizning nomingizdan xabar yuboradi
16. Telegram mavjud bo'lmasa — ruxsat ochishni so'rang
```
