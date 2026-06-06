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

## «Новый список» — release_and_get_batch

Shown only when all batch contacts are processed (server-guarded — see `system/batch-list.md`). `release_and_get_batch`: `release_assigned()` (all `assigned → new`) then `get_batch()` for the next 10 after the cursor. Differs from `/start`, which keeps `assigned`.

## contacts columns (distribution-relevant)

`status text`, `assigned_to bigint`, `assigned_at timestamptz`, `last_call_status text`, `last_call_cause integer`, `disposition text`, `disposition_at timestamptz`, `disposition_by bigint`, `noanswer_streak integer`. Full schema → `system/db-schema.md`. Business rules after a call → `system/disposition.md`.
