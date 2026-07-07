# Hand-off — Конвейер-1-fix-2 (visible UX: ladder + unified card + topics + DROP panel)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-2".
**Design:** `docs/development/plans/2026-07-06-conveyor-1-fix-design.md` — the SHARED
multi-phase design. fix-2 = §3 rows 10–13, detail §4.10–§4.13 + **§4.11а** (download-
failure closure, owner 2026-07-07). fix-1 (§3 rows 1–9) is DONE — its mechanics are the
substrate this UX rides on.

## Checklist
- [ ] Design · DONE (shared design, fix-2 sections authored) — commit `c96be667` + §4.11а `8603f17a`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The VISIBLE half of the live-acceptance fixes — everything the lab worker SEES, riding
on fix-1's mechanics (the flood-aware `GroupSender`, archive-first + journal-first intake,
recorded-file-never-parked, the queue journal + poller). Four deliverables (design §3):
- **Row 10 (#5) — [📂 Mavzu] button** (§4.10): two states — 🟢 green URL button straight
  into the live topic / 🔵 blue callback that (re)creates + repaints to 🟢 + toast; the
  transient «топик готов» post is deleted; the 24h sweep repaints 🟢→🔵; flood → «try in Ns».
- **Row 11 (#10 + #10.2a) — per-file reply ladder + ONE checklist card** (§4.11): ladder
  📥→⏳→👀→🧾→verdict (icons only, edited in place, reply ON the file); ONE checklist card =
  passport photo + caption checklist + buttons, IDENTICAL on the board and pinned in the
  girl's topic (one renderer; ✅/⬜ marks, [📋] toggle both places, green [📋] on collected;
  worst case measured **831/1024**); **NO dots animation anywhere in the group** — this is
  where **`HeaderAnimator` is DELETED** (`_ANIM_INTERVAL`, the lab `with_dots` group usage;
  the DM `claude_runner` animation STAYS — see fix-1 memory). **+ §4.11а download-failure
  closure** (see LOCKED below).
- **Row 12 (#8 reduced) — girl-topic titles + icons + 👶** (§4.12): title
  `⏳/✅/❌ Фамилия И.О. (Manager)` — **NO counter** (owner cancelled n/m — every rename posts
  a service message into the topic, so a per-file counter would spam); topic icon by program
  (🤰 / 👶); **👶 replaces 🥚 EVERYWHERE** (lists, reports, lab).
- **Row 13 (#3) — DROP `lab_partners.panel`** (§4.13): migration DROP + `LabConfig`/
  `LabPartner`/SELECT cleanup + ~14 test-fixture files.

## LOCKED decisions
- Every target behaviour = OWNER decision (acceptance 2026-07-06 + design session) —
  recorded per design §4.10–§4.13; never re-litigate.
- **§4.11а download-failure closure (owner 2026-07-07)** — the reorder fix-1 shipped leaves
  ONE owner-accepted edge: a download failure BEFORE the journal INSERT (attempt 0) does NOT
  park and the operator sees no reply. fix-2 closes it: **journal INSERT first-of-all**
  (before download) · **idempotent capture** (a probe, not attempt-0-gated) · **📥 posted
  BEFORE download** · **download-failure + dead-letter edit the ladder reply** · **stamina
  mini-retry on `get_file`/`download`**. This RESTRUCTURES `intake_file` — see «Owner —
  proposals» F1 below, which the same restructure should also resolve.
- Titles have NO counter; program icon 🤰/👶; 👶 replaces 🥚 everywhere.
- The checklist card is ONE renderer, IDENTICAL on board + pinned topic; board keyboard adds
  [📂 Mavzu], topic omits it (design §4.11).
- `lab-access-mcp` (§4.14) is a SEPARATE future phase (own Design with the owner) — NOT fix-2.

## SCOPE of next step (Plan)
Author the executable TDD plan (`docs/development/plans/2026-07-06-conveyor-1-fix-2-plan.md`)
for rows 10–13 + §4.11а. Close every fork at Design-level from the design doc; Plan asks the
owner NOTHING (per `feedback_plan_stage_no_questions`). Follow `dev-plan` gates. The plan
must sequence: (a) the ladder + unified card renderer (deletes `HeaderAnimator`), (b) the
§4.11а intake restructure (journal-first-of-all + idempotent capture + 📥-before-download +
stamina mini-retry), (c) Mavzu button, (d) title/icon/👶, (e) DROP panel migration + cleanup.

## READ-FIRST
1. The DESIGN §4.10–§4.13 + §4.11а in full — `docs/development/plans/2026-07-06-conveyor-1-fix-design.md`.
2. `apps/lab/services/lab_intake_service.py::intake_file` — the orchestrator §4.11а
   restructures (fix-1 left it C18; the reorder is journaled at fix-1's `git log`).
3. `apps/lab/features/board/intake_render.py::HeaderAnimator` — the class fix-2 DELETES.
4. `libs/telegram/group_sender.py` — the flood killer the ladder + card edits ride (fix-1).
5. `docs/system/apps/lab/intake.md` — the system spec to keep in sync (knowledge-sync gate).

## GOTCHAS
- **831/1024 caption budget** is UTF-16 code units (Telegram limit) — the worst-case render
  test is mandatory (design §4.11 / success criteria §806).
- Deleting `HeaderAnimator` touches its drift-lock + the fire-and-forget render drain
  (`tests/mock_server/client.py::_drain_all_renders`) — remove the animator entry there.
- Row 13 DROP `lab_partners.panel` needs the TWO-deploy backwards-read rule (`database.md` #19)
  IF prod had the column read — verify current readers before the DROP migration.
- 👶-replaces-🥚 is EVERYWHERE (lists, reports, lab) — grep the whole tree, not just lab.

## NOT DONE / residual (mandatory)
- fix-2 is un-started beyond Design. The plan does not exist yet.
- §4.11а mini-retry uses `stamina` — confirm the exact `on=` exception set at Plan
  (`get_file`/`download` transient errors), per `feedback_context7_full_api_sweep_at_plan`.

## ⚠️ Owner — proposals (surfaced from fix-1 Post-work review, 2026-07-07)
The fix-1 Post-work multi-agent review found these; verified against code, NOT fixed in fix-1
(design-level or out of phase scope). Owner decides; several are natural fix-2 work.
- **[HIGH · F1 — grace-window false «Дубликат», phase-introduced] Confirmed reachable.** With
  the journal-first reorder, at attempt 0 the queue row is INSERTed `status='queued'`,
  `next_attempt_at = now + JOURNAL_GRACE_S (300s)`, then the operator runs with NO row lock.
  Under flood (GroupSender 18/min pacing + `LabOperatorPool` sem=2), a later file's attempt-0
  can still be running past 300s → the poller claims the row, `repaint_from_trail` returns
  False (no trail yet), and runs a SECOND concurrent operator read of the SAME file. Slotting
  (`slotting.py:158-176`) returns `FileVerdict.DUPLICATE` for a same-`file_id` re-record on an
  already-filled slot → a genuine false «Дубликат» (+ a duplicate paid GCS read) — the exact
  bug fix-1 targeted, reintroduced via the grace window. **Fix is design-level** (owner-LOCKED
  `JOURNAL_GRACE_S`): options — mark the row `processing` during attempt-0 so `claim_due`
  skips it · a real in-progress lock · make a same-`file_id` re-record idempotent (ACCEPTED,
  not DUPLICATE) · larger grace. **Recommend closing inside §4.11а** (it already restructures
  `intake_file` + the journal ordering). · re-run: the correctness reviewer's scenario. · harden:
  a regression test where attempt-0 is still in-flight when the poller claims the row.
- **[LOW · F3] GroupSender leaks per-message state unboundedly.** `_last_content` /
  `_last_edit_at` (keyed `(chat_id, message_id)`) are never evicted — every reply/header adds
  an entry for life. Bounded in practice by weekly deploys, but a real leak. Proposal: cap via
  an LRU/size bound (the subtlety: no natural «message finalized» signal → a naive cap can miss
  a still-active message's dedup state). · harden: a growth test.
- **[MED · pre-existing, out of fix-1 scope] `final_check` operator failure is WARNING, not
  ERROR.** `lab_intake_service.py` `final_check` logs `lab_final_check_error` at `logger.warning`
  and returns — does NOT reach the error topic (`TelegramErrorHandler` is ERROR+), and a complete
  panel then stays silently un-collected with no retry (the warning-swallow predates fix-1;
  `-S` last-touched `f6c5cc70`). Proposal: `logger.error` + a recovery path for a failed
  collected-gate. (Distinct from fix-1's F2 fix, which stopped `final_check` RAISING from
  parking the file.)
- **[MED · pre-existing sink code `7c7256bf`, out of fix-1 scope] `_report_collected` bare
  `except Exception` + false «replayable».** The catch wraps the sink call AND the deviations
  comprehension (a snapshot-shape bug is masked as `lab_sink_write_failed`), and the docstring's
  «replayable from lab_events» is false — `_report_collected` only runs on the FIRST collected
  event, so a single sink failure permanently fails the card flip. Proposal: narrow the except
  to infra errors + a real replay path.
- **[MED · type-design, project rule] `category` / `file_kind` are bare `str` at the repo
  WRITE boundary** (`enqueue`/`redue` params) while `QueueRow` reads them as `Literal`. The
  read `Literal` is documentation-only (`QueueRow(**dict(row))` does not validate). Proposal:
  a `QueueCategory` / `FileKind` Literal (or StrEnum) on the write side. NOT fixed in fix-1
  because `file_kind` cascades to handler signatures — wants a boundary narrow/cast. (`category`
  alone is clean — built from a 2-literal ternary — and could land standalone.)
- **[LOW · test debt] Lower-rated GroupSender/intake coverage gaps** (test-analyzer): stop()
  timeout→cancel path, per-chat pacing isolation, `_throttled_error_topic` one-per-hour,
  `_ensure_header` graceful-degrade-vs-park, repaint-of-last-file→final_check, poller per-row
  exception isolation, `dd/mm/yyyy` + `_yymmdd` 2000s-pivot passport branches. Add opportunistically.
- **[LOW · UX] `on_topic` silent return** when `board_thread` can't be resolved
  (`board/handlers.py`) — the worker gets no jump-link + no log. Add a WARNING + toast.
- **[MED · process] `/code-review low`** (dev-execute §6) routes to a high-effort multi-agent
  Workflow that the same skill forbids at Execute; the single-context `low` path seems
  unavailable via the Skill tool. Reconcile the redirect (owner-governed). Carried from fix-1.
- **[MED · process] testing.md §1** fast-subset command omits `tests/apps/lab/` (rule predates
  the lab suite). Widen the trio. Carried from fix-1.

## NEXT
Plan — invoke `dev-plan`. Design is COMPLETE (shared design, fix-2 sections §4.10–§4.13 +
§4.11а authored). Produce the executable TDD plan for rows 10–13 + §4.11а, self-verify gate
PASS, then hand-off flips to `NEXT: Execute`. NOTHING is deployed by this phase (master only) —
no `master → main` merge without the owner's explicit ask.

## OUT of scope
- fix-1 (§3 rows 1–9) — DONE (`git log`).
- `lab-access-mcp` (§4.14) — own future Design WITH the owner.
- The pre-existing owner-proposals above beyond §4.11а/F1 — owner decides whether they ride
  fix-2 or a later phase; do NOT silently fold them into the plan without the owner.
- `.claude/rules/*`, `CLAUDE.md` — read-only.
