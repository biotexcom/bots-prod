# Hand-off — Конвейер-1-fix-2 (visible UX: ladder + unified card + topics + DROP panel)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-2".
**Design:** `docs/development/plans/2026-07-06-conveyor-1-fix-design.md` — the SHARED
multi-phase design. fix-2 = §3 rows 10–13 + 15, detail §4.10–§4.13 + **§4.11а**
(download-failure closure) + **§4.11б** (grace-window double-run closure) + **§4.15**
(hardening batch) — all three owner 2026-07-07. fix-1 (§3 rows 1–9) is DONE — its
mechanics are the substrate this UX rides on.

## Checklist
- [ ] Design · DONE (shared design, fix-2 sections authored) — commit `c96be667` + §4.11а `8603f17a` + §4.11б/§4.15 `707eb2a0`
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
  closure + §4.11б grace-window double-run closure** (see LOCKED below).
- **Row 12 (#8 reduced) — girl-topic titles + icons + 👶** (§4.12): title
  `⏳/✅/❌ Фамилия И.О. (Manager)` — **NO counter** (owner cancelled n/m — every rename posts
  a service message into the topic, so a per-file counter would spam); topic icon by program
  (🤰 / 👶); **👶 replaces 🥚 EVERYWHERE** (lists, reports, lab).
- **Row 13 (#3) — DROP `lab_partners.panel`** (§4.13): migration DROP + `LabConfig`/
  `LabPartner`/SELECT cleanup + ~14 test-fixture files.
- **Row 15 — hardening batch** (§4.15, owner 2026-07-07, from the fix-1 Post-work
  review): H1 `final_check` failure → ERROR + redue-retry · H2 `_report_collected`
  narrow except + replayable 🟢 flip · H3 GroupSender dedup-dict cap (512) ·
  H4 `QueueCategory`/`FileKind` Literals. One task group; H1+H2 sequence WITH/AFTER
  the §4.11а/§4.11б restructure (same file), H3+H4 standalone.

## LOCKED decisions
- Every target behaviour = OWNER decision (acceptance 2026-07-06 + design session) —
  recorded per design §4.10–§4.13; never re-litigate.
- **§4.11а download-failure closure (owner 2026-07-07)** — the reorder fix-1 shipped leaves
  ONE owner-accepted edge: a download failure BEFORE the journal INSERT (attempt 0) does NOT
  park and the operator sees no reply. fix-2 closes it: **journal INSERT first-of-all**
  (before download) · **idempotent capture** (a probe, not attempt-0-gated) · **📥 posted
  BEFORE download** · **download-failure + dead-letter edit the ladder reply** · **stamina
  mini-retry on `get_file`/`download`**. This RESTRUCTURES `intake_file`.
- **§4.11б grace-window double-run closure (owner 2026-07-07)** — closes the fix-1
  Post-work HIGH finding (F1, confirmed reachable) from BOTH sides: **J1** the attempt-0
  journal row is born `status='processing'` with `next_attempt_at = now +
  PROCESSING_DEADLINE_S (900 s)` (`JOURNAL_GRACE_S` dies); the poller claims
  `status IN ('queued','processing')` due rows — an in-flight attempt-0 is invisible,
  a crashed one is rescued after 15 min (`lab_intake_rescued` INFO); `redue` gains
  `status='queued'`; migration `lab/006` re-creates the partial claim index under the
  new predicate (drift-lock count 32 → 33). **J2** same-`file_id` re-record on a filled
  slot is idempotent → `ACCEPTED`, never a false «🔁 Дубликат» (a DIFFERENT file with
  same-or-older data stays `DUPLICATE`).
- **§4.15 hardening batch (owner 2026-07-07)** — H1–H4 as summarized in WHAT above;
  full detail + tests per item in the design section.
- Titles have NO counter; program icon 🤰/👶; 👶 replaces 🥚 everywhere.
- The checklist card is ONE renderer, IDENTICAL on board + pinned topic; board keyboard adds
  [📂 Mavzu], topic omits it (design §4.11).
- `lab-access-mcp` (§4.14) is a SEPARATE future phase (own Design with the owner) — NOT fix-2.

## SCOPE of next step (Plan)
Author the executable TDD plan (`docs/development/plans/2026-07-06-conveyor-1-fix-2-plan.md`)
for rows 10–13 + 15 (§4.10–§4.13 + §4.11а + §4.11б + §4.15). Close every fork at
Design-level from the design doc; Plan asks the owner NOTHING (per
`feedback_plan_stage_no_questions`). Follow `dev-plan` gates. The plan must sequence:
(a) the ladder + unified card renderer (deletes `HeaderAnimator`), (b) the §4.11а+§4.11б
intake restructure (journal-first-of-all AS `processing` + idempotent capture +
📥-before-download + stamina mini-retry + slotting same-file idempotency + mig lab/006),
(c) H1+H2 hardening (same file — after b), (d) Mavzu button, (e) title/icon/👶,
(f) DROP panel migration + cleanup, (g) H3+H4 (standalone, any slot).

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

## ⚠️ Owner — proposals (remaining open; fix-1 Post-work review, 2026-07-07)
The review's five substantive findings were DECIDED by the owner 2026-07-07 and are now
fix-2 scope (§4.11б: grace-window false «Дубликат»; §4.15 H1–H4: `final_check` surfacing,
`_report_collected` replay, sender dict cap, queue Literals) — no longer proposals. Still open:
- **[LOW · test debt] Lower-rated GroupSender/intake coverage gaps** (test-analyzer): stop()
  timeout→cancel path, per-chat pacing isolation, `_throttled_error_topic` one-per-hour,
  `_ensure_header` graceful-degrade-vs-park, repaint-of-last-file→final_check, poller per-row
  exception isolation, `dd/mm/yyyy` + `_yymmdd` 2000s-pivot passport branches. Add
  opportunistically where fix-2 tasks touch the same files.
- **[LOW · UX] `on_topic` silent return** when `board_thread` can't be resolved
  (`board/handlers.py`) — the worker gets no jump-link + no log. Add a WARNING + toast.
- **[MED · process] `/code-review low`** (dev-execute §6) routes to a high-effort multi-agent
  Workflow that the same skill forbids at Execute; the single-context `low` path seems
  unavailable via the Skill tool. Reconcile the redirect (owner-governed). Carried from fix-1.
- **[MED · process] testing.md §1** fast-subset command omits `tests/apps/lab/` (rule predates
  the lab suite). Widen the trio. Carried from fix-1.

## NEXT
Plan — invoke `dev-plan`. Design is COMPLETE (shared design, fix-2 sections §4.10–§4.13 +
§4.11а + §4.11б + §4.15 authored — plan-ready per owner 2026-07-07). Produce the executable
TDD plan for rows 10–13 + 15, self-verify gate PASS, then hand-off flips to `NEXT: Execute`.
NOTHING is deployed by this phase (master only) — no `master → main` merge without the
owner's explicit ask.

## OUT of scope
- fix-1 (§3 rows 1–9) — DONE (`git log`).
- `lab-access-mcp` (§4.14) — own future Design WITH the owner.
- The remaining OPEN proposals above (test debt, `on_topic`, the two process items) — NOT
  fix-2 tasks; owner decides separately. Do NOT silently fold them into the plan.
- `.claude/rules/*`, `CLAUDE.md` — read-only.
