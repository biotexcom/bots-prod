# S50 — potential-normalizer: Claude CLI вместо API нормализации

## Проблема
Сейчас менеджер вводит текст → одноразовый API вызов `ClaudeSonnet46LLMNormalizer` нормализует → результат сразу сохраняется. Менеджер **не видит и не проверяет** что написал Claude. Ошибки нормализации попадают в БД.

## Решение
Заменить API на интерактивную Claude CLI сессию. Менеджер видит результат, может попросить исправить, подтверждает текстом. Тот же механизм что в QA-ассистенте: `ClaudeProcessManager` + `sendMessageDraft` стриминг.

## Scope
- 21 flow-файл меняют `normalize_text_input()` на CLI сессию
- Удаление мёртвого кода (finale)
- Shared code в `libs/` (ProcessManager, waiting_phrases, streaming)
- Проект `potential-normalizer/` (CLAUDE.md + rules)
- Docker/deploy: setup скрипт, env var
- Удаление `anthropic_api_key` (API больше не нужен)

---

## §1. Удаление мёртвого кода — finale

Кнопка `[🏁 Финал]` не рендерится на главной карточке. `PriorityGroup.FINAL` маппится на `"✈️"` (вылет). Попасть на финальную суб-карточку невозможно.

### Удалить файлы
- `potential/features/potential_pipeline/handlers/finale/not_joined_flow.py`
- `potential/features/potential_pipeline/handlers/finale/joined_handler.py`
- `potential/features/potential_pipeline/handlers/finale/dispatcher.py`
- `potential/features/potential_pipeline/handlers/finale/__init__.py`
- `potential/features/potential_pipeline/render/sub_finale.py`
- `potential/features/potential_pipeline/templates/main_card.py` — удалить методы `btn_finale_*`, `sub_finale_prompt`, `popup_finale_preconditions_not_met`

### Удалить из callbacks.py
- `FinalSubAction` enum
- `FinalSub` CallbackData class

### Удалить из handlers/__init__.py
- Импорт `FinaleNotJoinedSG`, `create_finale_not_joined_router`
- Вызов `setup_finale_routers()`
- Регистрацию `create_finale_back_router()`

### Удалить из protocols.py
- `NotJoinedMarker` Protocol

### Удалить из card.py
- `CardAction.FINAL` из dispatch
- строка 201: `if action in (CardAction.FINAL, CardAction.FLIGHT)`

### Удалить тесты
- `tests/potential/features/potential_pipeline/handlers/finale/`

---

## §2. UX — полный флоу нормализации

### 2.1. Основной флоу (18 flows с календарём)

```
┌──────────────────────────────────────┐
│ 👩 Мавлуда Рахимова                  │  ← ВЕРХНЕЕ (бот, entry_msg_id)
│ 30 лет 📍 Ферганская                 │
│ 🎯 Сурмама + донор                   │
│ «Введите текст...»                   │
│ [◀ Отмена]                           │
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ железо 30 дней                       │  ← #1 менеджер
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ ✍️ Секундочку...                     │  ← draft (анимация точек)
│     ↓                                │
│ Железо на протяж█                    │  ← draft (посимвольный стриминг)
│     ↓                                │
│ Железо на протяжении 30 дней.        │  ← #2 финальное сообщение Claude
│                                      │
│ <b>Подтверждаешь?</b>               │
└──────────────────────────────────────┘
```

**Менеджер подтверждает:**
```
┌──────────────────────────────────────┐
│ да                                   │  ← #3 менеджер
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ Железо на протяжении 30 дней.        │  ← #4 Claude (финал на языке менеджера)
└──────────────────────────────────────┘
     ↓ тихо (без стриминга в чат)
     бот → Claude: "Переведи на узбекский: {текст}"
     Claude → бот: "Temir 30 kun davomida."
     бот сохраняет full_ru + full_uz

     #4 УДАЛЯЕТСЯ
     ВЕРХНЕЕ → edit → календарь
     ↓
┌──────────────────────────────────────┐
│ 🤒 Лечение: «Железо...»             │  ← ВЕРХНЕЕ (edit → календарь)
│ До какой даты лечится?               │
│      [◀  Июнь 2026  ▶]              │
│  ...                                 │
│  [◀ Отмена]                          │
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ железо 30 дней                       │  ← #1 менеджер (контекст)
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ Железо на протяжении 30 дней.        │  ← #2 Claude (контекст)
│ <b>Подтверждаешь?</b>               │
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ да                                   │  ← #3 менеджер (контекст)
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ 🤒 Лечение: «Железо...»             │  ← НИЖНЕЕ (новое — календарь)
│ До какой даты лечится?               │
│      [◀  Июнь 2026  ▶]              │
│  ...                                 │
│  [◀ Отмена]                          │
└──────────────────────────────────────┘
```

