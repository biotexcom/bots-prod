# Hand-off — Конвейер-1-fix-2 (visible UX: ladder + unified card + topics + DROP panel)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-2".
**Design:** `docs/development/plans/2026-07-06-conveyor-1-fix-design.md` — the SHARED
multi-phase design. fix-2 = §3 rows 10–13 + 15, detail §4.10–§4.13 + **§4.11а**
(download-failure closure) + **§4.11б** (grace-window double-run closure) + **§4.15**
(hardening batch) — all three owner 2026-07-07. fix-1 (§3 rows 1–9) is DONE — its
mechanics are the substrate this UX rides on.
**Plan:** `docs/development/plans/2026-07-06-conveyor-1-fix-2-plan.md` (READ FIRST at
Execute — 16 tasks, task graph, clarify log C1–C18, self-verify gate PASS).

## Checklist
- [x] Design · DONE (shared design, fix-2 sections authored) — commit `c96be667` + §4.11а `8603f17a` + §4.11б/§4.15 `707eb2a0`
- [x] Plan · commit `04c201c2` (2026-07-07 — plan + step ledger + 1 process observation)
- [x] Execute · commits `7e2be6ef`..`6737b1af` (16 checkpoint commits T1–T16, 2026-07-07) — full suite `5801 passed, 1 xfailed`; mypy `--strict` + ruff clean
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

## SCOPE of next step (Execute)
Implement the PLAN task-by-task (`2026-07-06-conveyor-1-fix-2-plan.md`, 16 tasks, TDD,
one checkpoint commit per task, order per the task-graph table; [P]-marked tasks may
reorder). The plan is self-contained: exact files, signatures, SQL, template wordings
(owner UZ verbatim), test code, run commands, BLAST call-site lists. Do NOT re-derive
decisions — the clarify log C1–C18 closed every fork.

## READ-FIRST
1. The PLAN in full — `docs/development/plans/2026-07-06-conveyor-1-fix-2-plan.md`
   (its READ-FIRST list points into the design + source).
2. The DESIGN §4.10–§4.15 — behaviour ground truth if a plan line ever seems ambiguous.

## GOTCHAS
- **PARALLEL SESSION's UNSTAGED edits live in the tree**: `docs/development/backlog.md`
  (row 83 title) + `docs/development/plans/2026-05-05-phase-83-design.md` — a Phase-83
  session's work. NEVER `git add -A` / `git add .`; stage checkpoint files BY NAME.
  (This Plan session staged its own backlog hunk selectively via a filtered patch.)
- **831/1024 caption budget** is UTF-16 code units — `CAPTION_BUDGET = 974`; the
  worst-case render test is Task 3 (mandatory).
- **editMessageCaption/Text WITHOUT `reply_markup` STRIPS the inline keyboard** — every
  card-caption edit passes the keyboard (plan Task 5 tests pin this).
- GroupSender tests need the FAKE clock+sleeper pair (advancing clock); a real clock with
  an instant sleeper makes `_pace` spin forever (probe-proven this session).
- The mini-retry test re-enters `stamina.set_testing(True, attempts=3)` — the autouse
  testing fixture sets attempts=1, which would hide the retry (plan Task 7 test shows it).
- `HeaderAnimator` deletion: NO entry exists in `_drain_all_renders` (verified — the old
  hand-off note was stale); the animator lives only in `intake_render.py` + the service
  start/stop sites; T16 greps for stragglers.
- Row 13 DROP `panel`: single-deploy is SAFE — verified this session: prod predates
  `lab_partners` entirely; the only readers are `LabPartner`/`LabConfig`, both dropped in
  the same task (plan Task 15 migration comment records this).
- 👶-replaces-🥚: 8 code sites enumerated in plan Task 12; drift-lock scopes `apps/`+`libs/`
  `*.py` only (docs of other phases stay — owner proposal below).
- Migration count drift-lock changes TWICE: 33 at Task 7 (lab/006), 34 at Task 15
  (call_bot/021) — keep the breakdown comments in sync.
- Topic icon ids are Telegram-GLOBAL (fixed 112-sticker set) — probed via the dev bot,
  valid for prod: 🤰 `5386609083400856174`, 👶 `5377675010259297233`.

