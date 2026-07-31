# System — batch-distribution (the engine)

Engine-only — the manager never sees distribution on screen, so there is NO manager twin. Source of truth: `call_bot/` code + `db/migrations/call_bot/`.

When several trainees work at once, each gets her own contacts with no overlap. Atomicity is via `FOR UPDATE SKIP LOCKED` inside the `assign_batch` RPC.

## Contact lifecycle (status)

| Status | Meaning | Handed to others? |
|---|---|---|
| `new` | free in the pool | yes |
| `assigned` | handed to a trainee, shown in her list | no |
| `called` | called, awaiting disposition | no |
| `warm` | pinned (thinking) | no |
| `hot` | pinned (wants program / manually added) | no |
| `blocked` | operator-blocked, 30-day wait | no |
| `archived` | **legacy only** — no longer produced (migration 015 removed the streak-5 auto-archive). Any pre-existing rows are not excluded from recall. | yes (~3 days) |
| `in_program` | terminal, manager moved her | no |

Transitions: `new → assigned` (`assign_batch`); `assigned → called/warm/hot/blocked` (disposition write — webhook results no longer flip DB status on their own); `called → DELETE→contacts_trash` (trash dispositions); `assigned` stays `assigned` on `/start` (which only re-renders the stable Redis batch — no DB touch, `reconcile` removed, see `system/batch-list.md`); `assigned → new` on «Новый список» (`release_and_get_batch`); `warm/hot/blocked → assigned` via lazy timer return inside `assign_batch`. The calling flow no longer transitions to `archived` (migration 015 removed the streak path); any legacy `archived → assigned` happens only via the missed-call `disposition`+3-day branch (no status branch), not a status-based timer.

**Do NOT transition to `called`:** NOMONEY, BUSYOUT, SIP_NOT_FOUND, SIP_BUSY, API_DOWN (system errors → stay `assigned`). **WRONG_PHONE** → deleted to `contacts_trash` with reason `dead_number`.

## assign_batch RPC (`db/migrations/call_bot`)

`assign_batch(p_telegram_id, count, after_id, p_ad_sources)`:
1. Selects free contacts: `has_uz_phone = true` (Phase B dialability gate, migration 013 — a foreign-only contact is never handed out) AND NOT a FRESH ad lead (`NOT (coalesce(source = ANY(p_ad_sources), false) AND ad_first_called_at IS NULL)` — AD4 gate (b), migration 016; the `coalesce` keeps NULL-source ordinary rows eligible) AND (`status='new'` OR matured-by-timer (lazy return): `no_answer/busy/phone_off/unavailable` + 3 days; `not_talked/no_audio` + 1 day; `blocked` + 30 days; OR `status IN ('hot','warm') AND assigned_to IS NULL AND available_from` matured). There is NO `archived` branch (the 60-day recycle was removed in migration 005, and migration 015 removed the streak path that ever set `archived`); any legacy `archived` row returns through its `no_answer/busy/...`+3-day `disposition`, since the predicate has no status check. `p_ad_sources` is passed from Python (`AD_SOURCES` in `libs/common/ad_sources.py` — single registry, no SQL drift); its SQL `DEFAULT ARRAY['telegram_ad']` is rollback safety for an old image calling the 3-arg signature.
2. Atomically sets `status='assigned'`, `assigned_to=p_telegram_id`, and (Phase 77a) resets `disposition=NULL`, `disposition_at=NULL`, `disposition_by=NULL`, `noanswer_streak=0`, `last_call_status=NULL`.
3. Wraps around with `after_id=0` if nothing follows the cursor.
4. `last_contact_id` saved in Redis as the next-batch cursor.

A brand-new trainee: `calc_start_position()` splits the base by the number of active trainees to pick a start id. (`assign_priority_batch` is the ad-priority variant — migration 013 adds the SAME `has_uz_phone = true` gate there, so a foreign ad/WhatsApp lead never surfaces either. See `system/contact-phones.md` for the dialability model.)

## /start orchestration

`cmd_start` (`handlers/start.py`): drain legacy anchor → batch-delete tracked ids (≤100/call) → `clear_cleanup_msg_ids` → clear `current_contact_id` + `adding_contact` → **re-render-or-build** (no `reconcile`, no `clear_batch`): a **present** Redis `batch` (incl. empty `[]`) is re-rendered from Redis only (no DB); an **absent** batch triggers `load_batch` (`resume_batch` for returning, `calc_start_position` + `get_batch` for new) → `persist_batch_result` → install anchor + main. Full flow in `system/batch-list.md`. `reconcile` / `mark_called_batch`-on-/start is **removed** — webhook results and the synchronous outcome mirror keep Redis authoritative; the stable batch never drops a called-without-outcome contact.

