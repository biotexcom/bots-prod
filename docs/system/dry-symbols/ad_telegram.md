# dry symbols — ad_telegram — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: cdb08ddf0 · symbols 35 · documented 1 · undocumented 34 -->

## already
`already_in_work(pseudonym) -> str` · `apps/ad_telegram/features/intake/templates.py:145`
`already_submitted() -> str` · `apps/ad_telegram/features/intake/templates.py:158`

## ask
`ask_age() -> str` · `apps/ad_telegram/features/intake/templates.py:59`
`ask_name() -> str` · `apps/ad_telegram/features/intake/templates.py:52`
`ask_phone() -> str` · `apps/ad_telegram/features/intake/templates.py:66`

## btn
`btn_back() -> str` · `apps/ad_telegram/features/intake/templates.py:250`
`btn_cancel() -> str` · `apps/ad_telegram/features/intake/templates.py:226`
`btn_edit() -> str` · `apps/ad_telegram/features/intake/templates.py:234`
`btn_edit_age() -> str` · `apps/ad_telegram/features/intake/templates.py:242`
`btn_edit_name() -> str` · `apps/ad_telegram/features/intake/templates.py:238`
`btn_edit_phone() -> str` · `apps/ad_telegram/features/intake/templates.py:246`
`btn_start() -> str` · `apps/ad_telegram/features/intake/templates.py:222`
`btn_submit() -> str` · `apps/ad_telegram/features/intake/templates.py:230`

## err
`err_age_not_number() -> str` · `apps/ad_telegram/features/intake/templates.py:198`
`err_name() -> str` · `apps/ad_telegram/features/intake/templates.py:191`
`err_phone() -> str` · `apps/ad_telegram/features/intake/templates.py:205`

## final
`final_generic(name) -> str` · `apps/ad_telegram/features/intake/templates.py:130`
`final_named(name, pseudonym) -> str` · `apps/ad_telegram/features/intake/templates.py:115`

## get
`get_anchor(telegram_id) -> int | None` · `apps/ad_telegram/repositories/redis_ad_session.py:24`
`get_greeting(telegram_id) -> int | None` · `apps/ad_telegram/repositories/redis_ad_session.py:31`

## save
`save_anchor(telegram_id, message_id) -> None` · `apps/ad_telegram/repositories/redis_ad_session.py:21`
`save_greeting(telegram_id, message_id) -> None` · `apps/ad_telegram/repositories/redis_ad_session.py:28`

## other verbs
`age_rejected() -> str` · `apps/ad_telegram/features/intake/templates.py:178`
`clear_flow(telegram_id) -> None` · `apps/ad_telegram/repositories/redis_ad_session.py:35`
`edit_menu(name, age, phone) -> str` · `apps/ad_telegram/features/intake/templates.py:100`
`greeting() -> str` · `apps/ad_telegram/features/intake/templates.py:13`
`is_submitted(telegram_id) -> bool` · `apps/ad_telegram/repositories/redis_ad_session.py:43`
`post_submit_hint() -> str` · `apps/ad_telegram/features/intake/templates.py:165`
`register_all(router, bot, storage, session) -> None` — Wire entry/steps/confirm/cancel/submit onto ``router``. · `apps/ad_telegram/features/intake/handlers.py:215`
`set_submitted(telegram_id) -> None` · `apps/ad_telegram/repositories/redis_ad_session.py:40`
`submit_failed() -> str` · `apps/ad_telegram/features/intake/templates.py:212`
`summary(name, age, phone) -> str` · `apps/ad_telegram/features/intake/templates.py:83`

## types
`AdIntakeTemplates` · `apps/ad_telegram/features/intake/templates.py:11`

## errors

## services
`RedisAdSession` · `apps/ad_telegram/repositories/redis_ad_session.py:15`

## constants
`TELEGRAM_CHANNEL = Channel(source=TELEGRAM_AD, pool_flag_column='receives_ad_le…` · `apps/ad_telegram/channel.py:9`
