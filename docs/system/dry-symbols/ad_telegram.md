# dry symbols — ad_telegram — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 46f8618d · symbols 11 · documented 1 · undocumented 10 -->

## get
`get_anchor(telegram_id) -> int | None` · `apps/ad_telegram/repositories/redis_ad_session.py:24`
`get_greeting(telegram_id) -> int | None` · `apps/ad_telegram/repositories/redis_ad_session.py:31`

## save
`save_anchor(telegram_id, message_id) -> None` · `apps/ad_telegram/repositories/redis_ad_session.py:21`
`save_greeting(telegram_id, message_id) -> None` · `apps/ad_telegram/repositories/redis_ad_session.py:28`

## other verbs
`clear_flow(telegram_id) -> None` · `apps/ad_telegram/repositories/redis_ad_session.py:35`
`is_submitted(telegram_id) -> bool` · `apps/ad_telegram/repositories/redis_ad_session.py:43`
`register_all(router, bot, storage, session) -> None` — Wire entry/steps/confirm/cancel/submit onto ``router``. · `apps/ad_telegram/features/intake/handlers.py:215`
`set_submitted(telegram_id) -> None` · `apps/ad_telegram/repositories/redis_ad_session.py:40`

## types
`AdIntakeTemplates` · `apps/ad_telegram/features/intake/templates.py:11`

## errors

## services
`RedisAdSession` · `apps/ad_telegram/repositories/redis_ad_session.py:15`

## constants
`TELEGRAM_CHANNEL = Channel(source=TELEGRAM_AD, pool_flag_column='receives_ad_le…` · `apps/ad_telegram/channel.py:9`
