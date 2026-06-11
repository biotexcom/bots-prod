# Design — ad leads pool-only assignment (no overflow to non-pool managers)

Date: 2026-06-10. Status: designed, owner-approved (decisions locked in chat with Ruslan).
Phase name: `ad-leads-pool-only`. Project: ad_telegram / libs/ad_intake (+ small call_bot touch).

> **MERGED PHASE (owner, 2026-06-10):** planned and executed TOGETHER with
> doctor-reschedule (`docs/plans/2026-06-10-doctor-reschedule-design.md`) as ONE
> combined phase `ad4-doctor-reschedule` — one plan file
> `docs/plans/2026-06-10-ad4-doctor-reschedule.md` covers both (AD4 task groups
> FIRST, doctor-reschedule second; the two parts share no code, so task groups
> stay independent). Both design docs remain in force as written.

## 0. TL;DR for a fresh session

Today an ad lead is assigned at intake ONLY to a pool manager (`receives_ad_leads=true`) **with a free batch slot** (<10 `assigned`). If all pool managers are at the 10-cap, the lead **overflows to ANY active manager** (pool B fallback), and only if literally everyone is full it is parked. The owner has ruled this wrong. New rule: **an ad lead is ALWAYS assigned to a pool manager at the moment of intake, ignoring the cap entirely.** The pool-B fallback is deleted. The lead waits "in the manager's pocket" and arrives at the top of her NEXT «Новый список» with the channel badge (📣 Telegram, later 💬 WhatsApp). Parking remains only for one edge: no active pool manager exists at all.

## 1. Why (prod incident, 2026-06-07/08 — fully evidenced)

- Ads run since 2026-06-03; 24 telegram_ad leads total. 21 of them went to the pool managers (Aynura 832151611, Zaynab 8778530878) as intended.
- Over the weekend 7–8 June BOTH pool managers sat at exactly 10/10 `assigned` (proved by DB reconstruction: `assigned_at <= T AND (disposition_at IS NULL OR disposition_at > T)` returned 10 for both at all three intake moments; direct `round_robin_assigned` log lines recovered from **journald** — prod logs live in `journalctl -t bots-api`, NOT `docker logs`).
- The pool-B fallback fired three times, round-robin over non-pool managers: Nigina(8412)→Sabina, Durdona(8413)→Nigora, Gavhar(24044)→Sevinch.
- Worse: the receiving managers NEVER SAW the leads — intake writes `assigned_to` to the DB but does not touch the manager's already-rendered Redis batch; a fresh ad lead only surfaces on the next «Новый список». The two leads sat uncalled 2–3 days.
- Manual remediation already applied on prod 2026-06-10 (do NOT redo): Gavhar+Durdona reassigned to Aynura (DB + Redis batch prepend + `batch_ad_fresh`); Sevinch+Nigora deactivated (`is_active=false`), their contacts released, their Redis keys deleted. Active managers now: Aynura, Zaynab (pool), Sabina (non-pool).

## 2. Owner-locked decisions (the new rule)

