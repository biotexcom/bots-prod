# System — ad-intake (public Telegram lead form)

Technical twin of `ai/surfaces/qa-assistant/ad_telegram/skills/ad_telegram-ad-intake/SKILL.md`. The dedup/round-robin engine lives in the SHARED `libs/ad_intake/` core (W1, 2026-05-31); `ad_telegram/` is a thin adapter. Cross-project rule: `ad_telegram` and `libs/ad_intake` import only `libs/`.

## Screens ↔ files

| Surface | File |
|---|---|
| Public router + handlers (welcome, 3 questions, confirm, submit, cancel) | `ad_telegram/features/intake/handlers.py` |
| Feature setup (filters, content rules, router) | `ad_telegram/features/intake/__init__.py` |
| FSM states | `ad_telegram/features/intake/states.py` (`AdIntakeSG`) |
| Callbacks (`adst`/`adsb`/`aded`/`adcn`) | `ad_telegram/features/intake/callbacks.py` |
| Bilingual texts | `ad_telegram/features/intake/templates.py` (`AdIntakeTemplates`) |
| Telegram channel descriptor | `ad_telegram/channel.py` (`TELEGRAM_CHANNEL`) |
| Form session (Redis anchors + 24h submitted flag) | `ad_telegram/repositories/redis_ad_session.py` |
| Intake orchestration (dedup, round-robin, park, create/refresh/skip) | `libs/ad_intake/service.py` (`IntakeService.submit`) |
| Repo (find live / find trash / create / refresh / set-source / seats / advisory lock) | `libs/ad_intake/repo.py` |
| Repo Protocol (consumed boundary) | `libs/ad_intake/protocols.py` (`AdIntakeRepo`) |
| Value objects | `libs/ad_intake/models.py` |
| Round-robin strategy (pure) | `libs/ad_intake/round_robin.py` |
| Channel descriptor type | `libs/ad_intake/channel.py` |
| Channel icons (plain unicode) | `libs/common/channel_icons.py` (`TELEGRAM_ICON = "📣"`, `WHATSAPP_ICON = "💬"`) |
| Validated text-step engine (AD1) | `libs/flows/text_step.py` (`register_text_step`) |
| Self-deleting error replies (3s) | `libs/common/autodelete.py` (`reply_and_autodelete`) |
| DI (provided ONCE) | `libs/providers/ad_intake.py` (`AdIntakeProvider`) via `get_libs_providers()` |

## Access gating + FSM

PUBLIC surface — NO `ManagerAccessMiddleware`. The parent router filters `PrivateChatFilter` + `NotManagerFilter` on message AND callback_query; `NotManagerFilter` returns False for `from_user is None` (anonymous/channel senders) and for ANY known manager, active or deactivated (their gated routers take over). `AdIntakeSG`: `waiting_name → waiting_age → waiting_phone → waiting_confirm`, edit re-entry via `editing_name`/`editing_age`/`editing_phone` (each → `waiting_confirm`), terminal `done`. Name + phone steps run on the shared `register_text_step` engine; age is a bespoke handler (3 outcomes: not-digit / out-of-range reject / advance) registered twice (linear + editing). Validators: name = `isalpha` per char plus ` -'`, 2–60 chars, ≥1 letter, `.title()`; phone = `parse_uz_phone` (country code 998 + `is_possible_number`; mobile AND landline pass — see `docs/system/apps/call/contact-phones.md`).

## Redis session (`RedisAdSession`)