## NOT DONE / residual (mandatory)
- Execute is un-started — no fix-2 code exists yet; the plan is the only artifact.
- The §4.11а stamina question from the previous hand-off is RESOLVED at Plan
  (ledger + plan External-API table): `on=TelegramNetworkError`, inline
  `stamina.retry_context(...)`, verified against installed stamina 25.2.0.
- Plan-time probes ran against dev only (icon set live probe; J2/H3/run_once red-proofs);
  nothing was verified on prod (nothing needed — no deploy this phase).
- process-observations: 1 line appended this session (dev-plan §5 ↔
  `superpowers:writing-plans` contradictions — save path / header / end-of-plan question).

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
  (`board/handlers.py`) — ABSORBED by plan Task 10: the rework deletes the transient
  post (no `board_thread` lookup remains) and always answers with a toast.
- **[LOW · docs] WA1/WA2 designs still specify 🥚 badges**
  (`2026-07-01-whatsapp-intake-design.md:60`, `2026-07-02-wa2-obzvon-design.md:42-43,117-118`)
  — under «👶 everywhere» those unexecuted designs would reintroduce 🥚; owner to decide
  whether they inherit 👶 (fix-2 does NOT edit other phases' designs).
- **[MED · process] `/code-review low`** (dev-execute §6) routes to a high-effort multi-agent
  Workflow that the same skill forbids at Execute; the single-context `low` path seems
  unavailable via the Skill tool. Reconcile the redirect (owner-governed). Carried from fix-1.
- **[MED · process] testing.md §1** fast-subset command omits `tests/apps/lab/` (rule predates
  the lab suite). Widen the trio. Carried from fix-1.

## EXECUTE — DONE (2026-07-07, commits `7e2be6ef`..`6737b1af`)
All 16 tasks shipped, TDD, one checkpoint commit each. Full suite `5801 passed,
1 xfailed`; `mypy --strict` (apps/lab + libs/telegram) + ruff clean; drift-locks green
(`test_no_direct_group_io`, `test_no_egg_emoji`, migrate-count 34, source-greps show no
`HeaderAnimator`/`JOURNAL_GRACE_S`/`topic_ready`/`panel` live refs). System specs synced
(intake/logging-events/general-board/lab-partners). NOT deployed — master only.

**Execute-time subtleties for Post-work:**
- **T5 pulled `HeaderAnimator` deletion forward from T7** (inseparable from the
  header-message→pinned-card switch) — end state identical, T16 grep confirms absence.
- **T3 degrade** follows design §4.11C (drop the note, keep «✅ Yig'ildi N» + missing-⬜),
  NOT the plan prose's loose "note line" — the plan's own budget test enforces the design.
- **T2** extended an already-existing `test_colored_button.py` (plan PATH-PIN said "create").
- **Parallel Phase-83 session's unstaged files** (`backlog.md` row 83, `2026-05-05-phase-83-design.md`)
  are STILL in the tree — a stray staged DELETE of the phase-83 design was caught by the
  ledger-gate hook + un-staged. Post-work must keep isolating them (stage by name).
- **`/code-review low`** redirected to the multi-agent Workflow that dev-execute §6 forbids
  at Execute → ran the low bug-pass INLINE (zero confirmed bugs). Post-work owns `review-pr`.
- Migration count drift-lock now **34** (`test_migrate_fresh_db.py:77`): 20 call_bot + 3
  potential + 6 lab + 5 conduit (lab/006 + call_bot/021 landed this phase).

## NEXT
Post-work — invoke `dev-post-work`: run the strict sequential quality gate (`/lint` →
`/test-quality` → `/audit` → `review-pr`), fix every finding, then close the phase (delete
plan + hand-off + backlog row, seed the next). NOTHING is deployed (master only) — no
`master → main` merge without the owner's explicit ask.

## OUT of scope
- fix-1 (§3 rows 1–9) — DONE (`git log`).
- `lab-access-mcp` (§4.14) — own future Design WITH the owner.
- The remaining OPEN proposals above (test debt, `on_topic`, the two process items) — NOT
  fix-2 tasks; owner decides separately. Do NOT silently fold them into the plan.
- `.claude/rules/*`, `CLAUDE.md` — read-only.