NOTE: the start.py module docstring still calls this step `reset_keep_cursor`; the live method is `clear_batch` (the cursor lives in `last_contact_id`, which `clear_batch` does not touch). The old name is a stale docstring.

## The 🔄 New-list button — the merged next_batch handler

The single always-visible `🔄 Новый список` button (`next_batch` action) dispatches in `handle_next_batch` on the Redis batch state (full branch table + flow events in `system/batch-list.md`): unprocessed → `must_process_all_first()` toast (no mutation); all-done → `release_and_get_batch` (`release_assigned()` sets all `assigned → new`, then `get_batch()` for the next 10 after the cursor) + `call_state.reset`; empty → `load_batch` (→ `batch_empty()` toast if exhausted). The release path differs from `/start`, which keeps `assigned`.

## Ad-intake assignment — pool-only, no cap (AD4)

Intake assigns every ad lead to an ACTIVE pool manager of the lead's channel (flag column per channel; telegram = `receives_ad_leads`), least-recently-assigned by that source's `max(assigned_at)` (`pick_least_recently_assigned`: never-assigned first, tie-break lowest `telegram_id`), **ignoring batch load**. The 10-cap (`BATCH_SIZE` in `libs/common/constants.py`) applies to batch BUILDS (`assign_batch` / `assign_priority_batch` / `resume_batch` trim), never to intake. There is NO fallback to non-pool managers — a non-pool manager can never hold a fresh ad lead.

- **Single-tier pick.** `IntakeService._pick_seat` fetches the channel's pool (`is_active AND <pool_flag_column>`, whitelist from `POOL_FLAG_SOURCES` in `libs/ad_intake/pool_flags.py`) and returns the least-recently-assigned seat, or `None` on an empty pool. `ManagerSeat` carries no load count any more.
- **Parking — pool-empty only.** No ACTIVE flagged manager → `create_ad_contact_on_conn` / `refresh_ad_contact_on_conn` write `status='new'`, `assigned_to=NULL`, `assigned_at=NULL` + `ad_lead_parked` (single reason `no_active_receiver`; first park per hour at ERROR — the empty-pool config anomaly must reach the error topic — further parks within the hour at INFO, so a deliberate all-managers-off period does not flood the topic). Parked leads are drained newest-first ONLY by a pool manager's build: the priority step is gated by the flag (gate a), and `assign_batch` excludes fresh ad leads (gate b, migration 016).
- **«Новый список» of a pool manager** releases all her `assigned` → her own priority step immediately re-grabs her fresh ad leads (+ any parked) newest-first → normals top up to exactly 10. Her pinned pocket can exceed 10; the overflow reshuffles across consecutive builds.
- **`resume_batch` renders at most 10** (fresh-ad first); overflow stays `assigned` to her, invisible until the next build. Edge: >10 fresh ads pinned → no normal portion rendered → cursor 0 (wrap-around start on the next keyset fill).
- **Atomicity.** `lock_ad_assignment_on_conn` takes `pg_advisory_xact_lock(AD_ASSIGN_ADVISORY_LOCK_KEY)` (key in `libs/common/constants.py`) as the first statement of the `submit` transaction, so two concurrent webhooks serialize and round-robin recency (`max(assigned_at)` updated inside the same transaction) alternates correctly.

### Priority-step gate (gate a)

`BatchService.build_priority_batch` first asks `AdPoolSourcesReader.get_ad_pool_sources(tg)` (`ManagerRepository` — reads the manager's pool-flag columns, maps them via `POOL_FLAG_SOURCES`). Empty set (non-pool / inactive / unknown manager) → the priority step is SKIPPED entirely; otherwise `assign_priority_batch(tg, BATCH_SIZE, sources)` runs limited to the sources her flags cover. The normal `assign_batch` step excludes fresh ad leads on its own (gate b) — so fresh ad leads flow ONLY through the priority step, at BOTH ends.

## contacts columns (distribution-relevant)

`status text`, `assigned_to bigint`, `assigned_at timestamptz`, `last_call_status text`, `last_call_cause integer`, `disposition text`, `disposition_at timestamptz`, `disposition_by bigint`, `noanswer_streak integer`. Full schema → `system/db-schema.md`. Business rules after a call → `system/disposition.md`.
