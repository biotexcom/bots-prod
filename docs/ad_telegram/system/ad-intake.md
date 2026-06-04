# System — ad-intake (public Telegram lead form)

Technical twin of `docs/ad_telegram/ad-intake.md`. The dedup/round-robin engine now lives in the SHARED `libs/ad_intake/` core (W1, 2026-05-31); `ad_telegram/` is a thin adapter. Cross-project rule: `ad_telegram` and `libs/ad_intake` import only `libs/`.

## Screens ↔ files

| Surface | File |
|---|---|
| Public router + handlers (welcome, 3 questions, confirm, submit) | `ad_telegram/features/intake/handlers.py` |
| Telegram channel descriptor | `ad_telegram/channel.py` (`TELEGRAM_CHANNEL`) |
| Form session (Redis anchors) | `ad_telegram/repositories/redis_ad_session.py` |
| Intake orchestration (dedup, round-robin, create/refresh/skip) | `libs/ad_intake/service.py` (`IntakeService.submit`) |
| Repo (find live / find trash / create / refresh / set-source / seats) | `libs/ad_intake/repo.py` |
| Repo Protocol (consumed boundary) | `libs/ad_intake/protocols.py` (`AdIntakeRepo`) |
| Value objects | `libs/ad_intake/models.py` |
| Round-robin strategy | `libs/ad_intake/round_robin.py` |
| Channel descriptor | `libs/ad_intake/channel.py` |
| DI (provided ONCE) | `libs/providers/ad_intake.py` (`AdIntakeProvider`) via `get_libs_providers()` |

## Shared intake core (`libs/ad_intake`)

Channel-agnostic. A `Channel(source, pool_flag_column, icon_emoji_id)` is a CALL-SITE arg (not a DI singleton) so one `IntakeService` serves every channel. Telegram = `Channel("telegram_ad", "receives_ad_leads", TELEGRAM_EMOJI_ID)`. (WhatsApp's channel + the `receives_whatsapp_ad_leads`/`receives_telegram_ad_leads` columns arrive in W2's migration 014; W1 ships no migration and uses the existing `receives_ad_leads`.)

## Submit flow — `IntakeService.submit(channel, telegram_id?, name?, age?, phone_e164, has_ad)`

`phone = normalize_phone(phone_e164)` (digits, no `+`); `dialable = has_uz_number([phone])`. One transaction; `has_ad` is the raise signal:

| Phone state | `has_ad=True` | `has_ad=False` |
|---|---|---|
| In work (`hot`/`warm`/`in_program`) | set source only → `already_assigned` | set source only → `already_assigned` |
| Obzvon stage (`new`/`assigned`/`called`/`blocked`) | refresh (rise to top) → `refreshed` | no-op → `skipped` |
| Archived (live row) | new lead → `created` | no-op → `skipped` |
| Trashed (in `contacts_trash`, by phone) | new lead → `created` | no-op → `skipped` |
| New phone (no live + no trash) | create → `created` | create → `created` |

Telegram always passes `has_ad=True`, so the `skipped` column is unreachable from the form — behaviour identical to pre-W1. The `skipped` no-op + trash branches exist for W2 (WhatsApp plain chat / re-click).

## Round-robin — per-pool, per-source

`_pick_seat`: pool A = active managers with `channel.pool_flag_column` true; fallback pool B = all active managers. Recency (`last_assigned_at`) is measured over `source = channel.source` ONLY, so Telegram and WhatsApp queues do not skew each other. `pool_flag_column` is whitelist-validated (`_POOL_FLAG_COLUMNS`) before it reaches the SQL — no raw interpolation (security.md §5).

## Trash dedup (E4)

A manager / Потенциальные archive moves a contact to `contacts_trash` (deleted from `contacts`), so the live lookup misses it. The core additionally checks `contact_phones_trash` by phone (index `idx_contact_phones_trash_phone`, migration 011; the FK now points at the surrogate `trash_id`, migration 012) → trash + `has_ad` → new lead; trash + no `has_ad` → `skipped` (a declined applicant's plain message must not reopen calls). Gated by `has_ad`, so Telegram (always True) is unchanged. Archive reason needs no carry-over — the обзвон card shows it by phone.

## Dialability — `has_uz_phone` (Phase B)

The form only accepts a valid Uzbek mobile OR landline (`parse_uz_phone` filters on country code 998 only, not number type), so a Telegram ad lead is always dialable; it still routes through the shared primitive (`dialable = has_uz_number([phone])` → `create_ad_contact_on_conn(has_uz_phone=dialable)`). Same model as add-contact + the обзвон queue filter (`docs/call/system/contact-phones.md`). `assign_priority_batch` carries the `has_uz_phone = true` gate (migration 013).

## DI (E2)

`IntakeService` + `AdIntakeRepo` are provided ONCE from `libs/providers/ad_intake.py` (`AdIntakeProvider`, registered in `get_libs_providers()`); `ad_telegram` supplies only `RedisAdSession` (`AdSessionProvider`). This lets W2's `ad_whatsapp` inject the same `IntakeService` without a Dishka duplicate-provider error.

## Logging

`IntakeService.submit` emits (INFO, untruncated): `intake_submit_started` (channel_source, has_ad, dialable), then one decision event — `ad_lead_reapplied_assigned` / `ad_lead_duplicate_resurfaced` / `ad_lead_archived_resurfaced` / `ad_lead_trash_resurfaced` / `ad_lead_skipped_no_signal` — plus `ad_lead_created` + `round_robin_assigned` (repo) on create, then `intake_submit_completed` (kind, contact_id). The Telegram adapter additionally logs `ad_lead_started` / `ad_lead_submitted` (handlers).

## W2 (WhatsApp) — `parked` status DROPPED

Foreign numbers are excluded from обзвон by `has_uz_phone=false` (migration 013), NOT a `parked` status. WhatsApp intake (W2) writes phones through the SAME `has_uz_phone` path. W2 adds: migration 014 (pool columns), the WhatsApp source in `AD_SOURCES`, the WhatsApp `Channel`, the webhook, and a `receives_whatsapp_ad_leads` whitelist entry in `_POOL_FLAG_COLUMNS`.

## Cross-links

`docs/ad_telegram/ad-intake.md` (manager view), `docs/call/system/contact-phones.md` (dialability + queue filter), `docs/call/system/batch-distribution.md` (`assign_priority_batch`). Umbrella: `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`.
