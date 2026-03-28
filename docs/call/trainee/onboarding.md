# Онбординг (/start)

## Зачем
При первом запуске (или `/start`) девушка получает пошаговую инструкцию — отдельное сообщение на каждую тему. Все сообщения остаются в чате, можно прокрутить вверх и перечитать. Последнее сообщение — рабочее, edit'ится в batch list.

## Как выглядит

### Сообщение 1: Как звонить
```
━━ 📞 Как звонить ━━

1. Нажмите «✅ Понятно» — появится список из 10 контактов
2. Нажмите на номер (1–10) — откроется карточка
3. Цвет кнопки показывает результат:
   🔵 синяя — ещё не звонили
   🟢 зелёная — дозвонились
   🔴 красная — не дозвонились
4. Нажмите «📞 Позвонить» — начнётся звонок
5. Подождите — результат появится сам (до 1 минуты)
6. ⏱ Говорите по телефону не более 10 минут!
7. Когда все обработаны — нажмите «🔄 Новый список»
```

### Сообщение 2: Как редактировать
```
━━ ✏️ Как редактировать ━━

8. Нажмите «✏️ Редактировать» на карточке
9. Выберите поле (имя, город, возраст и др.)
10. Введите значение → нажмите «✅ Готово»
11. Данные сохранятся автоматически
```

### Сообщение 3: Статусы и таблица
```
━━ 📊 Статусы звонка ━━

12. После дозвона выберите результат разговора
13. Данные автоматически сохранятся в вашу таблицу
14. Таблицу можно открыть в Google Sheets
```

### Сообщение 4: Telegram
```
━━ ✈️ Сообщение в Telegram ━━

15. После дозвона нажмите «✈️ Написать в Telegram»
16. Бот отправит сообщение контакту от вашего имени
17. Если Telegram недоступен — попросите открыть доступ
```

### Сообщение 5: Проблемы + Понятно
```
━━ ❓ Если что-то пошло не так ━━

• Звонок завис — нажмите «🔄 Обновить»
• Карточка не обновилась — нажмите /start
• Прогресс не потеряется

[✅ Понятно]
```

### После нажатия "Понятно"
Сообщение 5 edit'ится → batch list (список контактов). Сообщения 1–4 остаются в чате навсегда.

## Порядок отправки

```
/start
    ↓
1. reset_keep_cursor() + call_state.reset()
2. bot.send_message(msg_1)     # Как звонить
3. bot.send_message(msg_2)     # Как редактировать
4. bot.send_message(msg_3)     # Статусы и таблица
5. bot.send_message(msg_4)     # Telegram
6. msg = bot.send_message(msg_5, reply_markup=kb_understood)
7. session.save_msg_id(telegram_id, msg.message_id)
```

Только `msg_id` сообщения 5 сохраняется — это рабочее сообщение.

## Повторный /start

При повторном `/start` девушка получает все 5 сообщений заново. Старые остаются в истории чата (Telegram не удаляет чужие сообщения старше 48ч). Это нормально — девушка и так нажимает /start только при проблемах.

## Возвращающаяся девушка

Если `last_contact_id` есть в Redis (девушка уже работала) — **пропустить сообщения 1–4**, отправить только сообщение 5 с кнопкой "Понятно". Она уже знает правила, не надо повторять.

```
/start (returning)
    ↓
1. reset_keep_cursor() + call_state.reset()
2. msg = bot.send_message(msg_5_short, reply_markup=kb_understood)
   → "Готовы продолжить?" + [✅ Понятно]
3. session.save_msg_id(telegram_id, msg.message_id)
```

## Шаблоны

Каждое сообщение — отдельный `@staticmethod` в `OnboardingTemplates`:

```python
@dataclass(frozen=True, slots=True)
class OnboardingTemplates:

    @staticmethod
    def step_calling() -> str:
        """Сообщение 1: Как звонить."""
        return _t(ru="━━ 📞 Как звонить ━━\n\n...", uz="━━ 📞 Qanday qo'ng'iroq qilish ━━\n\n...")

    @staticmethod
    def step_editing() -> str:
        """Сообщение 2: Как редактировать."""
        return _t(ru="━━ ✏️ Как редактировать ━━\n\n...", uz="━━ ✏️ Qanday tahrirlash ━━\n\n...")

    @staticmethod
    def step_statuses() -> str:
        """Сообщение 3: Статусы и таблица."""
        return _t(ru="━━ 📊 Статусы звонка ━━\n\n...", uz="━━ 📊 Qo'ng'iroq statuslari ━━\n\n...")

    @staticmethod
    def step_telegram() -> str:
        """Сообщение 4: Telegram."""
        return _t(ru="━━ ✈️ Сообщение в Telegram ━━\n\n...", uz="━━ ✈️ Telegramga xabar ━━\n\n...")

    @staticmethod
    def step_problems() -> str:
        """Сообщение 5: Проблемы + Понятно."""
        return _t(ru="━━ ❓ Если что-то пошло не так ━━\n\n...", uz="━━ ❓ Muammo bo'lsa ━━\n\n...")

    @staticmethod
    def ready_prompt_returning() -> str:
        """Сообщение для возвращающейся девушки."""
        return _t(ru="Готовы продолжить?", uz="Davom etishga tayyormisiz?")

    @staticmethod
    def btn_understood() -> str:
        return _t(ru="✅ Понятно", uz="✅ Tushunarli")
```

## Обновление при добавлении новой фичи

Когда реализуется новая фича:
1. Добавить/обновить соответствующий `step_*()` метод
2. Если фича крупная — добавить новое сообщение (step 6, 7...)
3. Номера шагов в текстах — сквозные (1–17+), обновить при изменении порядка

## Код

### Изменения в существующих файлах
```
call_bot/features/trainee/
  templates/
    onboarding.py       # ОБНОВИТЬ: help_instruction() → step_calling() + step_editing() + ...
  handlers/
    start.py            # ОБНОВИТЬ: cmd_start() → 5 сообщений вместо 2
```

### Логика в start.py
```python
async def cmd_start(message, session, call_state):
    telegram_id = message.from_user.id
    await session.reset_keep_cursor(telegram_id)
    await call_state.reset(telegram_id)

    last_id = await session.get_last_contact_id(telegram_id)
    if last_id is None:
        # Новая девушка — полный онбординг
        await message.answer(OnboardingTemplates.step_calling())
        await message.answer(OnboardingTemplates.step_editing())
        await message.answer(OnboardingTemplates.step_statuses())
        await message.answer(OnboardingTemplates.step_telegram())

    # Рабочее сообщение (для всех)
    prompt = (
        OnboardingTemplates.step_problems()
        if last_id is None
        else OnboardingTemplates.ready_prompt_returning()
    )
    msg = await message.answer(prompt, reply_markup=kb_understood)
    await session.save_msg_id(telegram_id, msg.message_id)
```

## Ошибки

Нет специфичных ошибок — только отправка сообщений. Если Telegram API упал — стандартная обработка через middleware.
