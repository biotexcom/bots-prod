# S49 — AI Q&A Assistant (Prototype)

## Problem
Менеджеры (trainee) не знают как работать с ботом — ни с Потенциальными, ни с обзвоном. Сейчас единственный способ — спросить координатора. Хотим дать возможность задать вопрос прямо из бота и получить стриминговый ответ от Claude.

## Solution
Кнопка "❓" (прототип: в потенциальном списке, позже — и в обзвоне) → FSM `waiting_question` сразу → менеджер просто пишет текст → Claude Code CLI (живой subprocess, подписка Max x20) → `stream-json` stdout → `sendMessageDraft` (стриминг в реальном времени, HTML-форматирование) → финализация `sendMessage`. Msg_ids хранятся в Redis. При выходе из Q&A — все Q&A сообщения удаляются из чата.

## Architecture decision: project-level package
Q&A — **отдельный top-level пакет `qa/`** на уровне `call_bot/` и `potential/`, НЕ внутри `potential/`. Причины:
1. Q&A отвечает на вопросы о ВСЁМ боте — и потенциальные, и обзвон
2. `qa-assistant/` (Claude Code проект) видит `docs/potential/` И `docs/call/`
3. Прототип: кнопка входа в потенциальном списке. Позже — и в обзвоне
4. Следует тому же паттерну: `qa/features/`, `qa/services/`, `qa/repositories/`, `qa/providers/`

## UX Flow
```
1. Менеджер на списке Потенциальных
2. Нажимает кнопку "❓ Помощь" (inline, отдельной строкой под списком)
3. Бот:
   a) Запускает Claude Code subprocess для этого менеджера
   b) FSM → QASg.waiting_question (менеджер СРАЗУ может писать текст)
   c) Сохраняет msg_id в Redis
4. Менеджер пишет вопрос текстом
5. Бот:
   a) send_chat_action("typing") — мгновенно
   b) Пишет вопрос в stdin Claude Code процесса (stream-json format)
   c) Читает stdout (stream-json):
      - thinking events → sendMessageDraft с 🤔 и parse_mode HTML
      - text_delta events → sendMessageDraft с накопленным текстом и parse_mode HTML
   d) sendMessage — финализирует draft в постоянное сообщение с кнопками
   e) Под ответом — кнопка: [💎 Потенциальные]
   f) Сохраняет msg_ids (вопрос + ответ) в Redis
6. FSM остаётся в QASg.waiting_question — менеджер может писать следующий вопрос
7. При выходе (кнопка [💎 Потенциальные] или переход на обзвон/другой флоу):
   - Убить Claude Code subprocess
   - Удалить все Q&A сообщения из чата (по msg_ids из Redis)
   - Очистить Redis (msg_ids)
   - FSM → clear
   - Вернуть на список потенциальных (edit main message)
```

## Verified (2026-05-23)
Все критические компоненты протестированы в dev:
1. **Живой subprocess** — `--input-format stream-json` + `--output-format stream-json` + `-p`. Процесс НЕ завершается после ответа, ждёт следующий вопрос через stdin. `--resume` НЕ нужен.
2. **stdin format**: `{"type":"user","message":{"role":"user","content":"вопрос"}}\n`
3. **sendMessageDraft** работает в aiogram 3.27. Поддерживает `parse_mode="HTML"`.
4. **Thinking + text streaming** — thinking: `content_block_start(thinking)` + `content_block_delta(thinking_delta)`, текст: `content_block_start(text)` + `content_block_delta(text_delta)`.
5. **Ответ ~3-5 сек** на Sonnet. Thinking ~1 сек, overhead на первый вопрос ~1 сек.

## Architecture

### Package structure
```
qa/                              # top-level bounded context
  __init__.py
  features/
    __init__.py                  # auto_discover() — same pattern as potential/
    qa_assistant/
      __init__.py                # setup(container, content_mw) → Router
      handlers/
        __init__.py
        handler.py               # on_enter, on_question, on_back
      states.py                  # QASg
      callbacks.py               # QAAction
      templates.py               # QATemplates
  services/
    __init__.py
    qa_process_manager.py        # ClaudeProcessManager + StreamEvent
  repositories/
    __init__.py
    redis_qa_session.py          # RedisQASession
  providers/
    __init__.py                  # get_all_providers()
    qa_provider.py               # QAProvider
```