**Менеджер выбирает дату:**
→ #1, #2, #3 + ВЕРХНЕЕ удаляются
→ НИЖНЕЕ → edit → главная карточка

**Менеджер жмёт [◀ Отмена]:**
→ #1, #2, #3 + ВЕРХНЕЕ удаляются
→ НИЖНЕЕ → edit → суб-карточка

**Менеджер просит исправить (вместо "да"):**
```
┌──────────────────────────────────────┐
│ убери дозировку                      │  ← #3 менеджер (правка)
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ Железо на протяжении 30 дней.        │  ← #4 Claude (новый вариант)
│                                      │
│ <b>Подтверждаешь?</b>               │
└──────────────────────────────────────┘
```
Переписка продолжается до подтверждения. Все msg_id трекаются для удаления.

### 2.2. Flows с Да/Нет (archive, return) — 2 flow

Archive и return используют preconfirm (`libs/flows/preconfirm.py`): сначала экран с кнопками-подсказками (`step0_suggestions`), потом `[✏️ Своя]` → LLM текст. Только path `[✏️ Своя]` проходит через Claude CLI.

```
┌──────────────────────────────────────┐
│ 👩 Камила                            │  ← ВЕРХНЕЕ (entry_msg_id)
│ ...                                  │
│ 🗑 Архив                              │
│ [📋 Готовая] [✏️ Своя]               │
│ [👴 Возраст] [✂️ Кесарево]           │
│ [◀ Назад]   [👶 Без детей]           │
└──────────────────────────────────────┘
       ↓ менеджер нажимает [✏️ Своя]
┌──────────────────────────────────────┐
│ 👩 Камила                            │  ← ВЕРХНЕЕ (edit → промпт)
│ «Введите текст...»                   │
│ [◀ Отмена]                           │
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ не хочет больше                      │  ← #1 менеджер
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ Не хочет больше участвовать.         │  ← #2 Claude
│ <b>Подтверждаешь?</b>               │
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ да                                   │  ← #3 менеджер
└──────────────────────────────────────┘
     ↓ Claude финал + тихий перевод
     #4 удаляется
┌──────────────────────────────────────┐
│ 🗑 Архивировать?                      │  ← НИЖНЕЕ (новое — confirm)
│ ▶ Не хочет больше участвовать.       │
│ [✅ Да]    [❌ Нет]                   │
└──────────────────────────────────────┘

[✅ Да]:
  → #1-#3 + ВЕРХНЕЕ удаляются
  → НИЖНЕЕ → edit → список + popup "🗑 Перемещена в архив"

[❌ Нет]:
  → #1-#3 + ВЕРХНЕЕ удаляются
  → НИЖНЕЕ → edit → preconfirm (6-кнопочный экран)
```

**BEFORE handler** (`archive_flow.py:549-588`):
```python
@parent.message(ArchiveFlowSG.waiting_input, F.text)
@inject
async def on_input_save(msg, state, llm: FromDishka[LLMNormalizer], ...):
    ctx = await normalize_text_input(msg, state, llm)
    if ctx.llm_failed:
        fire_and_forget_card_render(bot, ..., error_banner=banner)
        return
    await _show_confirmation(state, bot, card_fetcher, ...,
                             full_ru=ctx.full_ru, full_uz=ctx.full_uz)
```