1. **Always assign at intake, pool-only.** An incoming ad lead is assigned immediately to one of the channel's pool managers (least-recently-assigned for that source, `pick_least_recently_assigned` — unchanged), **regardless of how many `assigned` contacts she has**. The 10-cap stops gating intake completely.
2. **Pool-B fallback deleted.** A non-pool manager must NEVER receive an ad lead — not at intake, not via parked-lead pickup.
3. **Parking only when the pool is empty.** If no ACTIVE manager carries the channel's pool flag, the lead is parked (`status='new'`, `assigned_to=NULL`) and waits. It must be picked up ONLY by a pool manager's batch build (see decision 5).
4. **Every built list is exactly 10, ad leads first.** «Новый список» already guarantees this (release all → `assign_priority_batch` grabs fresh ad leads newest-first → top up with normals to `BATCH_SIZE`). The resume path (`resume_batch`, runs when the Redis batch is absent, e.g. after Redis loss) currently can render MORE than 10 when the manager holds >10 `assigned` (possible under the new no-cap rule) — it must trim the rendered list to `BATCH_SIZE` (fresh-ad first, then rest by id; overflow stays `assigned` to her, just not rendered, and reshuffles on the next «Новый список»).
5. **Fresh ad leads flow ONLY through the priority step — gated at BOTH ends** (owner-confirmed 2026-06-10: with zero active pool managers, parked ad leads WAIT — they never leak to non-pool managers; the first manager to (re)gain the flag drains them). (a) Python gate: `build_priority_batch` today calls `assign_priority_batch` for EVERY manager building a batch — the priority step must run only for managers who carry an ad-pool flag, and only for the sources their flag covers. This also keeps the 🔄 release→re-grab cycle working: when a pool manager presses «Новый список», her own pinned ad leads are momentarily released and immediately re-grabbed by HER priority step. (b) SQL gate (**migration 016**, closes the leak the Python gate alone misses): the NORMAL `assign_batch` step today picks any `status='new'` row with no source check — a parked / deactivation-released FRESH ad lead would eventually enter a non-pool manager's list when her keyset cursor sweeps past it. `assign_batch` must EXCLUDE fresh ad leads (`NOT (source = ANY(ad_sources) AND ad_first_called_at IS NULL)`) so the priority step is their only path out. The same exclusion automatically protects `resume_batch`'s top-up (it calls `assign_batch`).
6. **Already-called ad leads are general-rotation — intentionally.** Once `ad_first_called_at` is set (first call done, badge gone), the lead recycles by the normal disposition timers like any contact and MAY be re-called by any manager. The pool-only rule covers FRESH (never-called) ad leads only.
7. **The duplicate re-application path follows the same rule.** `submit`'s refresh branch (`_OBZVON_STAGE` re-application → `refresh_ad_contact_on_conn`) uses the same `_pick_seat`, so a resurfaced заявка also pins pool-only, cap-ignored.
8. **Instant visibility is OUT of scope here.** The "lead is invisible until 🔄" gap stays as-is for assigned leads (owner explicitly accepted: "они придут с новым батчем"). No live-batch insertion, no notification in this phase.
9. **Girl-facing submit-error text reworded (owner-approved 2026-06-10).** `AdIntakeTemplates.submit_failed` currently says RU «Что-то пошло не так, попробуйте позже. Менеджер уведомлён 🙏» — "попробуйте позже" gives no action and "менеджер уведомлён" is untrue (no manager is notified; the error goes to the owner's error topic). New text names the exact button that stays on the screen (`_summary_kb` is kept on error): RU «Заявка не отправилась 😔\nНажмите «✅ Отправить» ещё раз.» / UZ «Ariza yuborilmadi 😔\n«✅ Yuborish» tugmasini yana bir marta bosing.» Update `tests/ad_telegram/features/intake/test_flow.py::test_submit_failure_replies_and_logs_no_silent_failure` (asserts the old RU substring) in the same task. NOTE: a draft of this edit was accidentally swept into commit 4981b4a1 by a concurrent session and reverted in 230fdca5 — implement fresh from this spec.

## 3. Current behaviour (code map, verified 2026-06-10)

- `libs/ad_intake/service.py` — `IntakeService.submit` (one transaction, `pg_advisory_xact_lock` serializes); `_pick_seat` = two-tier: pool A (`get_ad_receiver_seats_on_conn(pool_flag_column=channel.pool_flag_column)`) filtered by `_under_cap` (`assigned_count < BATCH_SIZE`), else pool B (`get_active_seats_on_conn` = ALL active managers) filtered the same, else `(None, had_active)` → parked + `ad_lead_parked` (reason `all_full` | `no_active_trainee`).
- `libs/ad_intake/repo.py` — `_seats` query: per-manager `last_at` (max `assigned_at` for the source — recency for round-robin) + `assigned_count` (count `status='assigned'`); `pool_flag_column` whitelist `_POOL_FLAG_COLUMNS`.
- `libs/ad_intake/round_robin.py` — `pick_least_recently_assigned` (NULLS first, oldest `last_at`, tie-break lowest telegram_id). Unchanged by this phase.
- `call_bot/services/batch_service.py` — `build_priority_batch` (step 1 `assign_priority_batch(tg, BATCH_SIZE)` for ANY tg, step 2 `assign_batch` fill); `resume_batch` (floats fresh-ad, tops up, NO trim — can exceed 10); `release_and_get_batch` («Новый список»).
- `db/migrations/call_bot/010+013` — `assign_priority_batch(p_telegram_id, p_count, p_sources)`: fresh ad (`ad_first_called_at IS NULL`), `assigned_to IS NULL`, `has_uz_phone`, recycle-eligible, `ORDER BY id DESC`, `FOR UPDATE SKIP LOCKED`. This function is unchanged; `assign_batch` (latest definition in 013) gains the fresh-ad exclusion via NEW migration 016 (decision 5b).
- Badge: `libs/common/channel_icons.py` — `TELEGRAM_ICON="📣"`, `WHATSAPP_ICON="💬"`; fresh ad lead's list button shows the icon instead of its number (`render_batch.py`), badge clears once `ad_first_called_at` is set.
- Cap constant: `BATCH_SIZE=10` in `libs/common/constants.py`.

## 4. New behaviour (target)

`_pick_seat(conn, channel)` becomes single-tier: fetch the channel's pool seats (active + flag), pick least-recently-assigned among ALL of them (no `_under_cap`), return it. Empty pool → `None` → park with the single reason `no_active_receiver` (the `all_full` reason dies; `had_active` plumbing simplifies or disappears). `ManagerSeat.assigned_count` loses its gating job — keep only if still useful for logs, else drop the field and the `load` join in `_seats`.

`build_priority_batch` gains a guard: the priority step (`assign_priority_batch`) runs only when the building manager carries an ad-pool flag, with `p_sources` limited to the channels her flags cover (today: `receives_ad_leads` → `{telegram_ad}`; W2 adds the WhatsApp column → its source). Needs a narrow reader (e.g. `AdPoolFlagsReader` Protocol in `libs/repositories/protocols.py`, implemented by the existing manager repo, injected into `BatchService`) — follow the Service-with-narrow-Protocols pattern (DI rule 14). **The flag-column→source mapping LIVES IN `libs/ad_intake`** (one registry next to `Channel`, derived from the same per-channel knobs) — NOT in call_bot — so W2 adds WhatsApp in exactly one place and no project duplicates the mapping (monorepo DRY rule). Non-pool managers: step 1 skipped entirely, their build = `assign_batch` only.

`resume_batch`: after `ordered = fresh_ad + rest` (+ top-up only when `len(ordered) < BATCH_SIZE`), render at most `BATCH_SIZE` items: `ordered[:BATCH_SIZE]`. Cursor logic unchanged (max id of the NORMAL portion that is rendered).

Invariants after the change:
- While the pool is non-empty, an ad lead is `assigned_to` a pool manager from the second it arrives; nobody else can grab it (`assign_priority_batch` requires `assigned_to IS NULL`). With an empty pool it parks (invariant 4).
- A non-pool manager can never hold a fresh ad lead (neither intake nor pickup): enforceable as a drift-lock/E2E assertion.
- Any rendered list ≤ 10 buttons, fresh-ad first with channel icon.
- Parked leads exist only while the pool is empty; first pool manager's build drains them newest-first.

## 5. Files affected (File Map)

- `libs/ad_intake/service.py` — `_pick_seat` single-tier, `_under_cap` deleted, `_log_parked` reason simplification.
- `libs/ad_intake/repo.py` — possibly drop `assigned_count`/`load` join; pool query keeps flag+`is_active`.
- `libs/ad_intake/models.py` — `ManagerSeat` shape if `assigned_count` dropped.
- `libs/repositories/protocols.py` + manager repo — new narrow `AdPoolFlagsReader` (or extend existing manager reader) for the priority-step gate.
- `call_bot/services/batch_service.py` — priority-step gate; `resume_batch` trim; provider wiring in `call_bot/providers/`.
- Tests: `tests/libs/ad_intake/` (two-tier → single-tier rewrite, parked reasons), `tests/call_bot/services/` (batch build gate, resume trim), E2E `tests/call_bot/.../test_ad_priority_badge_e2e.py` neighbourhood + a new "non-pool manager never receives ad lead" scenario.
- Specs: `docs/call/system/batch-distribution.md` (rewrite §"Hard cap of 10 + ad-intake assignment + parking" — drafted below). Verify `docs/call/batch-list.md` + `docs/call/system/batch-list.md` for stale cap/parking mentions (Plan step duty).
- `db/migrations/call_bot/016_assign_batch_excludes_fresh_ads.sql` — redefine `assign_batch` with the fresh-ad exclusion (decision 5b). Backwards-read safe (predicate-only change); never edit applied 013, ship a new file (DB rule 18). Ad source list: pass as a parameter from Python (`AD_SOURCES` stays single-source in `libs/common/ad_sources.py`) OR hardcode in SQL — Plan decides; parameter preferred (no drift).
- `ad_telegram/features/intake/templates.py::submit_failed` + `tests/ad_telegram/features/intake/test_flow.py` + templates UZ-branch test — decision 9 (girl-facing error text).

## 6. Edge cases / pre-mortem

- **Two concurrent webhooks** — advisory lock already serializes; round-robin recency (`max(assigned_at)`) updates inside the same transaction → correct alternation. Unchanged.
- **Pool manager deactivated while holding pinned ad leads** — covered by the existing manual deactivation recipe (release `assigned` → `new`); a released fresh ad lead is then parked-equivalent (`assigned_to IS NULL`) and waits for a pool manager build. Acceptable; note in system spec.
- **Both pool managers at 10 + ads pile up** — by design now: leads pin to managers round-robin and queue in their pockets. Volume is ~3/day vs 2 managers; no cap on the pocket is the owner's explicit choice.
- **`resume_batch` with >10 assigned** — trimmed render; overflow reshuffles on next «Новый список» (release all → exactly 10 rebuilt, ads first).
- **Parked legacy leads** (created before this phase, or while pool empty) — drained by the first pool manager's build; non-pool managers stop picking them up the moment this ships — via BOTH gates: priority step skipped (5a) AND normal step excludes fresh ads (5b). Behaviour change worth a line in the deploy notes.
- **Two pool managers press «Новый список» simultaneously** — manager A's release momentarily un-pins her fresh ads; manager B's concurrent priority step may grab them (`SKIP LOCKED`, ms-window). The lead stays inside the pool either way — acceptable, no extra locking.
- **Girl-facing reply on park (owner asked, verified 2026-06-10)** — already handled, UNCHANGED by this phase: `ad_telegram/features/intake/handlers.py::on_submit` picks the reply by `IntakeOutcome.manager_pseudonym` — seat found → `final_named` (thanks + manager name + working hours), parked (`None`) → `final_generic` (same thanks, no name, "a manager will contact you during working hours"); the girl cannot tell the difference. Under the new rule `final_named` fires whenever ≥1 pool manager is active; `final_generic` remains exactly for the empty-pool park. Templates: `ad_telegram/features/intake/templates.py`.
- **W2 WhatsApp (scoped, not built)** — inherits automatically: `Channel.pool_flag_column` already parameterises the pool; the priority-gate must map flag→sources per channel so a WhatsApp-only pool manager prioritises only WhatsApp leads. The W2 / W3 / umbrella WhatsApp designs were SYNCED to this rule on 2026-06-10 (commit e53ba5be: park-not-fallback, plain-unicode badge, foreign leads unassigned, "AD4 before W2") — no further W2 doc work needed in this phase.
- **Seats query perf** — unchanged or cheaper (one join less if `assigned_count` dropped).

## 7. Drafted spec changes (finalized as Execute's FINAL task)

**`docs/call/system/batch-distribution.md`** — replace §"Hard cap of 10 + ad-intake assignment + parking" with §"Ad-intake assignment — pool-only, no cap":
- Intake assigns every ad lead to an ACTIVE pool manager of the lead's channel (flag column per channel; telegram = `receives_ad_leads`), least-recently-assigned by that source's `max(assigned_at)`, **ignoring batch load**. The 10-cap applies to batch BUILDS (`assign_batch` / `assign_priority_batch` / `resume_batch` trim), never to intake.
- Pool empty (no active flagged manager) → park (`status='new'`, `assigned_to=NULL`) + `ad_lead_parked` (reason `no_active_receiver`); parked leads are drained newest-first ONLY by pool managers' builds (priority step gated by flag).
- «Новый список» of a pool manager: release all → priority step re-grabs her fresh ad leads (+ any parked) newest-first → normals top up to exactly 10.
- `resume_batch` renders at most 10 (fresh-ad first); overflow stays `assigned`, invisible until the next build.
- Advisory-lock atomicity note stays as-is.

**Manager twin** — distribution stays engine-only (NO manager twin file, explicit existing rule in that spec). The manager-visible promise lives in `batch-list` pair and is unchanged: list is up to 10, fresh ad leads first with 📣/💬 instead of a number. Plan step: grep both batch-list specs for "cap"/"parked"/overflow wording and align if stale.

## 8. Out of scope (explicitly)

- Instant insertion of an assigned ad lead into the manager's live rendered list / push notification (owner accepted next-list delivery; candidate for a later phase).
- W2/W3 WhatsApp intake itself.
- Any UI for managing pool flags (stays owner-managed in DB).
- Backfill/data fixes — already done by hand on prod 2026-06-10.

## 9. Logging (per `.claude/rules/logging.md`)

- `round_robin_assigned` keeps `contact_id` + `manager_id` (unchanged name — dashboards).
- `ad_lead_parked` reason becomes `no_active_receiver` only.
- New event when the priority step is SKIPPED for a non-pool manager is unnecessary noise — the gate is structural; the build already logs `batch_delivered`.
- Flow `*_started`/`*_completed` pairs already exist (`intake_submit_*`) — preserved.