### main.py integration
```python
from qa.features import auto_discover as discover_qa_features
from qa.providers import get_all_providers as get_qa_providers

# Container: add get_qa_providers()
container = make_async_container(
    *get_libs_providers(), *get_call_providers(),
    *get_potential_providers(), *get_qa_providers(),
)

# Routers: add qa_routers
qa_routers = await discover_qa_features(container, content_mw)
for r in chain(call_routers, potential_routers, qa_routers):
    dp.include_router(r)
```

### Claude Code CLI subprocess (verified)
```
claude -p \
  --input-format stream-json \
  --output-format stream-json \
  --verbose \
  --include-partial-messages \
  --model sonnet \
  --cwd {qa_project_path}
```
- `-p` + `--input-format stream-json` = живой subprocess, принимает вопросы через stdin
- Процесс живёт пока менеджер в Q&A режиме
- Вопросы: NDJSON в stdin
- Ответы: NDJSON из stdout

### Streaming pipeline
```
Менеджер пишет вопрос
  → handler (FSM waiting_question)
  → send_chat_action("typing")
  → proc.stdin.write(json + "\n")
  → async for line in proc.stdout:
  │
  │  stream_event.content_block_start(thinking) → phase = "thinking"
  │  stream_event.content_block_delta(thinking_delta) → sendMessageDraft(🤔 text, HTML)
  │  stream_event.content_block_start(text) → phase = "answering"
  │  stream_event.content_block_delta(text_delta) → sendMessageDraft(accumulated, HTML)
  │  type=result → sendMessage(final_text, HTML, reply_markup=kb)
  │
  → save msg_ids to Redis
```

### Subprocess lifecycle
```
Менеджер нажал [❓ Помощь]
  → ClaudeProcessManager.start(tid)
  → asyncio.create_subprocess_exec(...)
  → процесс живёт пока менеджер в Q&A

Менеджер пишет вопрос
  → ClaudeProcessManager.send(tid, question)
  → stdin.write(NDJSON)
  → async for line in stdout → yield StreamEvent
  → процесс НЕ умирает

Менеджер уходит (💎 Потенциальные / обзвон / другой флоу)
  → ClaudeProcessManager.stop(tid)
  → proc.terminate() + wait(timeout=5), fallback proc.kill()
```

### qa-assistant directory
Отдельный изолированный проект — Claude видит ТОЛЬКО бизнес-спеки, НЕ видит код.
- Dev: `qa-assistant/` в корне этого репо (gitignored)
- Prod: `~/qa-assistant/` на сервере
- Симлинки на `docs/potential/` И `docs/call/` — Claude отвечает по обоим доменам

### Storage
```
Redis:
  qa:{telegram_id}:msg_ids → JSON list of int
  TTL: 24 часа

In-memory (Python):
  ClaudeProcessManager._processes: dict[int, asyncio.subprocess.Process]
  При рестарте бота — процессы умирают, менеджер заходит в Q&A заново.
```
FSM state в Redis через RedisStorage — переживает рестарт.

### Draft formatting
- `parse_mode="HTML"` — и на draft, и на финальном sendMessage
- CLAUDE.md qa-assistant инструктирует отвечать в Telegram HTML
- Draft интервал: **0.5 сек** (плавный вывод)
- Минимум **30 символов** между обновлениями draft
- Thinking draft: последние 300 символов с 🤔

### Thinking display (verified)
```
Секунда 0.0  — "Бот печатает..." (chat_action)
Секунда 0.3  — draft: "🤔 Менеджер спрашивает про анализы..."
Секунда 0.8  — draft: "🤔 Анализы добавляются через карточку..."
Секунда 1.5  — draft: "<b>Чтобы добавить анализы:</b>\n1. Откройте карточку..."
Секунда 2.0  — draft text grows...
Секунда 5.0  — sendMessage: полный HTML-ответ + кнопка
```

## Components

### 1. States
```python
class QASg(StatesGroup):
    waiting_question = State()
```

### 2. Callbacks
```python
class QAAction(CallbackData, prefix="qa"):
    action: Literal["enter", "back"]
```

### 3. Handler
- `on_enter` — QAAction(enter) → запустить subprocess, FSM → waiting_question
- `on_question` — StateFilter(waiting_question) + Message(F.text) → stream Q&A
- `on_back` — QAAction(back) → убить процесс, удалить сообщения, FSM clear

### 4. ClaudeProcessManager
```python
class ClaudeProcessManager:
    __slots__ = ("_processes", "_cwd")

    async def start(self, tid: int) -> None: ...
    async def send(self, tid: int, question: str) -> AsyncIterator[StreamEvent]: ...
    async def stop(self, tid: int) -> None: ...
    def is_alive(self, tid: int) -> bool: ...
```