**AFTER:**
```python
@parent.message(ArchiveFlowSG.waiting_input, F.text)
@inject
async def on_input_start(msg, state,
                         process_manager: FromDishka[NormalizerProcessManager], ...):
    await start_cli_normalization(msg, state, bot, process_manager,
                                  event_context="причина архивации")

@parent.message(ArchiveFlowSG.waiting_llm_review, F.text)
@inject
async def on_input_confirm(msg, state,
                           process_manager: FromDishka[NormalizerProcessManager], ...):
    ctx = await handle_llm_review(msg, state, bot, process_manager)
    if ctx is None:
        return  # правка
    # НИЖНЕЕ с [✅ Да] [❌ Нет]
    confirm_msg = await _show_confirmation_as_new_message(
        bot, card_fetcher, ..., full_ru=ctx.full_ru, full_uz=ctx.full_uz)
    await state.update_data(calendar_msg_id=confirm_msg.message_id)
```

### 2.3. Прямое сохранение (coke_extend) — 1 flow

Нет нижнего сообщения. После подтверждения Claude + перевод → удалить переписку → ВЕРХНЕЕ edit → карточка.

```
┌──────────────────────────────────────┐
│ 👩 Камила                            │  ← ВЕРХНЕЕ (entry_msg_id)
│ 💊 5/21                              │
│ «Введите текст...»                   │
│ [◀ Отмена]                           │
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ продлили из-за пропуска              │  ← #1 менеджер
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ Продлили из-за пропуска.             │  ← #2 Claude
│ <b>Подтверждаешь?</b>               │
└──────────────────────────────────────┘
┌──────────────────────────────────────┐
│ да                                   │  ← #3 менеджер
└──────────────────────────────────────┘
     ↓ Claude финал + тихий перевод
     #1-#3 + #4 удаляются
     ВЕРХНЕЕ → edit → главная карточка
```

**BEFORE handler** (`coke_extend_flow.py:123-190`):
```python
@parent.message(CokeExtendSG.waiting_input, F.text)
@inject
async def stage1_input(msg, state, llm: FromDishka[LLMNormalizer],
                       extender: FromDishka[CokeExtender], ...):
    ctx = await normalize_text_input(msg, state, llm)
    if ctx.llm_failed:
        fire_and_forget_sub_coke_render(bot, ..., error_banner=banner)
        return
    await state.clear()
    await extender.extend_coke(..., full_ru=ctx.full_ru, full_uz=ctx.full_uz)
    fire_and_forget_card_render(bot, ...)
```

**AFTER:**
```python
@parent.message(CokeExtendSG.waiting_input, F.text)
@inject
async def stage1_input(msg, state,
                       process_manager: FromDishka[NormalizerProcessManager], ...):
    await start_cli_normalization(msg, state, bot, process_manager,
                                  event_context="причина продления коков")

@parent.message(CokeExtendSG.waiting_llm_review, F.text)
@inject
async def stage1_confirm(msg, state,
                         process_manager: FromDishka[NormalizerProcessManager],
                         extender: FromDishka[CokeExtender], ...):
    ctx = await handle_llm_review(msg, state, bot, process_manager)
    if ctx is None:
        return  # правка
    # Прямое сохранение — нет нижнего сообщения
    cli_msg_ids = (await state.get_data()).get("cli_msg_ids", [])
    await state.clear()
    await extender.extend_coke(..., full_ru=ctx.full_ru, full_uz=ctx.full_uz)
    with suppress(TelegramBadRequest, TelegramNotFound):
        await bot.delete_messages(tid, cli_msg_ids)
    fire_and_forget_card_render(bot, ..., msg_id=entry_msg_id)
```

### 2.4. Перевод — невидим менеджеру

