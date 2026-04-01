# Онбординг (/start)

## Зачем
При первом запуске (или `/start`) девушка получает пошаговую инструкцию — 3 сообщения, каждое с кнопкой «Далее →». Девушка читает по одному, не спеша. Все сообщения остаются в чате, можно прокрутить вверх и перечитать. Последнее сообщение — рабочее, edit'ится в batch list.

## Как выглядит

### Сообщение 1: Список контактов + [Далее →]
```
<b>━━ 📋 Список контактов ━━</b>

Вам будет выдано 10 контактов для обзвона

Нажмите на номер — откроется карточка
Цвет кнопки показывает статус:
   🔵 — ещё не звонили
   🟢 — дозвонились
   🔴 — не дозвонились

Когда все обработаны — нажмите «🔄 Новый список»

[Далее →]
```

### Сообщение 2: Как звонить + [Далее →]
```
<b>━━ 📞 Как звонить ━━</b>

Откройте карточку контакта и нажмите «📞 Позвонить»

У вас в наушниках пойдут гудки — это значит
звонок идёт. На экране появится надпись
«📞 Звонок идёт... Ожидайте ответа»

Когда звонок завершится, на карточке появится
результат:
   ✅ — вы поговорили с человеком
   📵 — трубку не взяли
   ☎️ — линия была занята
   ❌ — телефон выключен или не существует
   🛑 — заблокирован
   ⚠️ — неизвестная ошибка

Если прошло 30 секунд, а результат не появился —
нажмите «🔄 Обновить»

Чтобы вернуться к списку контактов —
нажмите «◀️ К списку»

[Далее →]
```

### Сообщение 3: После звонка + [✅ Понятно]
```
<b>━━ 🎧 После звонка ━━</b>

Если увидели ✅ — выберите что произошло:
🟢 Хочет в программу · 💬 Интересно, думает · 👎 Не интересно
👨 Мужчина · 🔁 Не поговорили · 🔇 Не слышно

Если увидели 📵 ☎️ ❌ — выберите статус вручную:
🔔 Гудки · ☎️ Занято · 📴 Выключен
⏳ Недоступен · 🔒 Заблокирован · 🚫 Не существует

⚠️ Мы тестируем систему! Внимательно слушайте
что говорит автоответчик и выбирайте точный статус.

Если подходящего статуса нет в списке —
запишите себе что слышали, потом покажете
разработчику.

[✅ Понятно]
```

### После нажатия "Понятно"
Сообщение 3 edit'ится → batch list (список контактов). Сообщения 1–2 остаются в чате навсегда.

## Порядок отправки

```
/start
    ↓
1. reset_keep_cursor() + call_state.reset()
2. msg_1 = bot.send_message(step_contacts, reply_markup=kb_next, parse_mode="HTML")
    ↓ девушка нажимает [Далее →]
    → edit_reply_markup(reply_markup=None) на msg_1
3. msg_2 = bot.send_message(step_calling, reply_markup=kb_next, parse_mode="HTML")
    ↓ девушка нажимает [Далее →]
    → edit_reply_markup(reply_markup=None) на msg_2
4. msg_3 = bot.send_message(step_disposition, reply_markup=kb_understood, parse_mode="HTML")
5. session.save_msg_id(telegram_id, msg_3.message_id)
    ↓ девушка нажимает [✅ Понятно]
    → edit_reply_markup(reply_markup=None) на msg_3
6. msg_3 edit → batch list (or send new if msg_id=None)
```

Только `msg_id` сообщения 3 сохраняется — это рабочее сообщение.
Кнопки на предыдущих сообщениях убираются сразу при нажатии — чтобы не было двойных кликов.

## Возвращающаяся девушка

Если `last_contact_id` есть в Redis (девушка уже работала) — **пропустить сообщения 1–2**, отправить только сообщение с кнопкой "Понятно". Она уже знает правила, не надо повторять.

```
/start (returning)
    ↓
1. reset_keep_cursor() + call_state.reset()
2. msg = bot.send_message(ready_prompt, reply_markup=kb_understood)
   → "Готовы продолжить?" + [✅ Понятно]
3. session.save_msg_id(telegram_id, msg.message_id)
```

## Шаблоны

```python
@dataclass(frozen=True, slots=True)
class OnboardingTemplates:

    @staticmethod
    def step_contacts() -> str:
        """Сообщение 1: Список контактов."""

    @staticmethod
    def step_calling() -> str:
        """Сообщение 2: Как звонить."""

    @staticmethod
    def step_disposition() -> str:
        """Сообщение 3: После звонка."""

    @staticmethod
    def ready_prompt_returning() -> str:
        """Сообщение для возвращающейся девушки."""

    @staticmethod
    def btn_next() -> str:
        """Кнопка Далее →"""

    @staticmethod
    def btn_understood() -> str:
        """Кнопка ✅ Понятно"""
```

## Код

### Изменения в существующих файлах
```
call_bot/features/trainee/
  templates/
    onboarding.py       # ОБНОВИТЬ: help_instruction() → step_contacts() + step_calling() + step_disposition() + btn_next()
  callbacks.py          # ДОБАВИТЬ: action="next_step" в TraineeAction
  handlers/
    start.py            # ОБНОВИТЬ: cmd_start() → отправка msg_1 + kb_next (новая), или ready_prompt + kb_understood (возвращающаяся)
    batch.py            # ДОБАВИТЬ: on_next_step() callback — send следующее сообщение
```

## Edge cases

1. **Stale click (Redis flushed):** если `get_onboarding_step()` возвращает `None` → `callback.answer()` молча. Кнопка из старой сессии, данных нет, продолжать некуда.
2. **Empty DB (0 контактов):** `BatchExhaustedError` + `msg_id=None` → отправить новое сообщение с `BatchListTemplates.batch_empty()`. Если `msg_id` есть → `render_batch_list` с пустым списком.

## Ошибки

Нет специфичных ошибок — только отправка сообщений. Если Telegram API упал — стандартная обработка через middleware.