Keys `ad:flow:{tid}` (anchor msg id), `ad:greeting:{tid}` (welcome msg id), `ad:submitted:{tid}` (24h re-apply guard) — ALL with TTL 86 400 s; the ad flow is strictly 24h regardless of the global RedisStorage 7-day FSM TTL. The anchor key is the liveness source of truth: every anchor-editing handler resolves it via `_resolve_anchor`; `None` (expired mid-flow) → `on_anchor_lost` recovery = clear FSM + re-send the greeting. `/start` best-effort deletes the stored greeting + anchor messages, then `state.clear()` + `clear_flow` + fresh greeting. `on_begin` re-saves the greeting id (a prior cancel's `clear_flow` wiped it) so a later cancel can restore the «📝» button onto it. `set_submitted` fires only after a successful submit — an age-declined woman is NOT held 24h.

## Content-filter rules (global middleware)

Registered in `setup()` on the GLOBAL `ContentFilterMiddleware`: the six text states → `ContentRule(allowed={"text"}, error_msg=ContentFilterTemplates.send_text_formal)` (вы-form variant); `waiting_confirm` → `allowed=∅`, `use_menu_buttons`; `done` → `allowed=∅`, `AdIntakeTemplates.post_submit_hint` — blocks EVERY content type post-submit, auto-deleted after 3s; NO terminal handler is registered. Wrong-VALUE errors go through `reply_and_autodelete` (same 3s, both messages).

## Submit flow — `IntakeService.submit(channel, telegram_id?, name?, age?, phone_e164, has_ad)`

`phone = normalize_phone(phone_e164)` (digits, no `+`); `dialable = has_uz_number([phone])`. One transaction, opened with `pg_advisory_xact_lock(AD_ASSIGN_ADVISORY_LOCK_KEY)` so two concurrent submits cannot both fill a trainee's last slot (count→assign is serialized). `has_ad` is the raise signal:

| Phone state | `has_ad=True` | `has_ad=False` |
|---|---|---|
| In work (`hot`/`warm`/`in_program`) | set source only → `already_assigned` | set source only → `already_assigned` |
| Obzvon stage (`new`/`assigned`/`called`/`blocked`) | refresh (rise to top) → `refreshed` | no-op → `skipped` |
| Archived (live row) | new lead → `created` | no-op → `skipped` |
| Trashed (in `contacts_trash`, by phone) | new lead → `created` | no-op → `skipped` |
| New phone (no live + no trash) | create → `created` | create → `created` |

Telegram always passes `has_ad=True`, so the `skipped` column is unreachable from the form. The `skipped` no-op + trash branches exist for W2 (WhatsApp plain chat / re-click). `IntakeOutcome(kind, contact_id, manager_pseudonym)`; `skipped` with a pseudonym raises in `__post_init__` (a no-op must never name a manager). The adapter maps: `already_assigned` → `already_in_work`; pseudonym present → `final_named`; else `final_generic`. Any submit exception → `ad_lead_submit_failed` (logger.exception → error topic) + `submit_failed` banner with the summary keyboard kept for retry.

## Round-robin — pool-only, per-source, no cap (AD4)

`_pick_seat` is single-tier: ONLY active managers with `channel.pool_flag_column` true (no under-cap filter — the 10-cap never gates intake; no fallback pool of all active managers). `ManagerSeat` carries no load count. Recency (`last_assigned_at` = max `assigned_at` over `source = channel.source` ONLY) so Telegram and WhatsApp queues do not skew each other; never-assigned seats win first (NULLS first), tie-break lowest `telegram_id` (`pick_least_recently_assigned`, pure). `pool_flag_column` is whitelist-validated (`_POOL_FLAG_COLUMNS`, derived from the `POOL_FLAG_SOURCES` registry in `libs/ad_intake/pool_flags.py`) before it reaches the SQL — no raw interpolation (security.md §5).

**Empty pool ⇒ park, never refuse**: when NO active manager carries the channel's flag, create/refresh writes `status='new'`, `assigned_to=NULL`, `assigned_at=NULL` — the woman still sees the accepted message (the no-name `final_generic` variant). Parked leads wait for POOL managers only — they are drained newest-first by a pool manager's priority batch build (`assign_priority_batch`, gated by the manager's pool flags — gate a), and the normal `assign_batch` step excludes fresh ad leads entirely (migration 016 — gate b). A non-pool manager can never receive a fresh ad lead.

## Create / refresh writes

`create_ad_contact_on_conn`: INSERT with `status` = `'assigned'`/`'new'` by seat presence, `source`, `has_uz_phone`; then `replace_primary_phone_on_conn` → `call_bot.replace_contact_phones($1, jsonb)` (single primary, `country_code='UZ'`). `refresh_ad_contact_on_conn`: same status/seat logic plus full re-call reset — `ad_first_called_at`, `disposition`, `disposition_at`, `disposition_by`, `last_call_status` → NULL, `noanswer_streak` → 0. Dedup lookup `find_live_contact_by_phone_on_conn` is LEFT JOIN managers (must find `assigned_to=NULL` rows), newest contact wins (`ORDER BY c.id DESC`).

## Trash dedup (E4)

A manager / Потенциальные archive moves a contact to `contacts_trash` (deleted from `contacts`), so the live lookup misses it. The core additionally checks `contact_phones_trash` by phone (index `idx_contact_phones_trash_phone`, migration 011; the FK points at the surrogate `trash_id`, migration 012; newest trashing wins) → trash + `has_ad` → new lead; trash + no `has_ad` → `skipped` (a declined applicant's plain message must not reopen calls). Gated by `has_ad`, so Telegram (always True) is unchanged. Archive reason needs no carry-over — the обзвон card shows it by phone (`ai/surfaces/qa-assistant/call/skills/call-calling/SKILL.md` §archive note).

## Dialability — `has_uz_phone` (Phase B)

The form only accepts a valid Uzbek mobile OR landline (`parse_uz_phone` filters on country code 998 only, not number type), so a Telegram ad lead is always dialable; it still routes through the shared primitive (`dialable = has_uz_number([phone])` → `create_ad_contact_on_conn(has_uz_phone=dialable)`). Same model as add-contact + the обзвон queue filter (`docs/system/apps/call/contact-phones.md`). `assign_priority_batch` carries the `has_uz_phone = true` gate (migration 013).

## Channel descriptor + DI (E2)

`Channel(source, pool_flag_column, icon)` is a CALL-SITE arg of `submit` (not a DI singleton) so one `IntakeService` serves every channel. Telegram = `Channel(TELEGRAM_AD, "receives_ad_leads", TELEGRAM_ICON)` — `TELEGRAM_AD = "telegram_ad"` from `libs/common/ad_sources.py` (`AD_SOURCES` / `is_ad_source` is the ONLY "is this an ad lead?" check), `icon` is the plain-unicode `📣` badge (the premium custom-emoji ids were deleted). `IntakeService` + `AdIntakeRepo` are provided ONCE from `libs/providers/ad_intake.py` (`AdIntakeProvider`, APP scope, registered in `get_libs_providers()`); `ad_telegram` supplies only `RedisAdSession`. This lets W2's `ad_whatsapp` inject the same `IntakeService` without a Dishka duplicate-provider error.

## Logging

`IntakeService.submit` emits (INFO, untruncated): `intake_submit_started` (channel_source, has_ad, dialable), then one decision event — `ad_lead_reapplied_assigned` / `ad_lead_duplicate_resurfaced` / `ad_lead_archived_resurfaced` / `ad_lead_trash_resurfaced` / `ad_lead_skipped_no_signal` — plus `ad_lead_created` + `round_robin_assigned` on create, `ad_lead_refreshed` (repo) on refresh, `ad_lead_parked` (single reason `no_active_receiver`; the first park per hour logs at ERROR so the empty-pool config anomaly reaches the error topic, further parks within the hour log at INFO — no topic flood during a deliberate all-managers-off period) when the pool is empty, then `intake_submit_completed` (kind, contact_id). The Telegram adapter logs `ad_lead_started` (/start), `ad_lead_age_invalid` / `ad_lead_age_captured` / `ad_lead_rejected_age`, `ad_lead_edit_cancelled`, `ad_lead_cancelled`, `ad_anchor_lost_recovered`, `ad_lead_submit_failed`, `ad_lead_submitted`; the text-step engine logs `flow_step_input` per input.

## W2 (WhatsApp) — designed, NOT shipped

Foreign numbers are excluded from обзвон by `has_uz_phone=false` (migration 013), NOT a `parked` status. WhatsApp intake (W2, designed only) will write phones through the SAME `has_uz_phone` path and add: a migration for the per-channel pool columns (`receives_whatsapp_ad_leads`/`receives_telegram_ad_leads` — number assigned when W2 executes), the WhatsApp source in `AD_SOURCES`, the WhatsApp `Channel`, the webhook, and ONE new entry in the `POOL_FLAG_SOURCES` registry (`libs/ad_intake/pool_flags.py`) — the `_POOL_FLAG_COLUMNS` whitelist AND the batch priority gate (`ManagerRepository.get_ad_pool_sources`) both derive from it, so intake and batch build cannot drift apart. Until then `POOL_FLAG_SOURCES = {"receives_ad_leads": {"telegram_ad"}}`.

## Cross-links

`ai/surfaces/qa-assistant/ad_telegram/skills/ad_telegram-ad-intake/SKILL.md` (applicant view), `ai/surfaces/qa-assistant/call/skills/call-batch-list/SKILL.md` (📣 badge + top placement), `ai/surfaces/qa-assistant/call/skills/call-calling/SKILL.md` (archive note on the card), `docs/system/apps/call/contact-phones.md` (dialability + queue filter), `docs/system/apps/call/batch-distribution.md` (`assign_priority_batch`). Umbrella: `docs/development/plans/2026-05-31-ad-whatsapp-intake-design.md`.
