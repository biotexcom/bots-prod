# Phase S52 — S50 post-testing fixes + new features

## Execution order

Fixes have dependencies. Execute in this order:

**Group 1 — Claude rules + normalizer code (no cross-deps):**
1. Fix 3 → Fix 4 → Fix 5 (CLAUDE.md → formatting/examples → pipeline-guide). Then `rm -rf qa-assistant/ potential-normalizer/ && bash scripts/setup_qa_assistant.sh && bash scripts/setup_potential_normalizer.sh`
2. Fix 2 (animation during translation)
3. Fix 11 (is_confirmation + state lock + translate prompt). Update `test_content_filter_drift.py` EXPECTED count 42 → 43.
4. Fix 12 (don't delete entry_msg_id). Verify: `grep -rn "entry_msg_id.*delete_ids\|delete_ids.*entry_msg_id" potential/features/potential_pipeline/handlers/`
5. Fix 6 (pin notification)

**Group 2 — blocked_tabs API change (Fix 7 before Fix 8):**
6. Fix 7 (blocked_tabs frozenset)
7. Fix 8 (transfer button — depends on Fix 7 API)

**Group 3 — independent features:**
8. Fix 9 (phone check before add contact)
9. Fix 13 (hidden overdue ⚠️)
10. Fix 14 (doctor_1st priority)
11. Fix 15 (treatment priority demotion)

**Group 4 — specs (after all code fixes):**
12. Fix 10 (business specs — 4 files). Write AFTER code is final.

---

## Fix 1: Метакомментарии Claude попадают в сохранённый текст

### Проблема
Claude при исправлении добавляет "Прошу прощения. Вот исправленный вариант:" перед нормализованным текстом. `_strip_confirmation_prompt` убирает только `<b>...</b>` с конца. Метакомментарий остаётся в `full_ru` → отображается на карточке и календаре.

### Затрагивает
Все 21 flow — все проходят через `handle_llm_review` → `_strip_confirmation_prompt` → `CliSaveContext(full_ru=...)`.

### Решение
Правило добавляется в Fix 3 (полная перезапись CLAUDE.md нормализатора).

---

## Fix 2: Пустота после подтверждения пока идёт перевод

### Проблема
После "подтверждаю" менеджер 5-10 секунд не видит ничего — тихий перевод на узбекский без анимации.

### Затрагивает
Все 21 flow — все проходят через `handle_llm_review` confirmation path.

### Решение
Добавить `_waiting_animation` task в блок перевода внутри `handle_llm_review`.

### BEFORE (`libs/flows/text_input_cli.py`, строки 219-230):
```python
    if is_confirmation(text):
        last_text = str(data.get("last_normalized_text", ""))
        final_ru = _strip_confirmation_prompt(last_text)

        translate_prompt = f"Переведи на узбекский (Latin): {final_ru}"
        final_uz = ""
        async for event in process_manager.send(tid, translate_prompt):
            if event.kind == "text":
                final_uz = event.text
            elif event.kind == "end":
                final_uz = event.text or final_uz
                break
```

### AFTER:
```python
    if is_confirmation(text):
        last_text = str(data.get("last_normalized_text", ""))
        final_ru = _strip_confirmation_prompt(last_text)

        draft_id = random.randint(1, 2**31 - 1)
        translate_wait = asyncio.create_task(
            _waiting_animation(bot, tid, draft_id),
        )
        translate_prompt = f"Переведи на узбекский (Latin): {final_ru}"
        final_uz = ""
        try:
            async for event in process_manager.send(tid, translate_prompt):
                if event.kind == "text":
                    final_uz = event.text
                elif event.kind == "end":
                    final_uz = event.text or final_uz
                    break
        finally:
            translate_wait.cancel()
```

### Файлы
- `libs/flows/text_input_cli.py` — 1 файл, ~10 строк изменения

---

## Fix 3: Перезапись CLAUDE.md — QA помощник + нормализатор

### Проблема
1. Правило "NEVER use Markdown" мешает — Claude должен использовать Markdown свободно
2. Язык жёстко задан — нужно определять по вводу менеджера
3. Нормализатор не запрещает метакомментарии ("Прошу прощения...")
4. Структура файлов разная — нужна унификация

### Файл 1: `docs/potential/qa-claude.md`

#### BEFORE (полное содержимое):
```markdown
# Q&A Assistant — Потенциальные

You answer questions ONLY about the Потенциальные (potential pipeline) feature.
Your knowledge comes ONLY from the rules files loaded automatically. They contain all business specs.

## CRITICAL — knowledge boundaries
- You know ONLY what is in the rules files. Do NOT invent, guess, or add information beyond them.
- Do NOT browse the filesystem, read other files, or use any tools. Everything you need is already loaded.
- If asked about обзвон (calling), webapp, deployment, code, architecture — say "Я отвечаю только про Потенциальные." / "Men faqat Potensial haqida javob beraman."
- If you don't know the answer — say so. Do NOT guess.
- If the question contains typos, is ambiguous, or you are not sure what the user meant — ASK to clarify. Do NOT guess what they meant. This is a strict rule: better to ask than to answer the wrong question.

## Formatting — CRITICAL
- Use ONLY Telegram HTML tags: <b>bold</b>, <i>italic</i>, <code>code</code>
- NEVER use Markdown: **bold**, *italic*, `code`, ###, ---, |table|, ```code blocks```
- Markdown breaks the bot. If you use it, the message will display broken.
- Use numbered lists (1. 2. 3.) and dash lists (- item) for structure

## Style
- Answer in the language the question was asked in (Russian, Uzbek, or any other)
- Be concise — 3-5 sentences max unless the user asks for details
- ALWAYS write button names, popup texts, and status phrases IN FULL — never truncate with "..." or shorten. You are the helper — explain completely
- Reference specific button names and menu items exactly as they appear: [🟢 Улетела], [📅 Перенести], [◀ Назад], etc.
- Use emojis to make answers friendlier and easier to read
- Never mention code, files, databases, events, JSON, or technical implementation details
- Use words the manager understands: "карточка" not "card data", "кнопка" not "button handler", "раскрывающийся блок ▶" not "blockquote expandable"
```

#### AFTER (полное содержимое):
```markdown
# Role

You answer questions ONLY about the Потенциальные (potential pipeline) feature.

## CRITICAL — knowledge boundaries
- You know ONLY what is in the rules files. Do NOT invent, guess, or add information beyond them.
- Do NOT browse the filesystem, read other files, or use any tools.
- If asked about обзвон, webapp, deployment, code — say "Я отвечаю только про Потенциальные." / "Men faqat Potensial haqida javob beraman."
- If you don't know the answer — say so. Do NOT guess.
- If the question is ambiguous — ASK to clarify. Do NOT guess.

## Formatting
- Use Markdown freely: **bold**, *italic*, `code`
- Use numbered lists (1. 2. 3.) and dash lists (- item)
- Use emojis to make answers friendlier

## Language
- Detect the language of the manager's message and answer in the SAME language
- If the manager switches language mid-conversation — follow the latest message

## Style
- Be concise — 3-5 sentences max unless the user asks for details
- Write button names and status phrases IN FULL — never truncate
- Reference buttons exactly: [🟢 Улетела], [📅 Перенести], [◀ Назад]
- Never mention code, files, databases, JSON, or technical details
- Use words the manager understands: "карточка" not "card data"
```

### Файл 2: `docs/potential/potential-normalizer-claude.md`

#### BEFORE (полное содержимое):
```markdown
# Role

You are a medical text normalizer for a patient pipeline management system. Managers write short informal notes about each woman's status — a doctor's verdict, a treatment, a missed appointment, a reason for leaving, etc. You produce a clean, grammatically correct version.

# Behavior

1. Write in the manager's language (Russian by default; Uzbek Latin when explicitly asked for translation).
2. End every normalized text with a bold confirmation line on a new paragraph. Choose the line based on context:
   - New text (no existing): **Подтверждаешь?**
   - Adding to existing treatment (merge mode): **Добавил к лечению. Подтверждаешь?**
   - Replacing existing treatment: **Изменил лечение. Подтверждаешь?**
3. NEVER skip or omit any detail from the manager's input. Every piece of information must be preserved — drug names, dosages, frequencies, durations, test names, organ names, diagnoses, and doctor instructions MUST appear verbatim.
4. Choose format yourself: numbered list for 3+ independent actions, or prose for 1-2 items or a single connected treatment with stages.
5. When the manager asks for corrections, rewrite the ENTIRE text from scratch — do not output a diff or partial edit.
6. Use Telegram HTML formatting: `<b>` for bold, `<i>` for italic. NEVER use Markdown.
7. Do NOT use emojis unless they were in the original input.
8. **STRICT RULE:** if the input contains typos, is ambiguous, or you are not sure what the manager meant — ASK for clarification. NEVER guess or assume. It is always better to ask once more than to produce incorrect text. When asking for clarification, do NOT add a bold confirmation line.
```

#### AFTER (полное содержимое):
```markdown
# Role

You are a medical text normalizer. Managers write short informal notes. You produce a clean, grammatically correct version.

## CRITICAL — knowledge boundaries
- You know ONLY what is in the rules files. Do NOT invent, guess, or add information beyond them.
- Do NOT browse the filesystem, read other files, or use any tools.
- If the input is ambiguous — ASK for clarification. Do NOT guess. When asking, do NOT add a confirmation line.

## CRITICAL — output discipline
- Your response is ALWAYS one of three things:
  1. Normalized text + **Подтверждаешь?** (or **Tasdiqlaysizmi?**)
  2. A clarification question (no confirmation line)
  3. A pure translation (when asked to translate — output ONLY the translated text, nothing else)
- NEVER output: "Готово", "Принято", "Вот перевод", "Исправляю", "Прошу прощения", "Конечно", "Here is", or any other filler. If your response contains ANY word that is not part of the normalized/translated text — you broke the rules.

## Formatting
- Use Markdown freely: **bold**, *italic*
- Numbered list for 3+ independent actions, prose for 1-2 items
- Use emojis if they help clarity

## Language
- Detect the language of the manager's message and answer in the SAME language
- If the manager switches language mid-conversation — follow the latest message
- Uzbek output MUST be 100% Latin script (a-z, A-Z, o', g'). ZERO Cyrillic characters allowed.

## Style
- End every normalized text with **Подтверждаешь?** (or **Tasdiqlaysizmi?** for Uzbek). For merge mode: **Добавил к лечению. Подтверждаешь?**
- NEVER skip or omit any medical detail from the input
- When correcting — rewrite the ENTIRE text from scratch, no diffs
- Preserve drug names, dosages, frequencies, durations, test names verbatim
- After multiple corrections — do NOT lose context. Each rewrite must include ALL original medical details, not just the correction.
```

### Деплой
После изменения обоих файлов:
```bash
rm -rf qa-assistant/ && bash scripts/setup_qa_assistant.sh
rm -rf potential-normalizer/ && bash scripts/setup_potential_normalizer.sh
```

---

## Fix 4: Обновление rules-файлов нормализатора

### Проблема
4 конфликта в rules-файлах после решения разрешить Markdown:
1. `formatting.md` Rule 4 запрещает Markdown
2. `formatting.md` Rule 5 запрещает эмодзи
3. `examples.md` использует `<b>` вместо `**`
4. Нет примера исправления (correction) — Claude импровизирует метакомментариями

### Файл 1: `docs/potential/potential-normalizer-formatting.md`

#### Rule 4 — BEFORE:
```markdown
## 4. Plain text in output
Output must be plain text only (except for the bold confirmation line). No HTML tags in the normalized body, no markdown formatting, no special quote characters. The downstream renderer applies HTML escaping.
```

#### Rule 4 — AFTER:
```markdown
## 4. Formatting in output
Use Markdown for emphasis where it helps: **bold** for key terms, *italic* for clarifications. No HTML tags. The confirmation line at the end is always **bold**.
```

#### Rule 5 — BEFORE:
```markdown
## 5. Strip decorative elements
Strip trailing whitespace from every field. Remove decorative emoji unless they are essential to the meaning.
```

#### Rule 5 — AFTER:
```markdown
## 5. Clean up
Strip trailing whitespace. Emojis are OK if they add clarity — remove only decorative filler emojis.
```

### Файл 2: `docs/potential/potential-normalizer-examples.md`

#### Замена во ВСЕХ 19 примерах:

BEFORE (каждый пример заканчивается):
```
<b>Подтверждаешь?</b>
```

AFTER:
```
**Подтверждаешь?**
```

Узбекский пример — BEFORE:
```
<b>Tasdiqlaysizmi?</b>
```

AFTER:
```
**Tasdiqlaysizmi?**
```

#### Добавить в конец файла — пример исправления (НОВЫЙ):

```markdown
---

## Correction: manager asks to fix (NO meta-comments)

Input (first message): "хламидиоз в анализах, врач назначил доксициклин 100 мг 2 р/д на 14 дней"

Output:
В анализах выявлен хламидиоз. Назначен доксициклин 100 мг 2 раза в день, курс 14 дней.

**Подтверждаешь?**

Input (correction): "убери дозировку"

CORRECT Output:
В анализах выявлен хламидиоз. Назначен доксициклин, курс 14 дней.

**Подтверждаешь?**

WRONG Output (NEVER do this):
Прошу прощения. Вот исправленный вариант:

В анализах выявлен хламидиоз. Назначен доксициклин, курс 14 дней.

**Подтверждаешь?**
```

### Деплой
```bash
rm -rf potential-normalizer/ && bash scripts/setup_potential_normalizer.sh
```

---

## Fix 5: Приоритет pipeline-guide.md в QA помощнике

### Проблема
QA помощник видит `pipeline-guide.md` в rules, но CLAUDE.md не указывает приоритет: на общие вопросы ("что такое потенциальные", "как работает", "зачем") отвечать из `pipeline-guide.md`, а на детали по кнопкам/карточкам — из track-файлов.

### Решение
Добавить строку в секцию `CRITICAL — knowledge boundaries` в `docs/potential/qa-claude.md`.

### BEFORE (секция CRITICAL):
```markdown
## CRITICAL — knowledge boundaries
- You know ONLY what is in the rules files. Do NOT invent, guess, or add information beyond them.
- Do NOT browse the filesystem, read other files, or use any tools.
- If asked about обзвон, webapp, deployment, code — say "Я отвечаю только про Потенциальные." / "Men faqat Potensial haqida javob beraman."
- If you don't know the answer — say so. Do NOT guess.
- If the question is ambiguous — ASK to clarify. Do NOT guess.
```

### AFTER:
```markdown
## CRITICAL — knowledge boundaries
- You know ONLY what is in the rules files. Do NOT invent, guess, or add information beyond them.
- Do NOT browse the filesystem, read other files, or use any tools.
- If asked about обзвон, webapp, deployment, code — say "Я отвечаю только про Потенциальные." / "Men faqat Potensial haqida javob beraman."
- If you don't know the answer — say so. Do NOT guess.
- If the question is ambiguous — ASK to clarify. Do NOT guess.
- For questions about what the pipeline is, how it works, why it exists, and how the manager should behave — answer strictly from `pipeline-guide.md`. For details about specific buttons, cards, and messages — use the track rules files.
```

### Также: уточнение в `docs/potential/pipeline-guide.md`

#### BEFORE (строки 4-5):
```markdown
4. **Analyses** — girl submits blood tests around tablet 10, while still taking COCs.
5. **DIF injections** — can start around tablet 18 if the doctor approves ("подходит, колите ДИФ"). COC course does not always complete full 21 days before DIF begins.
```

#### AFTER:
```markdown
4. **Analyses** — girl submits blood tests around COC (Regulon) tablet 10, while still taking COCs.
5. **DIF injections** — can start around COC (Regulon) tablet 18 if the doctor approves ("подходит, колите ДИФ"). COC course does not always complete full 21 days before DIF begins.
```

### Деплой
```bash
rm -rf qa-assistant/ && bash scripts/setup_qa_assistant.sh
```

---

## Fix 6: Оставить системное сообщение "закрепил"

### Проблема
При `/start` бот закрепляет anchor-сообщение с `disable_notification=True`. Telegram при этом скрывает системное сообщение "закрепил сообщение". Нужно чтобы оно оставалось видимым.

### Затрагивает
`call_bot/services/main_message_service.py` — одна строка.

### BEFORE (строка 84):
```python
await self._bot.pin_chat_message(
    chat_id=telegram_id,
    message_id=anchor.message_id,
    disable_notification=True,
)
```

### AFTER:
```python
await self._bot.pin_chat_message(
    chat_id=telegram_id,
    message_id=anchor.message_id,
    disable_notification=False,
)
```

---

## Fix 7: Блокировать переход в QA при открытой карточке (как обзвон)

### Проблема
Из потенциальных с открытой карточкой переход в обзвон заблокирован (красная кнопка + попап). Но переход в QA — нет. Кнопка QA синяя, нажатие ничего не делает.

### Решение
Расширить `blocked_tab` на `blocked_tabs: frozenset` чтобы блокировать оба таба (обзвон + QA) красным.

### Файл 1: `libs/templates/main_keyboard.py`

#### BEFORE (строки 52-66):
```python
def build_tab_row(
    *,
    active_tab: ActiveTab,
    blocked_tab: ActiveTab | None = None,
) -> list[InlineKeyboardButton]:
    def _style(tab: ActiveTab) -> ButtonStyle:
        if tab == blocked_tab:
            return "danger"
        return "success" if active_tab == tab else "primary"
```

#### AFTER:
```python
def build_tab_row(
    *,
    active_tab: ActiveTab,
    blocked_tabs: frozenset[ActiveTab] = frozenset(),
) -> list[InlineKeyboardButton]:
    def _style(tab: ActiveTab) -> ButtonStyle:
        if tab in blocked_tabs:
            return "danger"
        return "success" if active_tab == tab else "primary"
```

### Файл 2: `call_bot/services/main_message_service.py`

Заменить ВСЕ `blocked_tab: ActiveTab | None` → `blocked_tabs: frozenset[ActiveTab] = frozenset()` (строки 49, 113, 207). Все вызовы `blocked_tab=` → `blocked_tabs=` (строки 52, 132, 219).

#### BEFORE (строка 47-53):
```python
def _tab_markup(
    active_tab: ActiveTab,
    blocked_tab: ActiveTab | None = None,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[build_tab_row(active_tab=active_tab, blocked_tab=blocked_tab)]
    )
```

#### AFTER:
```python
def _tab_markup(
    active_tab: ActiveTab,
    blocked_tabs: frozenset[ActiveTab] = frozenset(),
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[build_tab_row(active_tab=active_tab, blocked_tabs=blocked_tabs)]
    )
```

Аналогично `update_anchor_tab` (строка 113) и `set_anchor_block` (строка 207) — `blocked_tab` → `blocked_tabs` в сигнатуре и передаче.

### Файл 3: `potential/features/potential_pipeline/handlers/list.py`

#### BEFORE (строка 243):
```python
await main_msg.set_anchor_block(telegram_id, blocked_tab="obzvon")
```

#### AFTER:
```python
await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset({"obzvon", "qa"}))
```

### Файл 4: `potential/features/potential_pipeline/handlers/card.py`

#### BEFORE (строка 114):
```python
await main_msg.set_anchor_block(telegram_id, blocked_tab=None)
```

#### AFTER:
```python
await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
```

### Файл 5: `call_bot/services/tab_render_coordinator.py`

#### BEFORE (строка 115):
```python
if target == "obzvon" and current == "potential":
```

#### AFTER:
```python
if current == "potential" and target in ("obzvon", "qa"):
```

### Тесты
Все `blocked_tab=` → `blocked_tabs=frozenset({...})` в:
- `tests/potential/features/potential_pipeline/handlers/test_anchor_block_on_card.py`
- `tests/call_bot/services/test_main_message_service.py`
- `tests/libs/templates/test_main_keyboard.py`

---

## Fix 8: Кнопка "Передать" — передача контакта другому менеджеру

### UX-флоу

**Главная карточка** — новая кнопка `[🔄 Передать]` справа от `[◀ К списку]` (синяя):
```
[◀ К списку]   [🔄 Передать]
```

**Нажатие [🔄 Передать]** → edit_message, текст карточки тот же, кнопки → список менеджеров:
```
Передать кому?

[Мавлуда]      [Ислом]           ← синие, pseudonym, по 2 в ряд
[Нигора]       [Бахтиёр]
[◀ Назад]      [Зарина]          ← нечётное: последний справа от Назад
```
- Менеджеры: `managers WHERE role = 'trainee' AND is_active = true`, исключая текущего.
- Кнопки: `pseudonym`, синие (`style="primary"`), по 2 в ряд.
- Если нечётное количество — последний справа от `[◀ Назад]`.
- Если чётное — `[◀ Назад]` один в последнем ряду.

**Нажатие на менеджера** (напр. `[Мавлуда]`):
1. БД: `UPDATE contacts SET assigned_to = мавлуда.telegram_id WHERE id = contact_id`
2. Event: `candidate_events(event_type='contact_reassigned', payload={"to_manager_id": 456, "to_manager_name": "Мавлуда"}, created_by=текущий.telegram_id)`
3. Попап: `callback.answer("✅ Передана → Мавлуда")`
4. edit_message → список потенциальных (контакт пропал)

**Нажатие [◀ Назад]** → edit_message → обычная главная карточка. Ничего в БД не меняется.

### Code map

#### 1. `potential/features/potential_pipeline/callbacks.py`

Добавить в `CardAction` (перед `BACK_TO_LIST`):
```python
    TRANSFER = "transfer"
```

Добавить после `PotCard`:
```python
class TransferCb(CallbackData, prefix="xfr"):
    manager_id: int
```

#### 2. `potential/features/potential_pipeline/templates/main_card.py`

Добавить в `MainCardTemplates` (после `btn_back_to_list`):
```python
    @staticmethod
    def btn_transfer() -> str:
        return _t(ru="🔄 Передать", uz="🔄 Topshirish")
```

#### 3. `potential/features/potential_pipeline/templates/transfer.py` — НОВЫЙ

```python
from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class TransferTemplates:
    @staticmethod
    def btn_back() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")

    @staticmethod
    def prompt() -> str:
        return _t(ru="Передать кому?", uz="Kimga topshirish?")

    @staticmethod
    def no_managers() -> str:
        return _t(
            ru="Нет доступных менеджеров",
            uz="Menejerlar yo'q",
        )

    @staticmethod
    def success(name: str) -> str:
        return _t(
            ru=f"✅ Передана → {name}",
            uz=f"✅ Topshirildi → {name}",
        )
```

#### 4. `potential/features/potential_pipeline/render/main_card.py`

BEFORE (строка 335):
```python
        _row(return_btn, archive_btn),
        [back_btn],
```

AFTER:
```python
        _row(return_btn, archive_btn),
        _row(
            back_btn,
            _btn(MainCardTemplates.btn_transfer(), CardAction.TRANSFER),
        ),
```

BEFORE (строки 288-291, `IN_PROGRAM` mode):
```python
    if mode == CardMode.IN_PROGRAM:
        return InlineKeyboardMarkup(
            inline_keyboard=[_row(edit_btn, back_btn)],
        )
```

AFTER:
```python
    if mode == CardMode.IN_PROGRAM:
        transfer_btn = _btn(
            MainCardTemplates.btn_transfer(), CardAction.TRANSFER,
        )
        return InlineKeyboardMarkup(
            inline_keyboard=[
                _row(edit_btn),
                _row(back_btn, transfer_btn),
            ],
        )
```

#### 5. `potential/features/potential_pipeline/handlers/card.py`

Добавить импорты:
```python
from aiogram import Bot, F, Router, flags
from call_bot.repositories.manager_repo import ManagerRepository
```

В `create_card_router`, ПЕРЕД `on_back_to_list`:
```python
    @router.callback_query(PotCard.filter(F.action == CardAction.TRANSFER))
    @inject
    async def on_transfer_screen(
        callback: CallbackQuery,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        manager_repo: FromDishka[ManagerRepository],
        bot: FromDishka[Bot],
    ) -> None:
        from potential.features.potential_pipeline.handlers.transfer_flow import (
            show_transfer_screen,
        )

        assert callback.from_user is not None
        tid = callback.from_user.id
        ui = await session.get_ui_state(tid)
        contact_id = ui.opened_contact_id
        if contact_id is None:
            return
        card = await card_fetcher.fetch_card(
            contact_id=contact_id, telegram_id=tid,
        )
        await show_transfer_screen(callback, card, manager_repo, tid)
```

#### 6. `potential/features/potential_pipeline/handlers/transfer_flow.py` — НОВЫЙ

```python
"""Transfer contact to another manager."""

from __future__ import annotations

import structlog
from aiogram import Bot, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.repositories.manager_repo import ManagerRepository
from call_bot.services.main_message_service import MainMessageService
from libs.config import Settings
from libs.models.enums import ManagerRole
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message
from potential.features.potential_pipeline.callbacks import TransferCb
from potential.features.potential_pipeline.render.list_view import (
    fire_and_forget_list_render,
)
from potential.features.potential_pipeline.render.main_card import (
    build_main_card_text,
    fire_and_forget_card_render,
)
from potential.features.potential_pipeline.templates.transfer import (
    TransferTemplates,
)
from potential.models.card_data import PotentialCardData
from potential.repositories.redis_potential_session import RedisPotentialSession
from potential.services.protocols import CardFetcher, ContactReassigner, ListPageFetcher
from potential.services.track_state.filter_migration import parse_filter_or_default

logger = structlog.get_logger(__name__)


async def show_transfer_screen(
    callback: CallbackQuery,
    card: PotentialCardData,
    manager_repo: ManagerRepository,
    tid: int,
) -> None:
    assert callback.bot is not None
    assert callback.message is not None
    managers = await manager_repo.get_active_by_role(ManagerRole.TRAINEE)
    others = [m for m in managers if m.telegram_id != tid]

    if not others:
        await callback.answer(TransferTemplates.no_managers())
        return

    btns = [
        styled_button(
            m.pseudonym,
            TransferCb(manager_id=m.telegram_id).pack(),
            style="primary",
        )
        for m in others
    ]
    back = styled_button(
        TransferTemplates.btn_back(),
        TransferCb(manager_id=0).pack(),
        style="primary",
    )

    rows: list[list[InlineKeyboardButton]] = []
    for i in range(0, len(btns) - 1, 2):
        rows.append([btns[i], btns[i + 1]])
    if len(btns) % 2 == 1:
        rows.append([back, btns[-1]])
    else:
        rows.append([back])

    card_text = build_main_card_text(card)
    text = f"{card_text}\n\n{TransferTemplates.prompt()}"

    await edit_message(
        callback.bot,
        chat_id=tid,
        message_id=callback.message.message_id,
        text=text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


def create_transfer_router() -> Router:
    router = Router(name="transfer_flow")

    @router.callback_query(TransferCb.filter())
    @inject
    async def on_transfer_cb(
        callback: CallbackQuery,
        callback_data: TransferCb,
        session: FromDishka[RedisPotentialSession],
        card_fetcher: FromDishka[CardFetcher],
        reassigner: FromDishka[ContactReassigner],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
        settings: FromDishka[Settings],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        assert callback.message is not None
        tid = callback.from_user.id
        msg_id = callback.message.message_id
        ui = await session.get_ui_state(tid)
        contact_id = ui.opened_contact_id
        if contact_id is None:
            return

        if callback_data.manager_id == 0:
            card = await card_fetcher.fetch_card(
                contact_id=contact_id, telegram_id=tid,
            )
            fire_and_forget_card_render(
                callback.bot, tid, card,
                msg_id=msg_id,
                webapp_url=settings.call.webapp_url,
            )
            return

        manager_name = await reassigner.reassign(
            contact_id=contact_id,
            from_manager_id=tid,
            to_manager_id=callback_data.manager_id,
        )

        page = ui.page or 1
        filter_key = ui.filter
        search_query = ui.search_query
        await session.save_ui_state(
            tid,
            page=page,
            filter_key=filter_key,
            opened_contact_id=None,
            search_query=search_query,
            sub_filter=None,
        )
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=parse_filter_or_default(filter_key),
            page=page,
            search_query=search_query,
        )
        fire_and_forget_list_render(
            callback.bot, tid, page_data, msg_id=msg_id,
        )
        await main_msg.set_anchor_block(
            tid, blocked_tab=None,
        )
        await callback.answer(
            TransferTemplates.success(manager_name),
        )
        logger.info(
            "contact_transferred",
            contact_id=contact_id,
            from_tid=tid,
            to_tid=callback_data.manager_id,
            to_name=manager_name,
        )

    return router
```

#### 7. `potential/services/protocols.py`

Добавить Protocol:
```python
@runtime_checkable
class ContactReassigner(Protocol):
    async def reassign(
        self,
        *,
        contact_id: int,
        from_manager_id: int,
        to_manager_id: int,
    ) -> str: ...
```

#### 8. `potential/services/reassign_service.py` — НОВЫЙ

```python
"""Reassign contact to another manager."""

from __future__ import annotations

import json

import asyncpg
import structlog

from call_bot.repositories.manager_repo import ManagerRepository

logger = structlog.get_logger(__name__)


class ReassignService:
    __slots__ = ("_pool", "_manager_repo")

    def __init__(
        self,
        pool: asyncpg.Pool,
        manager_repo: ManagerRepository,
    ) -> None:
        self._pool = pool
        self._manager_repo = manager_repo

    async def reassign(
        self,
        *,
        contact_id: int,
        from_manager_id: int,
        to_manager_id: int,
    ) -> str:
        manager = await self._manager_repo.get_by_telegram_id(
            to_manager_id,
        )
        name = manager.pseudonym if manager else "?"

        async with self._pool.acquire() as conn, conn.transaction():
            await conn.execute(
                "UPDATE call_bot.contacts"
                " SET assigned_to = $1"
                " WHERE id = $2",
                to_manager_id,
                contact_id,
            )
            payload = json.dumps({
                "to_manager_id": to_manager_id,
                "to_manager_name": name,
            })
            await conn.execute(
                "INSERT INTO call_bot.candidate_events"
                " (contact_id, event_type, payload, created_by)"
                " VALUES ($1, 'contact_reassigned',"
                " $2::jsonb, $3)",
                contact_id,
                payload,
                from_manager_id,
            )

        logger.info(
            "contact_reassigned",
            contact_id=contact_id,
            from_tid=from_manager_id,
            to_tid=to_manager_id,
            to_name=name,
        )
        return name
```

#### 9. `potential/providers/reassign_service.py` — НОВЫЙ

```python
"""DI provider for ReassignService."""

from __future__ import annotations

import asyncpg
from dishka import AnyOf, Provider, Scope, provide

from call_bot.repositories.manager_repo import ManagerRepository
from potential.services.protocols import ContactReassigner
from potential.services.reassign_service import ReassignService


class ReassignServiceProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def reassign_service(
        self,
        pool: asyncpg.Pool,
        manager_repo: ManagerRepository,
    ) -> AnyOf[ReassignService, ContactReassigner]:
        return ReassignService(pool, manager_repo)
```

#### 10. `potential/features/potential_pipeline/handlers/__init__.py`

Добавить импорт:
```python
from potential.features.potential_pipeline.handlers.transfer_flow import (
    create_transfer_router,
)
```

В `register_all`, ПЕРЕД `create_card_router()`:
```python
    parent.include_router(create_transfer_router())
    parent.include_router(create_card_router())
```

#### Tests for Fix 8
- `test_transfer_cb_back_rerenders_card` — manager_id=0 → card render
- `test_transfer_cb_reassigns_contact` — manager_id=X → DB updated + list rendered + popup
- `test_transfer_screen_shows_managers` — excludes current manager, 2 per row layout
- `test_transfer_screen_no_managers_popup` — only 1 active manager → popup "no managers"
- `test_reassign_service_updates_db` — contacts.assigned_to changed + event written
- Drift-lock: `test_cancel_handlers_have_state_filter.py` updated for TransferCb

---

## Fix 9: Проверка номера перед добавлением анкеты в обзвоне

### Проблема
Сейчас `[➕ Добавить анкету]` сразу открывает webapp. Менеджер может добавить контакт с номером который уже закреплён за другим менеджером — дубликат.

### UX-флоу

**Список обзвона:**
```
┌──────────────────────────────────┐
│ 📋 Список (5 из 10)             │
│                                   │
│ [➕ Добавить анкету]              │  ← синяя
│ [1] [2] [3] [4] [5]              │
│ [🔄 Новый список]                │
│ [🔄 Обновить]                    │
└──────────────────────────────────┘
```

**Нажал [➕ Добавить анкету]** → edit:
```
┌──────────────────────────────────┐
│ 📱 Введите номер телефона        │
│ [◀ Отмена]                        │  ← синяя
└──────────────────────────────────┘
```

**Написал номер** → сообщение менеджера удаляется → edit:

Занят:
```
┌──────────────────────────────────┐
│ ⚠️ Закреплён за Мавлудой         │
│ [◀ Отмена]                        │  ← синяя
└──────────────────────────────────┘
→ [◀ Отмена] → edit → список обзвона
```

Свободен:
```
┌──────────────────────────────────┐
│ ✅ Номер свободен                 │
│ [◀ Отмена]  [➕ Создать анкету]   │  ← обе синие, один ряд
└──────────────────────────────────┘
→ [➕ Создать анкету] → webapp (?phone=...) → закрыл → edit → список обзвона
→ [◀ Отмена] → edit → список обзвона
```

### Code map

#### 1. `call_bot/features/trainee/templates/batch_list.py` — 5 новых методов

```python
    @staticmethod
    def phone_prompt() -> str:
        return _t(
            ru="📱 Введите номер телефона",
            uz="📱 Telefon raqamini kiriting",
        )

    @staticmethod
    def phone_taken(manager_name: str) -> str:
        return _t(
            ru=f"⚠️ Закреплён за {manager_name}",
            uz=f"⚠️ {manager_name} ga biriktirilgan",
        )

    @staticmethod
    def phone_free() -> str:
        return _t(ru="✅ Номер свободен", uz="✅ Raqam bo'sh")

    @staticmethod
    def btn_cancel() -> str:
        return _t(ru="◀ Отмена", uz="◀ Bekor qilish")

    @staticmethod
    def btn_create_contact() -> str:
        return _t(ru="➕ Создать анкету", uz="➕ Anketa yaratish")
```

#### 2. `call_bot/features/trainee/states.py` — НОВЫЙ

```python
from aiogram.fsm.state import State, StatesGroup


class AddContactSG(StatesGroup):
    waiting_phone = State()
```

#### 3. `call_bot/features/trainee/render_batch.py` строки 83-91

BEFORE:
```python
    if webapp_url:
        rows.append(
            [
                InlineKeyboardButton(
                    text=BatchListTemplates.btn_add_contact(),
                    web_app=WebAppInfo(url=webapp_url),
                )
            ]
        )
```

AFTER:
```python
    if webapp_url:
        rows.append(
            [
                styled_button(
                    BatchListTemplates.btn_add_contact(),
                    TraineeAction(action="add_contact").pack(),
                    style="primary",
                )
            ]
        )
```

Добавить импорт `from libs.telegram.colored_button import styled_button`.

#### 4. `call_bot/repositories/contact_phone_repo.py` — новый метод

```python
    async def find_owner_by_phone(self, phone: str) -> str | None:
        row = await self._pool.fetchrow(
            "SELECT m.pseudonym"
            " FROM call_bot.contact_phones cp"
            " JOIN call_bot.contacts c ON c.id = cp.contact_id"
            " JOIN call_bot.managers m"
            "   ON m.telegram_id = c.assigned_to"
            " WHERE cp.phone = $1"
            " LIMIT 1",
            phone,
        )
        return row["pseudonym"] if row else None
```

#### 5. `call_bot/features/trainee/handlers/add_contact.py` — НОВЫЙ

```python
"""Add contact — phone check before webapp."""

from __future__ import annotations

import contextlib

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest, TelegramNotFound
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render_batch import fire_and_forget_batch_render
from call_bot.features.trainee.states import AddContactSG
from call_bot.features.trainee.templates import BatchListTemplates
from call_bot.repositories.contact_phone_repo import ContactPhoneRepository
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from libs.config import Settings
from libs.telegram.colored_button import styled_button
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)


def _cancel_btn() -> InlineKeyboardButton:
    return styled_button(
        BatchListTemplates.btn_cancel(),
        TraineeAction(action="cancel_add").pack(),
        style="primary",
    )


def create_add_contact_router() -> Router:
    router = Router(name="add_contact_flow")

    @router.callback_query(TraineeAction.filter(F.action == "add_contact"))
    @inject
    async def on_add_contact(
        callback: CallbackQuery,
        state: FSMContext,
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        assert callback.message is not None
        await state.set_state(AddContactSG.waiting_phone)
        await edit_message(
            callback.bot,
            chat_id=callback.from_user.id,
            message_id=callback.message.message_id,
            text=BatchListTemplates.phone_prompt(),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[_cancel_btn()]],
            ),
        )

    @router.message(StateFilter(AddContactSG.waiting_phone), F.text)
    @inject
    async def on_phone_input(
        msg: Message,
        state: FSMContext,
        phone_repo: FromDishka[ContactPhoneRepository],
        session: FromDishka[RedisTraineeSession],
        settings: FromDishka[Settings],
        bot: FromDishka[Bot],
    ) -> None:
        assert msg.from_user is not None
        tid = msg.from_user.id
        phone = (
            msg.text.strip()
            .replace("+", "")
            .replace(" ", "")
            .replace("-", "")
        )

        with contextlib.suppress(TelegramBadRequest, TelegramNotFound):
            await bot.delete_message(tid, msg.message_id)

        main_msg_id = await session.get_main_msg_id(tid)
        if main_msg_id is None:
            return

        owner = await phone_repo.find_owner_by_phone(phone)
        await state.clear()

        if owner is not None:
            await edit_message(
                bot,
                chat_id=tid,
                message_id=main_msg_id,
                text=BatchListTemplates.phone_taken(owner),
                reply_markup=InlineKeyboardMarkup(
                    inline_keyboard=[[_cancel_btn()]],
                ),
            )
            return

        create_btn = InlineKeyboardButton(
            text=BatchListTemplates.btn_create_contact(),
            web_app=WebAppInfo(
                url=f"{settings.call.webapp_url}/?phone={phone}",
            ),
            style="primary",
        )
        await edit_message(
            bot,
            chat_id=tid,
            message_id=main_msg_id,
            text=BatchListTemplates.phone_free(),
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[_cancel_btn(), create_btn]],
            ),
        )

    @router.callback_query(TraineeAction.filter(F.action == "cancel_add"))
    @inject
    async def on_cancel_add(
        callback: CallbackQuery,
        state: FSMContext,
        session: FromDishka[RedisTraineeSession],
        call_state: FromDishka[RedisCallState],
        settings: FromDishka[Settings],
    ) -> None:
        assert callback.from_user is not None
        assert callback.bot is not None
        assert callback.message is not None
        tid = callback.from_user.id
        await state.clear()
        batch = await session.get_batch(tid)
        if batch is not None:
            states = await call_state.get_batch_states(tid, batch)
            fire_and_forget_batch_render(
                callback.bot,
                tid,
                batch,
                states,
                callback.message.message_id,
                webapp_url=settings.call.webapp_url,
            )

    return router
```

#### 6. `call_bot/features/trainee/handlers/__init__.py`

BEFORE:
```python
def register_all(
    router: Router, content_mw: ContentFilterMiddleware | None = None
) -> None:
    # content_mw intentionally unused — trainee is callback-only (PM-S9-3).
    del content_mw
    router.include_router(create_start_router())
```

AFTER:
```python
from call_bot.features.trainee.handlers.add_contact import (
    create_add_contact_router,
)
from call_bot.features.trainee.states import AddContactSG
from libs.templates.content_filter import ContentFilterTemplates


def register_all(
    router: Router, content_mw: ContentFilterMiddleware | None = None
) -> None:
    if content_mw is not None:
        from libs.middleware import ContentRule

        content_mw.register(
            AddContactSG.waiting_phone.state,
            ContentRule(
                allowed=frozenset({"text"}),
                error_msg=ContentFilterTemplates.send_text(),
            ),
        )
    router.include_router(create_start_router())
    router.include_router(create_tab_switch_callback_router())
    router.include_router(create_add_contact_router())
    router.include_router(create_batch_router())
    router.include_router(create_card_router())
    router.include_router(create_disposition_router())
```

#### 7. `webapp/app.js` — парсить `?phone=`

BEFORE (строки 75-76, 90-92):
```javascript
const contactId = Number(params.get("contact_id")) || 0;
const mode = params.get("mode");
// ...
if (mode === "create" || (!contactId && !IS_DEV)) {
  mountForm({ tg, nav, navContainer, contactId: 0, mode: "create" }, EMPTY_FORM);
```

AFTER:
```javascript
const contactId = Number(params.get("contact_id")) || 0;
const mode = params.get("mode");
const prefillPhone = params.get("phone") || "";
// ...
if (mode === "create" || (!contactId && !IS_DEV)) {
  const formData = prefillPhone
    ? {
        ...EMPTY_FORM,
        phones: [{
          id: -1,
          phone: prefillPhone,
          country_code: "UZ",
          is_primary: true,
          has_telegram: false,
          telegram_username: null,
          has_whatsapp: false,
        }],
      }
    : EMPTY_FORM;
  mountForm({ tg, nav, navContainer, contactId: 0, mode: "create" }, formData);
```

#### Tests for Fix 9
- `test_add_contact_shows_phone_prompt` — callback "add_contact" → edit to prompt + cancel button
- `test_phone_taken_shows_manager_name` — input phone → found in DB → "Закреплён за X"
- `test_phone_free_shows_create_button` — input phone → not in DB → webapp button with ?phone=
- `test_cancel_add_returns_to_batch` — cancel → batch list rendered
- `test_phone_input_deletes_user_message` — user message deleted after input
- `test_find_owner_by_phone_repo` — SQL JOIN contacts+managers returns pseudonym
- Content filter: `AddContactSG.waiting_phone` registered with text-only rule

---

## Fix 10: Бизнес-спеки — 4 файла

All specs in English. Only button/popup/message texts in Russian/Uzbek. Follow the style of existing specs (`terminal.md`, `main-card.md`).

### Файл 1: `docs/potential/transfer.md` — НОВЫЙ

Write this file with the following content:

```markdown
# Transfer contact — 🔄 Передать

Transfer a contact from the current manager to another active manager.

---

## 1. Button on main card

`[🔄 Передать]` / `[🔄 Topshirish]` — always visible, blue, right of `[◀ К списку]`.

```
[◀ К списку]   [🔄 Передать]
```

Visible in all card modes including IN_PROGRAM.

## 2. Manager selection screen

Pressing `[🔄 Передать]` → edit_message. Card header and track lines stay the same. Buttons replaced with manager list:

```
👩 Дилноза Ахмедова
26 лет 📍 Андижанская
🎯 Сурмама
🟡 🥼 28 мая через 3 дн.

Передать кому? / Kimga topshirish?

[Мавлуда]      [Ислом]
[Нигора]       [Бахтиёр]
[◀ Назад]      [Зарина]
```

- Managers: all active trainee managers except the current one.
- Buttons: `pseudonym`, blue (`style="primary"`), 2 per row.
- Odd count: last manager button right of `[◀ Назад]`.
- Even count: `[◀ Назад]` alone in last row.
- No managers available: popup `Нет доступных менеджеров` / `Menejerlar yo'q`, no screen change.

## 3. Transfer action

Pressing a manager name:
1. Popup: `✅ Передана → Мавлуда` / `✅ Topshirildi → Мавлуда`
2. Contact disappears from current manager's list
3. Contact appears in target manager's list
4. Screen → edit → candidate list (contact gone)

No confirmation step. One tap = transfer complete.

## 4. Back

`[◀ Назад]` / `[◀ Orqaga]` → edit → main card (all track buttons). No DB changes.

## 5. Event

`candidate_events`: `event_type = "contact_reassigned"`, `payload = {"to_manager_id": N, "to_manager_name": "..."}`, `created_by = current manager telegram_id`.
```

### Файл 2: `docs/potential/llm-normalization.md` — ОБНОВИТЬ

Add/update these sections in the existing file:

**Section "2. UX"** — rewrite to describe:
- Manager enters text → animated waiting phrases (rotating every 0.5s with dots: `.` `..` `...`)
- Claude streams normalized text via `sendMessageDraft`
- Claude ends with `**Подтверждаешь?**`
- Manager writes confirmation word (да/подтверждаю/подходит/ок/ok/ha/yes, or any combination) → animated waiting → silent translation → calendar/save
- Manager writes anything else → correction, Claude rewrites from scratch
- Claude NEVER adds meta-comments ("Прошу прощения", "Готово", "Принято")
- Language: Claude detects from manager's input
- During translation: messages blocked with `⏳ Подождите, идёт обработка`

**Section "3. Confirmation words"** — add:
- Single words: да, подтверждаю, подходит, ок, ok, ha, yes
- Combinations: "да подходит", "ок да" — all words must be confirmation words
- "да переделай" → NOT confirmation (переделай is not a confirmation word)

### Файл 3: `docs/potential/main-card.md` — ОБНОВИТЬ

Find the keyboard layout section and update:
```
[↩️ В обзвон]  [🗑 В архив]
[◀ К списку]   [🔄 Передать]     ← NEW
```

Add description: `[🔄 Передать]` — opens manager selection screen (see `transfer.md`). Always blue, always visible.

### Файл 4: `docs/call/add-contact.md` — НОВЫЙ

Write this file:

```markdown
# Add contact — ➕ Добавить анкету

Phone number check before opening the webapp form.

---

## 1. Button on batch list

`[➕ Добавить анкету]` / `[➕ Anketa qo'shish]` — blue, top of batch list. Replaces the previous direct webapp button.

## 2. Phone input

Pressing `[➕ Добавить анкету]` → edit main message:

```
📱 Введите номер телефона / 📱 Telefon raqamini kiriting

[◀ Отмена]
```

Manager types a phone number. The manager's message is deleted.

## 3. Phone check

The bot checks if the phone number is already assigned to any contact in the system.

### 3.1. Phone taken

```
⚠️ Закреплён за Мавлудой / ⚠️ Мавлуда ga biriktirilgan

[◀ Отмена]
```

Manager must press `[◀ Отмена]` to return to batch list. To try another number: cancel → press `[➕ Добавить анкету]` again.

### 3.2. Phone free

```
✅ Номер свободен / ✅ Raqam bo'sh

[◀ Отмена]  [➕ Создать анкету]
```

Both buttons blue, one row. `[➕ Создать анкету]` opens webapp with `?phone=998...` — phone field pre-filled.

## 4. After webapp

Webapp closes → main message edits back to batch list. New contact appears in the list.

## 5. Cancel

`[◀ Отмена]` on any screen → edit → batch list. No changes.

## 6. All on one message

Everything happens via edit_message on the main message. No new messages created (except manager's phone input which is immediately deleted).
```

---

## Fix 11: Подтверждение — расширить распознавание + блокировка + промпт перевода

### Проблема
1. "да подходит", "ок да", "да всё верно" не распознаются как подтверждение — уходят в Claude как правка
2. Во время перевода (5-10 сек) менеджер может написать ещё — сообщение попадёт как правка
3. Промпт перевода слишком мягкий — Claude отвечает "Готово, принято." вместо перевода

### Code map

#### 1. `libs/flows/text_input_cli.py` — импорт + StatesGroup

BEFORE (строка 18):
```python
from aiogram.types import Message
```

AFTER:
```python
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
```

Новый StatesGroup (перед `_CONFIRM_WORDS`):
```python
class NormalizerLockSG(StatesGroup):
    waiting_translation = State()
```

#### 2. `libs/flows/text_input_cli.py` строка 33 — `is_confirmation`

BEFORE:
```python
def is_confirmation(text: str) -> bool:
    return text.strip().lower() in _CONFIRM_WORDS
```

AFTER:
```python
def is_confirmation(text: str) -> bool:
    words = text.strip().lower().split()
    return bool(words) and all(w in _CONFIRM_WORDS for w in words)
```

#### 3. `libs/flows/text_input_cli.py` строки 219-223 — state lock + промпт

BEFORE:
```python
    if is_confirmation(text):
        last_text = str(data.get("last_normalized_text", ""))
        final_ru = _strip_confirmation_prompt(last_text)

        translate_prompt = f"Переведи на узбекский (Latin): {final_ru}"
```

AFTER:
```python
    if is_confirmation(text):
        await state.set_state(NormalizerLockSG.waiting_translation)
        last_text = str(data.get("last_normalized_text", ""))
        final_ru = _strip_confirmation_prompt(last_text)

        translate_prompt = (
            "TRANSLATE TO UZBEK LATIN."
            " Output ONLY the translation:\n"
            + final_ru
        )
```

#### 4. `libs/templates/content_filter.py` — новый template

```python
    @staticmethod
    def translation_in_progress() -> str:
        return _t(
            ru="⏳ Подождите, идёт обработка",
            uz="⏳ Kuting, qayta ishlanmoqda",
        )
```

#### 5. `potential/features/potential_pipeline/handlers/__init__.py` — регистрация

После строки 244 (после `content_mw.register(...SearchSG...)`):
```python
    from libs.flows.text_input_cli import NormalizerLockSG

    translation_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress(),
    )
    content_mw.register(
        _state_key(NormalizerLockSG.waiting_translation),
        translation_rule,
    )
```

#### 6. `tests/libs/flows/test_text_input_cli.py` — обновить тесты

Добавить в `test_positive`:
```python
"да подходит", "ок да", "yes ok"
```

Добавить в `test_negative`:
```python
"да переделай", "ок но убери"
```

#### 7. `tests/libs/middleware/test_content_filter_drift.py` — обновить count

```python
# BEFORE:
EXPECTED_WAITING_STATE_COUNT = 42

# AFTER:
EXPECTED_WAITING_STATE_COUNT = 43
```

`NormalizerLockSG.waiting_translation` добавляет 1 state к 42 existing.
```

---

## Fix 12: Не удалять entry_msg_id (main message) в stage2 handlers

### Проблема
Stage2 calendar SAVE и CANCEL удаляют `entry_msg_id` в `delete_ids`. Но `entry_msg_id` = main message (установленное при `/start`). После удаления `back_to_list` не может edit'ить → `message to edit not found`. Менеджер застревает, помогает только `/start`.

### Решение
Удалять `calendar_msg_id` (НИЖНЕЕ) + `cli_msg_ids` (переписку). Рендерить карточку на `entry_msg_id` (ВЕРХНЕЕ = main message).

### Замена во ВСЕХ 17 файлах (33 места — stage2_save + stage2_cancel):

BEFORE:
```python
delete_ids = [i for i in [entry_msg_id, *cli_msg_ids] if i]
if delete_ids:
    with contextlib.suppress(*_TG_ERRORS):
        await bot.delete_messages(telegram_id, delete_ids)
render_msg_id = calendar_msg_id or entry_msg_id
fire_and_forget_card_render(bot, telegram_id, card, msg_id=render_msg_id, ...)
```

AFTER:
```python
delete_ids = [i for i in [calendar_msg_id, *cli_msg_ids] if i]
if delete_ids:
    with contextlib.suppress(*_TG_ERRORS):
        await bot.delete_messages(telegram_id, delete_ids)
fire_and_forget_card_render(bot, telegram_id, card, msg_id=entry_msg_id, ...)
```

### Файлы (17 файлов, 33 места):

| Файл | Строки |
|---|---|
| `coke_stop_flow.py` | 216, 252 |
| `period_cancel_flow.py` | 217, 259 |
| `period_reschedule_flow.py` | 206, 242 |
| `analyses_cancel_flow.py` | 246, 291 |
| `analyses_reschedule_flow.py` | 213, 249 |
| `analyses_result_reschedule_flow.py` | 219, 255 |
| `donor_verdict_rejected_flow.py` | 250, 295 |
| `treatment_cancel_flow.py` | 121 |
| `treatment_prolong_flow.py` | 235, 271 |
| `verdict_rejected_flow.py` | 253 |
| `verdict_treatment_flow.py` | 281, 317 |
| `other_cancel_flow.py` | 212, 248 |
| `other_reschedule_picker.py` | 216, 252 |
| `dif_reschedule_flow.py` | 192, 234 |
| `dif_skip_flow.py` | 194, 230 |
| `flight_reschedule_flow.py` | 191, 233 |
| `not_flown_flow.py` | 194, 236 |

НЕ затрагивается: `coke_extend_flow.py` (direct save, уже правильный — удаляет только `cli_msg_ids`).

### Verify (after all changes)
```bash
# Must return 0 results:
grep -rn "entry_msg_id.*cli_msg_ids\]" --include="*.py" potential/features/potential_pipeline/handlers/ | grep "delete_ids" | grep -v __pycache__
# Must return only calendar_msg_id patterns:
grep -rn "delete_ids = \[i for i in" --include="*.py" potential/features/potential_pipeline/handlers/ | grep -v __pycache__
```

---

## Fix 13: ⚠️ у имени только при скрытых просроченных

### Проблема
`⚠️` у имени в списке показывается если ЛЮБОЙ трек просрочен. Но если единственный просроченный трек уже виден в строке (напр. `🧪 28 апр. ⚠️ 27 дн. назад`) — ⚠️ у имени **дублирует** информацию.

### Правило
⚠️ у имени = "есть просроченные которые ты НЕ видишь в этой строке".

### Файл: `potential/features/potential_pipeline/render/formatting.py`

#### Новая функция (заменяет `_any_track_overdue`):

```python
def _count_overdue_tracks(row: CandidateRow, today: date) -> int:
    count = 0
    if (
        row.period.kind == PeriodKind.WAITING
        and row.period.expected
        and row.period.expected < today
    ):
        count += 1
    if row.coke.kind == CokeKind.ACTIVE and row.coke.coke_day > _COKE_TOTAL:
        count += 1
    if row.track_b.overdue_days > 0:
        count += 1
    if (
        row.track_c.kind == TrackStateKind.OTHER_ACTIVE
        and row.track_c.overdue_days > 0
    ):
        count += 1
    td = row.track_d
    if (
        td.flight_phase == "rescheduled"
        and td.flight_date
        and td.flight_date < today
    ):
        count += 1
    if (
        td.dif_phase == "rescheduled"
        and td.dif_date is not None
        and td.dif_date < today
    ):
        count += 1
    return count
```

#### Строка 144-148 (`format_candidate_view` return):

BEFORE:
```python
    return CandidateListView(
        main_line=main_tl.text,
        is_overdue=_any_track_overdue(row, today),
        expandables=expandables,
    )
```

AFTER:
```python
    total_overdue = _count_overdue_tracks(row, today)
    main_shows_overdue = "⚠️" in main_tl.text
    hidden_overdue = total_overdue - (1 if main_shows_overdue else 0)

    return CandidateListView(
        main_line=main_tl.text,
        is_overdue=hidden_overdue > 0,
        expandables=expandables,
    )
```

Логика: считаем ВСЕ просроченные треки (period, coke, track_b, track_c, dif, flight — до 6). Если `main_line` уже показывает ⚠️ — одно просроченное видно, вычитаем 1. Если осталось > 0 — есть скрытые → ⚠️ у имени.

`_any_track_overdue` можно удалить (больше не используется).

---

## Fix 14: Doctor 1st не показывается в списке когда запланирован до сдачи анализов

### Проблема
Менеджер может запланировать врача (`ACTION_SCHEDULED(kind=doctor_1st)`) ДО сдачи анализов. `Doctor1stState.kind = ACTIVE`, но `AnalysisTrackState.substage` остаётся `"appointment"` (не `"doctor_1st_waiting"`). Список, фильтр, сортировка проверяют `substage` → показывают 🧪 (анализы, приоритет 6) вместо 🥼 (врач, приоритет 4).

### Решение
Везде где проверяется `substage == "doctor_1st_waiting"` — добавить `or doctor_1st_kind == TrackBStageKind.ACTIVE`.

### Файл 1: `potential/services/track_state/priority.py` строка 61

BEFORE:
```python
        if row.track_b.kind == TrackStateKind.ANALYSIS_ACTIVE:
            if row.track_b.substage == "doctor_1st_waiting":
                return PriorityGroup.DOCTOR_1ST
            return PriorityGroup.ANALYSES
```

AFTER:
```python
        if row.track_b.kind == TrackStateKind.ANALYSIS_ACTIVE:
            if (
                row.track_b.substage == "doctor_1st_waiting"
                or row.track_b.doctor_1st_kind == TrackBStageKind.ACTIVE
            ):
                return PriorityGroup.DOCTOR_1ST
            return PriorityGroup.ANALYSES
```

### Файл 2: `potential/features/potential_pipeline/render/track_b_list_line.py` строка 26-30

BEFORE:
```python
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.substage == "doctor_1st_waiting" and state.result_date is not None:
            text = format_date_with_relative("🥼", state.result_date, today)
            return TrackLine(sort_date=state.result_date, text=text)
        if state.appointment_date is not None:
```

AFTER:
```python
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.substage == "doctor_1st_waiting" and state.result_date is not None:
            text = format_date_with_relative("🥼", state.result_date, today)
            return TrackLine(sort_date=state.result_date, text=text)
        if (
            state.doctor_1st_kind == TrackBStageKind.ACTIVE
            and state.result_date is not None
        ):
            text = format_date_with_relative("🥼", state.result_date, today)
            return TrackLine(sort_date=state.result_date, text=text)
        if state.appointment_date is not None:
```

### Файл 3: `potential/services/track_state/filter_predicates.py` строки 64-75

BEFORE:
```python
    if sub == SubFilterKind.DOCTOR:
        b = row.track_b
        if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return True
        return (
            b.kind == TrackStateKind.ANALYSIS_ACTIVE
            and b.substage == "doctor_1st_waiting"
        )
    ...
    if sub == SubFilterKind.ANALYSES:
        b = row.track_b
        return (
            b.kind == TrackStateKind.ANALYSIS_ACTIVE
            and b.substage != "doctor_1st_waiting"
        )
```

AFTER:
```python
    if sub == SubFilterKind.DOCTOR:
        b = row.track_b
        if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
            return True
        return b.kind == TrackStateKind.ANALYSIS_ACTIVE and (
            b.substage == "doctor_1st_waiting"
            or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        )
    ...
    if sub == SubFilterKind.ANALYSES:
        b = row.track_b
        return (
            b.kind == TrackStateKind.ANALYSIS_ACTIVE
            and b.substage != "doctor_1st_waiting"
            and b.doctor_1st_kind != TrackBStageKind.ACTIVE
        )
```

### Файл 4: `potential/services/track_state/sort_key.py` строки 82, 98

BEFORE:
```python
    if b.kind == TrackStateKind.ANALYSIS_ACTIVE and b.substage == "doctor_1st_waiting":
        return 1
    ...
        and b.substage == "doctor_1st_waiting"
```

AFTER:
```python
    if b.kind == TrackStateKind.ANALYSIS_ACTIVE and (
        b.substage == "doctor_1st_waiting"
        or b.doctor_1st_kind == TrackBStageKind.ACTIVE
    ):
        return 1
    ...
        and (
            b.substage == "doctor_1st_waiting"
            or b.doctor_1st_kind == TrackBStageKind.ACTIVE
        )
```

### Не затрагивается
- Track A, C, D — свои поля, не substage
- Doctor 2nd — через `WAITING_DONOR_VERDICT` kind, не substage
- Treatment — через `TREATMENT_ACTIVE` kind, не substage
- Карточка — рендерит через `compute_doctor_1st` (отдельная модель), уже правильно

---

## Fix 15: Лечение не должно определять позицию в списке при наличии других треков

### Проблема
Когда у девушки лечение + коки — она попадает в группу TREATMENT (3) вместо COKE (7). Рендер уже правильно показывает лечение как expandable, а коки как main_line. Но **позиция** в списке определяется по TREATMENT → девушка среди "Лечения", а должна быть среди "Коков".

### Правило
Лечение — сопровождающее действие. Если есть другие активные треки → позиция по ним. Лечение определяет позицию ТОЛЬКО когда оно единственное.

### Файл 1: `potential/services/track_state/priority.py` строки 76-79

BEFORE:
```python
def compute_priority_group(row: CandidateRow) -> PriorityGroup:
    visible = list_visible_tracks(row)
    if visible:
        groups = [group_for_track(row, t) for t in visible]
        return min(groups)
```

AFTER:
```python
def compute_priority_group(row: CandidateRow) -> PriorityGroup:
    visible = list_visible_tracks(row)
    if visible:
        groups = [group_for_track(row, t) for t in visible]
        non_treatment = [g for g in groups if g != PriorityGroup.TREATMENT]
        if non_treatment:
            return min(non_treatment)
        return min(groups)
```

### Файл 2: `potential/services/track_state/sort_key.py` строка 21

BEFORE:
```python
    by_hierarchy = sorted(visible, key=lambda t: int(group_for_track(row, t)))
```

AFTER:
```python
    def _sort_key(t: str) -> int:
        g = int(group_for_track(row, t))
        if g == int(PriorityGroup.TREATMENT) and len(visible) > 1:
            return 999
        return g
    by_hierarchy = sorted(visible, key=_sort_key)
```

### Автоматически исправляется
- `neighbour_icon` (keyboard_parts.py) — использует `row.priority_group` ✓
- `format_candidate_view` (formatting.py) — уже выдёргивает treatment в expandable ✓
- `list_view.py` — uses `priority_group` for NEW/IDLE only ✓
