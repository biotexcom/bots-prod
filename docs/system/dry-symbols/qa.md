# dry symbols — qa — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 9053c49d5 · symbols 18 · documented 2 · undocumented 16 -->

## clear
`clear(telegram_id) -> None` · `apps/qa/repositories/redis_qa_session.py:53`
`clear_activity(telegram_id) -> None` · `apps/qa/repositories/redis_qa_session.py:42`

## enter
`enter(telegram_id) -> QaSurface` · `apps/qa/services/qa_tab_service.py:23`
`enter_prompt() -> str` · `apps/qa/features/qa_assistant/templates.py:10`

## get
`get_last_activity(telegram_id) -> datetime | None` · `apps/qa/repositories/redis_qa_session.py:38`
`get_msg_ids(telegram_id) -> list[int]` · `apps/qa/repositories/redis_qa_session.py:45`

## report
`report_button() -> str` · `apps/qa/features/qa_assistant/templates.py:40`
`report_caption(window_phrase) -> str` · `apps/qa/features/qa_assistant/templates.py:58`

## other verbs
`add_msg_id(telegram_id, msg_id) -> None` · `apps/qa/repositories/redis_qa_session.py:24`
`build_home_keyboard() -> InlineKeyboardMarkup` — The assistant Home keyboard: one BLUE report button below the intro. · `apps/qa/features/qa_assistant/report_view.py:14`
`building_report() -> str` · `apps/qa/features/qa_assistant/templates.py:47`
`cleanup(telegram_id) -> list[int]` · `apps/qa/services/qa_tab_service.py:38`
`could_not_answer() -> str` · `apps/qa/features/qa_assistant/templates.py:65`
`empty_report() -> str` · `apps/qa/features/qa_assistant/templates.py:51`
`stop_all() -> None` · `apps/qa/services/qa_tab_service.py:48`

## types
`QATemplates` · `apps/qa/features/qa_assistant/templates.py:8`

## errors

## services
`QATabService` · `apps/qa/services/qa_tab_service.py:11`
`RedisQASession` — Tracks the visit's message ids for tab-leave cleanup. Conversational · `apps/qa/repositories/redis_qa_session.py:14`

## constants