### 5. StreamEvent
```python
@dataclass(frozen=True, slots=True)
class StreamEvent:
    kind: Literal["thinking", "text", "end"]
    text: str
```

### 6. RedisQASession
```python
class RedisQASession:
    async def get_msg_ids(self, tid: int) -> list[int]: ...
    async def add_msg_id(self, tid: int, msg_id: int) -> None: ...
    async def clear(self, tid: int) -> None: ...
```

### 7. Templates
```python
class QATemplates:
    @staticmethod
    def back_button_label() -> str:
        return _t(ru="◀ Назад", uz="◀ Orqaga")
```
Back button — generic "Назад", не привязан к конкретному модулю. Хендлер `on_back` определяет куда вернуть (потенциальные / обзвон) по текущему контексту (из какого таба пришёл менеджер).

### 8. Provider
- `ClaudeProcessManager` — APP scope (singleton, in-memory dict процессов)
- `RedisQASession` — APP scope (stateless wrapper вокруг Redis)

### 9. ContentFilterMiddleware
`content_mw.register(QASg.waiting_question.state, ContentRule(allowed={ContentType.TEXT}))` — только текст. Регистрация в `qa/features/qa_assistant/__init__.py::setup()`.

### 10. Entry points (prototype: только потенциальные)
- Кнопка `QAAction(action="enter")` в `build_list_keyboard()` — отдельный ряд
- `ListTemplates.btn_qa_help()` — билингвальный текст в `potential/` templates
- Позже: аналогичная кнопка в `call_bot/` trainee view

## Tradeoffs
| Решение | Почему |
|---|---|
| Top-level `qa/` пакет, не `potential/` | Q&A отвечает про ОБА домена; следует Modular Monolith паттерну |
| Claude Code CLI, не Anthropic API | Max x20, нет API key, нет SDK |
| Живой subprocess через input-format stream-json | Multi-turn, один процесс на сессию |
| model sonnet | 2-6 сек, достаточно для Q&A |
| parse_mode HTML на draft и финальном | Жирный, курсив, абзацы |
| Draft 0.5с + min 30 chars | Плавный вывод |
| In-memory процессы | Не сериализуемы, при рестарте заново |
| qa-assistant read-only, только спеки | Claude не видит код |
| Удалять сообщения при выходе | Чат чистый |

## Concurrency
- Каждый менеджер = свой subprocess
- Max x20: 3-5 параллельных сессий надёжно
- Лимиты на стороне Max x20

## Files affected
| File | Change |
|---|---|
| `qa/__init__.py` | NEW — package marker |
| `qa/features/__init__.py` | NEW — `auto_discover()` (same pattern as `potential/features/`) |
| `qa/features/qa_assistant/__init__.py` | NEW — `setup()` → Router, content filter registration |
| `qa/features/qa_assistant/handlers/handler.py` | NEW — on_enter, on_question, on_back |
| `qa/features/qa_assistant/states.py` | NEW — `QASg` StatesGroup |
| `qa/features/qa_assistant/callbacks.py` | NEW — `QAAction` CallbackData |
| `qa/features/qa_assistant/templates.py` | NEW — bilingual QATemplates |
| `qa/services/qa_process_manager.py` | NEW — subprocess lifecycle + stream parsing |
| `qa/repositories/redis_qa_session.py` | NEW — Redis msg_ids |
| `qa/providers/__init__.py` | NEW — `get_all_providers()` |
| `qa/providers/qa_provider.py` | NEW — DI provider |
| `libs/config.py` | MODIFY — add `qa_project_path` setting |
| `main.py` | MODIFY — import + register qa providers + qa routers |
| `potential/features/potential_pipeline/render/list_view.py` | MODIFY — кнопка "❓ Помощь" |
| `potential/features/potential_pipeline/templates/list.py` | MODIFY — `btn_qa_help()` |
| `.gitignore` | MODIFY — add `qa-assistant/` |
| `qa-assistant/CLAUDE.md` | NEW (gitignored) — system prompt |
| `qa-assistant/docs/potential/` | NEW (gitignored) — symlinks to potential specs |
| `qa-assistant/docs/call/` | NEW (gitignored) — symlinks to call-bot specs |
| `scripts/setup_qa_assistant.sh` | NEW — creates qa-assistant dir with symlinks |

## Not in scope (prototype)
- Логирование вопросов в БД
- Rate limiting
- Q&A из карточки (только из списка)
- Q&A из обзвона (кнопка в trainee view)
- Настройка thinking visibility
