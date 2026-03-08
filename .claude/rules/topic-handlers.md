# Topic Handlers (MANDATORY)
All handlers in `features/topic/handlers/` MUST follow these rules. Violation = bug.
## CRITICAL
1. **Entry point = callback button** — every topic flow starts with `@router.callback_query(TopicMenuCallback.filter(F.action == "xxx"))`. Menu button press → sets FSM state → subsequent steps via message handlers. CallbackQuery is NOT filtered by ContentFilterMiddleware (always passes through)
2. **FSM state filter on every message handler** — after entry point, each message handler MUST filter by FSM state: `@router.message(TopicSG.waiting_xxx)`. Without FSM filter the handler fires in any state — this is a bug
3. **ContentFilterMiddleware rule for every FSM state** — for each new FSM state, MUST add a rule in `ContentFilterMiddleware rules` in `setup()`: `TopicSG.waiting_xxx.state: ContentRule(frozenset({...}), Template.error_msg())`. Without a rule — any content type passes through middleware unchecked
4. **FSMMessageTracker — track EVERYTHING** — every incoming message: `tracker.track(message.message_id)`. Every bot reply: `tracker.send_and_track(...)`. Including validation errors. On "Clear" button `tracker.clear_all()` deletes all. Untracked message = garbage left in chat
5. **Bilingual texts** — all templates via `_t(ru=..., uz=...)` from `libs.i18n`. Language auto-detected from Telegram `language_code` by `LangMiddleware`. Hardcoded strings in handlers are forbidden
## HIGH
6. **Templates in separate file** — each handler `handlers/xxx.py` has its own `templates/xxx.py` with `@dataclass(frozen=True, slots=True)`. Methods are `@staticmethod`, return `str`. Middleware block messages — also in the handler's template file
7. **Validation in handler** — middleware filters content format (photo/text/document), handler validates content (MIME `image/*`, text length, email format). Validation reply — via `tracker.send_and_track()`
8. **Inter-step data via FSM** — `state.update_data(key=value)` to pass data between handlers in multi-step flow. `state.get_data()` to read. `state.set_state(None)` in the final step to reset
9. **One handler per step** — multi-step flow splits into `handlers/flow_name/` directory with one file per step. `__init__.py` assembles sub-routers via `create_router()`
10. **DI via Protocols only** — handlers depend on `FromDishka[ProtocolName]`, never concrete classes. Each service has a Protocol in `services/protocols.py` or `repositories/protocols.py` (ISP: one protocol per use-case). Provider in `call_bot/providers/` wires concrete class → Protocol via `AnyOf`. APP scope for heavy clients (HTTP, OCR), REQUEST scope for repos/services with per-request state
11. **Read-only callback handlers** — monitor button (pollers) is callback-only, no FSM state, no ContentFilterMiddleware rule needed. Pattern: `TopicMenuCallback.filter(F.action == "xxx")` → read data → `callback.answer()` (popup) or `msg.answer()` (message). No tracker needed
