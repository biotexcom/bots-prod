# Phase 15 — Manager Flow Rework (Design)
## Summary
Add `/help` command with detailed instruction, configure bot info at startup (`set_my_name`, `set_my_description`, `set_my_short_description`, `set_my_commands`). `/start` behaviour unchanged — goes directly to `batch_list`.
## Flow
```
/start → batch_list (10 контактов) — без изменений
/help  → обычное сообщение с инструкцией (не dialog)
```
## Bot Info at Startup
`_setup_bot_info(bot)` called via `dp.startup.register()`. Sets 4 things:

| Method | ru | uz |
|--------|----|----|
| `set_my_name` | Call Bot | Call Bot |
| `set_my_description` | Бот помогает организовать обзвон контактов: получайте списки, звоните прямо из чата и отмечайте результат каждого звонка | Bot kontaktlarga qo'ng'iroq qilishni tashkil etadi: ro'yxatlarni oling, chat orqali qo'ng'iroq qiling va har bir qo'ng'iroq natijasini belgilang |
| `set_my_short_description` | Бот для организации обзвона контактов и учёта результатов звонков | Kontaktlarga qo'ng'iroq qilish va natijalarni hisobga olish uchun bot |
| `set_my_commands /start` | Получить контакты | Kontaktlarni olish |
| `set_my_commands /help` | Инструкция | Ko'rsatma |
## `/help` Handler
Обычный хендлер (не dialog), отправляет текст инструкции:
```python
# features/manager/handlers/help.py
help_router = Router(name="manager_help")

@help_router.message(Command("help"))
async def on_help(message: Message) -> None:
    await message.answer(ManagerTemplates.help_instruction())
```
Порядок в `register_all()`: `start_router` → `help_router` → `dialog`.
Dialog не затрагивается — `/help` просто отправляет сообщение в чат.
## Help Instruction Text
**ru:**
```
Как работать с ботом:

1. Нажмите /start — вы получите список из 10 контактов
2. Нажмите на номер контакта — откроется анкета
3. Нажмите кнопку 📞 — начнётся звонок
4. После разговора нажмите «Результат»
5. Отметьте: «Дозвонился» или «Не дозвонился»
6. Бот вернёт вас к списку
7. Когда все контакты обработаны — нажмите «Получить новый список»
```
**uz:**
```
Bot bilan ishlash:

1. /start bosing — 10 ta kontakt ro'yxati chiqadi
2. Kontakt raqamini bosing — anketa ochiladi
3. 📞 tugmasini bosing — qo'ng'iroq boshlanadi
4. Suhbatdan so'ng «Natija» tugmasini bosing
5. Belgilang: «Javob berdi» yoki «Javob bermadi»
6. Bot sizni ro'yxatga qaytaradi
7. Barcha kontaktlar tugagach — «Yangi ro'yxat olish» bosing
```
## Files to Change
```
Modify:
  call_bot/templates/bot_description.py       — add bot_name(), short_description(), cmd_help()
  call_bot/features/manager/templates.py      — add help_instruction() (replace existing instruction())
  call_bot/features/manager/handlers/__init__.py — include help_router
  main.py                                     — add _setup_bot_info() to startup

Create:
  call_bot/features/manager/handlers/help.py  — /help handler

No changes:
  services, repositories, middleware, dialog windows
```
## Decisions
- `/start` shows `batch_list` immediately — no instruction screen
- `/help` is a plain message, not a dialog window (avoids interrupting active dialog)
- `set_my_name("Call Bot")` same on both languages (no `_t`)
- Handler order: `start_router` → `help_router` → `dialog` (ContentFilterMiddleware on dialog blocks stray messages)
## Out of Scope (future phases)
- **Блокировка нового списка** — не выдавать новый батч пока менеджер не обработал текущий (Phase 17)
- **Интеграция с Unitalk** — проверка реальных звонков через API телефонии, кнопки результата только после звонка (Phase 18)
