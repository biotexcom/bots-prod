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

`assign_batch(p_telegram_id, count, after_id)`:
1. Selects free contacts: `has_uz_phone = true` (Phase B dialability gate, migration 013 — a foreign-only contact is never handed out) AND (`status='new'` OR matured-by-timer (lazy return): `no_answer/busy/phone_off/unavailable` + 3 days; `not_talked/no_audio` + 1 day; `blocked` + 30 days; OR `status IN ('hot','warm') AND assigned_to IS NULL AND available_from` matured). There is NO `archived` branch (the 60-day recycle was removed in migration 005, and migration 015 removed the streak path that ever set `archived`); any legacy `archived` row returns through its `no_answer/busy/...`+3-day `disposition`, since the predicate has no status check.
2. Atomically sets `status='assigned'`, `assigned_to=p_telegram_id`, and (Phase 77a) resets `disposition=NULL`, `disposition_at=NULL`, `disposition_by=NULL`, `noanswer_streak=0`, `last_call_status=NULL`.
3. Wraps around with `after_id=0` if nothing follows the cursor.
4. `last_contact_id` saved in Redis as the next-batch cursor.

A brand-new trainee: `calc_start_position()` splits the base by the number of active trainees to pick a start id. (`assign_priority_batch` is the ad-priority variant — migration 013 adds the SAME `has_uz_phone = true` gate there, so a foreign ad/WhatsApp lead never surfaces either. See `system/contact-phones.md` for the dialability model.)

## /start orchestration

`cmd_start` (`handlers/start.py`): drain legacy anchor → batch-delete tracked ids (≤100/call) → `clear_cleanup_msg_ids` → clear `current_contact_id` + `adding_contact` → **re-render-or-build** (no `reconcile`, no `clear_batch`): a **present** Redis `batch` (incl. empty `[]`) is re-rendered from Redis only (no DB); an **absent** batch triggers `load_batch` (`resume_batch` for returning, `calc_start_position` + `get_batch` for new) → `persist_batch_result` → install anchor + main. Full flow in `system/batch-list.md`. `reconcile` / `mark_called_batch`-on-/start is **removed** — webhook results and the synchronous итог mirror keep Redis authoritative; the stable batch never drops a called-without-итог contact.

NOTE: the start.py module docstring still calls this step `reset_keep_cursor`; the live method is `clear_batch` (the cursor lives in `last_contact_id`, which `clear_batch` does not touch). The old name is a stale docstring.

## «Новый список» — the merged next_batch handler

The single always-visible `🔄 Новый список` button (`next_batch` action) dispatches in `handle_next_batch` on the Redis batch state (full branch table + flow events in `system/batch-list.md`): unprocessed → `must_process_all_first()` toast (no mutation); all-done → `release_and_get_batch` (`release_assigned()` sets all `assigned → new`, then `get_batch()` for the next 10 after the cursor) + `call_state.reset`; empty → `load_batch` (→ `batch_empty()` toast if exhausted). The release path differs from `/start`, which keeps `assigned`.

## Hard cap of 10 + ad-intake assignment + parking

The call-list holds **at most 10** `status='assigned'` contacts per trainee — enforced at ad-lead assignment, not by trimming the rendered list. `BATCH_SIZE` (the cap) lives in `libs/common/constants.py` (single source; `call_bot.common.constants` re-exports it) so `libs/ad_intake` can use it without importing a feature project (monorepo boundary).

- **Seat load.** `AdIntakeRepository._seats` reports each manager's current `count(*) WHERE status='assigned'` as `ManagerSeat.assigned_count`. A processed contact becomes `called`/trash → no longer `assigned` → frees a slot, so the cap counts visible (unprocessed) list slots.
- **Under-cap filter.** `IntakeService._pick_seat` keeps round-robin order unchanged but drops any seat at `assigned_count >= BATCH_SIZE` (`_under_cap`) from both the ad-receiver pool and the active fallback pool. It returns `tuple[ManagerSeat | None, had_active]`.
- **Parking.** When no under-cap seat exists (`seat is None`), `create_ad_contact_on_conn` / `refresh_ad_contact_on_conn` write `status='new'`, `assigned_to=NULL`, `assigned_at=NULL` (a `CASE WHEN $assigned_to IS NULL` in the INSERT/UPDATE). Parked leads are auto-recycled: `assign_priority_batch` (migration 010) selects ad-source rows `WHERE ... assigned_to IS NULL AND status='new'`, so a parked lead flows into the next batch build. This same change fixes the latent "no active trainee" orphan (formerly `assigned`/NULL, picked up by nothing).
- **Atomicity.** `lock_ad_assignment_on_conn` takes `pg_advisory_xact_lock(AD_ASSIGN_ADVISORY_LOCK_KEY)` (key in `libs/common/constants.py`) as the first statement of the `submit` transaction, so two concurrent webhooks at 9/10 serialize: the loser re-reads a count of 10 after the winner commits → parked. The cap can never be exceeded. No new migration / index (the existing `assigned_to` index covers the count subquery).

Once assignment can no longer create an 11th `assigned` row, every batch build path (`build_priority_batch`, `resume_batch`) already caps at `BATCH_SIZE`, so the rendered list can never exceed 10 — no defensive trim is added. Legacy stuck 11+ trainees (pre-cap prod data) are cleaned manually, not in code.

## contacts columns (distribution-relevant)

`status text`, `assigned_to bigint`, `assigned_at timestamptz`, `last_call_status text`, `last_call_cause integer`, `disposition text`, `disposition_at timestamptz`, `disposition_by bigint`, `noanswer_streak integer`. Full schema → `system/db-schema.md`. Business rules after a call → `system/disposition.md`.
