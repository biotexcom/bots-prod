# dry symbols — qa — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 0b86e504 · symbols 12 · documented 2 · undocumented 10 -->

## clear
`clear(telegram_id) -> None` · `apps/qa/repositories/redis_qa_session.py:53`
`clear_activity(telegram_id) -> None` · `apps/qa/repositories/redis_qa_session.py:42`

## get
`get_last_activity(telegram_id) -> datetime | None` · `apps/qa/repositories/redis_qa_session.py:38`
`get_msg_ids(telegram_id) -> list[int]` · `apps/qa/repositories/redis_qa_session.py:45`

## other verbs
`add_msg_id(telegram_id, msg_id) -> None` · `apps/qa/repositories/redis_qa_session.py:24`
`build_home_keyboard() -> InlineKeyboardMarkup` — The assistant Home keyboard: one BLUE report button below the intro. · `apps/qa/features/qa_assistant/report_view.py:14`
`cleanup(telegram_id) -> list[int]` · `apps/qa/services/qa_tab_service.py:37`
`enter(telegram_id) -> QaSurface` · `apps/qa/services/qa_tab_service.py:23`
`stop_all() -> None` · `apps/qa/services/qa_tab_service.py:46`

## types
`QATemplates` · `apps/qa/features/qa_assistant/templates.py:8`

## errors

## services
`QATabService` · `apps/qa/services/qa_tab_service.py:11`
`RedisQASession` — Tracks the visit's message ids for tab-leave cleanup. Conversational · `apps/qa/repositories/redis_qa_session.py:14`

## constants