Claude пишет финал (#4) только на языке менеджера. Менеджер видит чистый текст. Перевод — тихий запрос к тому же Claude CLI (без `sendMessageDraft`), менеджер его не видит. API ключ не нужен.

### 2.5. Подтверждение — слова

Бот перехватывает: `да`, `подтверждаю`, `подходит`, `ок`, `ok`, `ha`, `yes` (case-insensitive, `.strip().lower()`).
Всё остальное — отправляется в Claude как правка.

### 2.6. Контекстные концовки Claude

Claude сам выбирает концовку на основе `event_context` из правил:

| Ситуация | Концовка |
|---|---|
| Новый текст (пусто) | **Подтверждаешь?** |
| Дополнение к лечению (merge) | **Добавил к лечению. Подтверждаешь?** |
| Замена лечения | **Изменил лечение. Подтверждаешь?** |

### 2.7. Merge mode (только verdict_treatment_flow)

Если лечение ACTIVE и `full_ru` не пустой — Claude получает контекст:
```
ДЕЙСТВИЕ: дополнение лечения
ТЕКУЩЕЕ ЛЕЧЕНИЕ: {existing_full_ru}
НОВЫЙ ВВОД: {raw_text}
```
Claude объединяет старое + новое в один текст.

### 2.8. Рестарт бота

FSM data в Redis переживает рестарт:
- `cli_msg_ids` — id сообщений для удаления
- `last_normalized_text` — последний ответ Claude
- `original_text` — исходный ввод менеджера
- `event_context` — контекст действия

При рестарте:
- Менеджер в `waiting_llm_review`, Claude CLI мёртв
- Менеджер пишет "да" → берём `last_normalized_text` из Redis → переводим → продолжаем
- Менеджер пишет правку → новый Claude CLI → отправляем контекст: "Предыдущий текст: {last}. Менеджер просит: {правка}"

---

## §3. Архитектура — что меняется

### 3.1. Shared code → libs/ (из qa/)

| Откуда | Куда |
|---|---|
| `qa/services/qa_process_manager.py` | `libs/services/claude_process_manager.py` |
| `qa/features/.../waiting_phrases.py` | `libs/templates/waiting_phrases.py` |

QA переключается на импорт из `libs/`. Логика без изменений.

### 3.2. Новый файл: `libs/flows/text_input_cli.py`

Замена для `normalize_text_input()`. Две основные функции:

```python
async def start_cli_normalization(
    msg: Message,
    state: FSMContext,
    bot: Bot,
    process_manager: ClaudeProcessManager,
    *,
    event_context: str,
    existing_text: str | None = None,  # для merge mode
) -> None:
    """Запускает Claude CLI, стримит ответ, переходит в waiting_llm_review."""

async def handle_llm_review(
    msg: Message,
    state: FSMContext,
    bot: Bot,
    process_manager: ClaudeProcessManager,
) -> SaveContext | None:
    """Обрабатывает сообщение в waiting_llm_review.
    Если подтверждение → перевод → SaveContext.
    Если правка → отправляет в Claude → None (ждём дальше).
    """
```

### 3.3. FSM — новое состояние

Каждый flow добавляет `waiting_llm_review` в свой StatesGroup:

**BEFORE:**
```python
class VerdictTreatmentSG(StatesGroup):
    waiting_input = State()
    waiting_end_date = State()
```

**AFTER:**
```python
class VerdictTreatmentSG(StatesGroup):
    waiting_input = State()
    waiting_llm_review = State()  # NEW
    waiting_end_date = State()
```

### 3.4. Flow handler — before/after

**BEFORE** (`verdict_treatment_flow.py:113-173`):
```python
@parent.message(VerdictTreatmentSG.waiting_input, F.text)
@inject
async def stage1_input(msg, state, llm: FromDishka[LLMNormalizer], ...):
    ctx = await normalize_text_input(msg, state, llm)
    if ctx.llm_failed:
        fire_and_forget_sub_doctor_1st_render(bot, ..., error_banner=banner)
        return
    await state.update_data(full_ru=ctx.full_ru, ...)
    await state.set_state(SG.waiting_end_date)
    await show_stage2_calendar(...)
```

**AFTER:**
```python
@parent.message(VerdictTreatmentSG.waiting_input, F.text)
@inject
async def stage1_input(msg, state,
                       process_manager: FromDishka[NormalizerProcessManager],
                       bot: FromDishka[Bot], card_fetcher: FromDishka[CardFetcher]):
    existing_text = None
    if merge_card.treatment.kind == ACTIVE and merge_card.treatment.full_ru:
        existing_text = merge_card.treatment.full_ru
    await start_cli_normalization(
        msg, state, bot, process_manager,
        event_context="лечение по результатам анализов",
        existing_text=existing_text,
    )
    # НЕ переходим к календарю — ждём подтверждения в waiting_llm_review

@parent.message(VerdictTreatmentSG.waiting_llm_review, F.text)
@inject
async def stage1_confirm(msg, state,
                         process_manager: FromDishka[NormalizerProcessManager],
                         bot: FromDishka[Bot], card_fetcher: FromDishka[CardFetcher]):
    ctx = await handle_llm_review(msg, state, bot, process_manager)
    if ctx is None:
        return  # правка, Claude переписал, ждём дальше
    # Подтверждено — показать календарь
    await state.update_data(full_ru=ctx.full_ru, full_uz=ctx.full_uz, ...)
    await state.set_state(SG.waiting_end_date)
    calendar_msg = await bot.send_message(...)  # НИЖНЕЕ
    await state.update_data(calendar_msg_id=calendar_msg.message_id)
```

### 3.5. Calendar/Confirm handler — cleanup

**BEFORE** (calendar pick):
```python
fire_and_forget_card_render(bot, tid, card, msg_id=entry_msg_id)
```

**AFTER:**
```python
# Удалить верхнее + переписку
cli_msg_ids = data.get("cli_msg_ids", [])
entry_msg_id = int(data.get("entry_msg_id", 0))
with suppress(TelegramBadRequest, TelegramNotFound):
    await bot.delete_messages(tid, [entry_msg_id, *cli_msg_ids])
# Нижнее → карточка
calendar_msg_id = int(data.get("calendar_msg_id", 0))
fire_and_forget_card_render(bot, tid, card, msg_id=calendar_msg_id)
```

### 3.6. DI — замена провайдера

**Удалить:**
- `potential/providers/llm_normalizer.py` — весь файл
- `potential/services/llm_normalizer.py` — весь файл (644 строки)
- `potential/services/protocols.py` — `LLMNormalizer` Protocol
- `potential/models/llm.py` — `NormalizedResult` (заменяется на `SaveContext`)

**Добавить:**
```python
# potential/providers/normalizer.py — NEW
class NormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    def normalizer_process_manager(self, settings: Settings) -> NormalizerProcessManager:
        return NormalizerProcessManager(cwd=settings.potential_normalizer_project_path)
```

`NormalizerProcessManager` — это тот же `ClaudeProcessManager` из `libs/`, но с другим `cwd`.

### 3.7. Settings

**BEFORE** (`libs/config.py`):
```python
anthropic_api_key: str = ""
qa_project_path: str = ""
```

**AFTER:**
```python
qa_project_path: str = ""
potential_normalizer_project_path: str = ""  # NEW
# anthropic_api_key — УДАЛЁН
```

### 3.8. .env / .env.test

**Удалить строку:**
```
ANTHROPIC_API_KEY=sk-ant-api03-...
```

**Добавить строку:**
```
POTENTIAL_NORMALIZER_PROJECT_PATH=potential-normalizer
```

### 3.9. Content filter

Зарегистрировать `waiting_llm_review` для всех 21 flow:
```python
content_mw.register(SG.waiting_llm_review.state, ContentRule(allowed={ContentType.TEXT}))
```

---

## §4. Проект potential-normalizer/

### 4.1. Setup скрипт

`scripts/setup_potential_normalizer.sh` — по аналогии с `setup_qa_assistant.sh`:
```bash
mkdir -p "$DIR/.claude/rules"
git init "$DIR" --quiet
cp docs/potential/potential-normalizer-claude.md "$DIR/CLAUDE.md"
cp docs/potential/potential-normalizer-*.md "$DIR/.claude/rules/"
cat > "$DIR/.claude/settings.json" << 'SETTINGS'
{ "permissions": { "deny": ["Edit","Write","Bash","NotebookEdit","Read"] } }
SETTINGS
```

### 4.2. CLAUDE.md — роль + поведение

Файл-источник: `docs/potential/potential-normalizer-claude.md`

Содержимое:
- Ты нормализатор медицинского текста
- Пиши на языке менеджера (русский или узбекский)
- В конце жирным — подтверждение (зависит от контекста)
- Не пропускай ни одной детали из ввода
- Сам выбирай формат: пронумерованный список или проза
- При правках — переписывай полностью
- Telegram HTML: `<b>`, `<i>` — никакого Markdown
- Не используй эмодзи кроме тех что в контексте
- **STRICT RULE: if the input contains typos, is ambiguous, or you are not sure what the manager meant — ASK for clarification. NEVER guess or assume. It is always better to ask once more than to produce incorrect text.**

### 4.3. Rules файлы

Файлы-источники в `docs/potential/`:

| Файл | Содержимое |
|---|---|
| `potential-normalizer-formatting.md` | Правила 1-8 из текущего промпта: не пропускать, список vs проза, merge mode, plain text, Latin-only для узбекского |
| `potential-normalizer-glossary.md` | ДИФ, Коки, ИМТ, ТТГ, ХГЧ, ЭКО, сурмама — таблица терминов |
| `potential-normalizer-examples.md` | 19 примеров (адаптированные из `_SYSTEM_PROMPT_FULL` — вместо JSON выводят текст) |
| `potential-normalizer-tracks.md` | Что значит каждое действие (лечение, коки, анализы, и т.д.) + event_context описания |

---

## §5. Docker / Deploy

### 5.1. Dockerfile

После `setup_qa_assistant.sh` добавить:
```dockerfile
RUN bash scripts/setup_potential_normalizer.sh
```

### 5.2. compose.yaml

Добавить env var:
```yaml
environment:
  POTENTIAL_NORMALIZER_PROJECT_PATH: /app/potential-normalizer
```

Память: Claude CLI ~100-200MB на процесс. Один менеджер = один процесс. Текущий limit 768M. При 2-3 одновременных менеджерах может не хватить → поднять до 1024M.

### 5.3. deploy.yml

В блок `cat > .env` добавить:
```
POTENTIAL_NORMALIZER_PROJECT_PATH=/app/potential-normalizer
```

Удалить:
```
ANTHROPIC_API_KEY=...
```

---

## §5.4. Логирование переписки менеджер↔Claude (ПОЛНОЕ)

Логируем **полный текст** каждого сообщения — и менеджера и Claude. Это НЕ PII (нет телефонов/имён — только медицинский контекст). Цель: видеть как менеджер переписывается, что пишет, сколько правок.

### События structlog

| Событие | Когда | Данные |
|---|---|---|
| `normalizer_input_received` | менеджер написал текст (waiting_input) | `tid`, `contact_id`, `event_context`, `raw_text` (полный текст менеджера) |
| `normalizer_claude_response` | Claude ответил (стриминг закончился) | `tid`, `contact_id`, `response_text` (полный ответ Claude), `is_clarification` (bool — Claude переспросил) |
| `normalizer_correction` | менеджер написал правку (waiting_llm_review, не подтверждение) | `tid`, `contact_id`, `correction_text` (полный текст правки) |
| `normalizer_confirmed` | менеджер подтвердил | `tid`, `contact_id`, `final_ru`, `final_uz`, `correction_count`, `duration_sec` |
| `normalizer_cancelled` | менеджер нажал Отмена | `tid`, `contact_id`, `correction_count` |

### Где эмитить

В `libs/flows/text_input_cli.py`:
- `start_cli_normalization()` — `normalizer_input_received` + `normalizer_claude_response`
- `handle_llm_review()` — `normalizer_correction` / `normalizer_claude_response` / `normalizer_confirmed`

В handler'е отмены:
- `normalizer_cancelled`

---

## §6. QA refactor — shared code

### 6.1. QA imports → libs/

**BEFORE:**
```python
from qa.services.qa_process_manager import ClaudeProcessManager
from qa.features.qa_assistant.waiting_phrases import get_random_phrase
```

**AFTER:**
```python
from libs.services.claude_process_manager import ClaudeProcessManager
from libs.templates.waiting_phrases import get_random_phrase
```

Затронутые файлы:
- `qa/features/qa_assistant/handlers/handler.py`
- `qa/services/qa_tab_service.py`
- `qa/providers/qa_provider.py`
- `tests/qa/`

### 6.2. Удалить из qa/

- `qa/services/qa_process_manager.py` → перенесён в `libs/`
- `qa/features/qa_assistant/waiting_phrases.py` → перенесён в `libs/`

---

## §7. Тесты

### 7.1. Удалить

- `tests/potential/services/test_llm_normalizer.py` — тесты API нормализатора
- `tests/potential/providers/test_llm_normalizer_provider.py` — тесты DI провайдера
- `tests/potential/features/potential_pipeline/handlers/finale/` — тесты мёртвого кода

### 7.2. Изменить

- `tests/potential/conftest.py` — заменить `AsyncMock(spec=GeminiLLMNormalizer)` на mock `NormalizerProcessManager`
- `tests/potential/features/potential_pipeline/handlers/track_b/test_verdict_treatment_merge_s39.py` — адаптировать под CLI

### 7.3. Добавить

- `tests/libs/services/test_claude_process_manager.py` — перенесённые из `tests/qa/`
- `tests/libs/templates/test_waiting_phrases.py`
- Тесты для `handle_llm_review`: подтверждение, правка, рестарт

---

## §8. Полный список flow-файлов (21)

### Календарь (18)

| Трек | Файл | event_context |
|---|---|---|
| A | `period_cancel_flow` | причина отмены ожидания месячных |
| A | `period_reschedule_flow` | причина переноса месячных |
| A | `coke_stop_flow` | причина прекращения курса коков |
| B | `verdict_treatment_flow` | лечение по результатам анализов |
| B | `verdict_rejected_flow` | причина отказа врача |
| B | `treatment_prolong_flow` | изменение лечения |
| B | `treatment_cancel_flow` | причина отмены лечения |
| B | `analyses_reschedule_flow` | причина переноса анализов |
| B | `analyses_cancel_flow` | причина неявки на анализы |
| B | `analyses_result_reschedule_flow` | причина переноса повторных анализов |
| B | `donor_verdict_rejected_flow` | причина отказа 2-го врача |
| C | `other_text_flow` | что мешает пройти программу |
| C | `other_cancel_flow` | причина отмены Другое |
| C | `other_reschedule_picker` | причина переноса Другое |
| D | `dif_reschedule_flow` | причина переноса ДИФ |
| D | `dif_skip_flow` | причина отмены ДИФ |
| D | `flight_reschedule_flow` | причина переноса вылета |
| D | `not_flown_flow` | причина отмены вылета |

### Да/Нет (2)

| Трек | Файл | event_context |
|---|---|---|
| Terminal | `archive_flow` (✏️ Своя) | причина архивации |
| Terminal | `return_flow` (✏️ Своя) | причина возврата в обзвон |

### Прямое сохранение (1)

| Трек | Файл | event_context |
|---|---|---|
| A | `coke_extend_flow` | причина продления коков |

---

## Files affected

### Новые файлы
- `libs/services/claude_process_manager.py` (из qa/)
- `libs/templates/waiting_phrases.py` (из qa/)
- `libs/flows/text_input_cli.py`
- `potential/providers/normalizer.py`
- `scripts/setup_potential_normalizer.sh`
- `docs/potential/potential-normalizer-claude.md`
- `docs/potential/potential-normalizer-formatting.md`
- `docs/potential/potential-normalizer-glossary.md`
- `docs/potential/potential-normalizer-examples.md`
- `docs/potential/potential-normalizer-tracks.md`

### Изменённые файлы
- `libs/config.py` — удалить `anthropic_api_key`, добавить `potential_normalizer_project_path`
- `libs/flows/text_input_llm.py` — может остаться для обратной совместимости, но `normalize_text_input()` больше не используется
- 21 flow-файл — новый state + новые handlers
- `potential/features/potential_pipeline/handlers/__init__.py` — удалить finale, добавить registrations
- `potential/features/potential_pipeline/callbacks.py` — удалить `FinalSub*`
- `qa/features/qa_assistant/handlers/handler.py` — import из libs/
- `qa/services/qa_tab_service.py` — import из libs/
- `qa/providers/qa_provider.py` — import из libs/
- `Dockerfile` — добавить `setup_potential_normalizer.sh`
- `compose.yaml` — env var, memory limit
- `.github/workflows/deploy.yml` — env var
- `.env` — удалить ANTHROPIC_API_KEY, добавить POTENTIAL_NORMALIZER_PROJECT_PATH
- `.env.test` — то же

### Удалённые файлы
- `qa/services/qa_process_manager.py` (перенесён в libs/)
- `qa/features/qa_assistant/waiting_phrases.py` (перенесён в libs/)
- `potential/services/llm_normalizer.py`
- `potential/providers/llm_normalizer.py`
- `potential/models/llm.py`
- `potential/features/potential_pipeline/handlers/finale/*`
- `potential/features/potential_pipeline/render/sub_finale.py`
