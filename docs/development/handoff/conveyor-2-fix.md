# Hand-off — conveyor-2-fix (fix-1 rails & belts)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-1".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (the full spec:
5-phase map, standards layer §4.0, fix-1 detail §4.1, riders §4.7).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-1-plan.md` (READ FIRST at
Execute — 21 tasks with verbatim tests + texts; Execute implements, never authors).

## Checklist
- [x] Design · commit `668a45bc`
- [x] Plan · commit `101dd0ed`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-1 «rails & belts» — the first of FIVE phases turning the conveyor-2 acceptance fix
ledger (`others/acceptance/conveyor-2/conveyor-2-fix.md`, every entry owner-decided) into
code: transient Telegram retry, idempotent multi-step posting, file_id-type discipline,
the single formatting boundary, marker hygiene, group-send routing, ClaimGuard trigger
extensions, the composed-text belt, 0→1 stuck paging, group log attribution, the
belt-coverage map. Design §4.1 items 1–12, verbatim.

## LOCKED decisions
- 5 phases, order rails → group dialog → lab board → doctor delivery → manager+four-cases
  (owner «5 давай», 2026-07-24) — never re-litigate the slicing.
- ONE design serves all phases; later phases go straight to Plan referencing design +
  ledger; a new Design session only on a genuine decision hole.
- Belt escalation contract (owner «верно»): silent in-turn retry → still unbacked →
  exactly ONE error-topic page. Never page-first, never a stream.
- F2-29 watchman window = 10 minutes (owner «да», 2026-07-24).
- F2-59 belt enforces at the MCP-tool boundary, NOT a Stop hook (args invisible there).
- Groups get NO thinking placeholder at all (F2-47 supersedes F2-21's placeholder half).
- Riders R1–R3 (§4.7): the Plan carries ALL tests + brain/rule texts verbatim (done —
  Execute NEVER authors wording); contradiction-first editing of any brain/rule/spec; the
  belt-coverage map is a LIVING table (`tests/test_belt_coverage.py` once T19 ships).
- Standing rule: brains change ONLY at the Conveyor-5 polygon; fix phases write contract
  texts into `docs/development/conveyor-5-brain-case-bank.md`, never into `ai/**`.
- Plan-locked mechanics (do not re-decide at Execute): retry = stamina inside an aiogram
  SESSION middleware, idempotent-method frozenset only, 3 tries/0.5s (plan clarify 1–2);
  sends NEVER session-retried; resume memory = additive snapshot fields
  (`PendingSurface`, `rebuilt_in_thread`, `rebuild_pending`) — NO migrations anywhere;
  composed-text fields are `composed_ru`/`composed_uz`; doctor fallback RENDER lands at
  fix-4 by design (no stub now — plan clarify 5).

## SCOPE of next step (Execute, fix-1 only)
Implement the plan's 21 tasks IN ITS ORDER (graph at the top of the plan): T1 retry
middleware → T2 feed_input hardening → T3 marker hygiene → T4 group placeholder → T5
GroupSender routing → T6 formatting boundary → T7 caption-last → T8 mock validator +
kind-safe re-upload (ONE commit) → T9 passport normalization → T10/T11/T12 idempotent
resume (doctor surface / rebuild / lab send) → T13 architecture.md line (rules-gate) →
T14 sweep 0→1 → T15 ClaimGuard triggers → T16 composed-text belt → T17 riders → T18 log
attribution → T19 belt map → T20 knowledge-sync → T21 case-bank entries. Every task:
failing test (verbatim in the plan) → red → implement → green → commit.

## READ-FIRST
1. The plan IN FULL — it carries the context briefing, exact anchors, verbatim tests,
   implementation code, and per-task risk. Do not re-derive; do not re-word.
2. Design §4.1 + §4.6 + §4.7 (the spec the plan implements; riders bind Execute).
3. Ledger delta sweep at session start (design §4.6 intake rule): `tail -80
   others/acceptance/conveyor-2/conveyor-2-fix.md` — any F2 entry NEWER than 2026-07-24
   gets an explicit assign-or-defer note (as of the Plan session the newest are
   F2-68/F2-69, both dispositioned).
4. `.claude/rules/testing.md` (Mock parity — T8 ends with `/mock-sync`; §1 canonical
   `pytest tests/` for every green claim).

## GOTCHAS
- T8 is deliberately ONE commit: the mock validator reddens the pre-existing false-green
  doctor tests mid-task; the delivery fix greens them — never commit between.
- `DoctorDispatchService` has `__slots__` — monkeypatch `dispatch_one` on the CLASS
  (plan T14 fixture; proven by a live probe at Plan).
- T13 (architecture.md) rides the rules-gate: guard tests green IN THE SAME commit +
  selfheal journal row + own commit; if the gate/hook blocks (doors state), STOP and
  surface a 🔴 owner-click — never bypass.
- Expect existing-test flips the plan enumerates greps for: displaced-CONFIRM
  expectations (T3-S4), verdict `parse_mode=None` pins (T6-S4), caption-on-first pins
  (T7-S4) — list every flipped test in the commit body.
- `TelegramRetryAfter` stays GroupSender's alone; `TelegramEntityTooLarge` subclasses
  `TelegramNetworkError` and must NOT retry (the predicate handles both — do not
  "simplify" it to a plain tuple).
- Marker scrub grammar wants an UPPERCASE name (`MARKER_LINE_RE`) — a human `[[«quote»`
  line must survive (over-strip guard test in T3).
- Root conftest runs `stamina.set_testing(active=True)` → retry tests wrap themselves in
  `with stamina.set_testing(True, attempts=3):` (T1 tests show the shape).
- The producer surface had `ToolContext.file_kind=None` until T9 — the passport
  normalization depends on T9's FSM stash (`last_file_kind`); keep that ordering.
- Fresh uploads mint NEW file ids — `_posted_file_id` must record the RESPONSE's id
  (plan clarify 9); forgetting this re-creates the F2-28-доп-2 rebuild crash.
- English-only artifacts; ledger IDs (`F2-55-доп-2`) and «…»-quoted owner words stay
  verbatim as grep anchors. RU literals in the plan's PRODUCTION snippets are only
  (a) pre-existing user-facing strings (e.g. the supplement header,
  `doctor_dispatch.py:476`) and (b) `_t(ru, uz)` templates + brain-output pattern
  tables — the enumerated exceptions; add no new bare-RU prose.

## NOT DONE / residual (mandatory)
- No code — this session produced the Plan only (its deliverable). All 21 tasks pending.
- The plan's test code is verbatim-authored but NOT executed as files (only the seven
  RED probes ran); minor fixture-name adaptation to each test file's existing helpers is
  expected and allowed at Execute (assertions are the contract).
- `can_delete_messages` for fix-2 — ALREADY GRANTED by the owner (his word 2026-07-24,
  VERIFIED live same day via `getChatMember`: doctor_1 `-1004395148425`, doctor_2
  `-1004349282840`, lab `-1004370414350` — all `administrator`,
  `can_delete_messages: True`). No owner click pending for fix-2.
- Doctor fallback string render — deferred to fix-4 BY DESIGN (plan clarify 5).
- selfheal observations journaled this session: 0 (honest zero — the one defect found
  was in my own draft plan, fixed by the gate in-session).

## Self-review (mandatory)
- MISSED then caught: the T14 fixture originally patched `dispatch_one` on the instance —
  the live probe hit `__slots__`; fixed to class-level patching. Habit confirmed: RED
  probes must actually RUN, not be reasoned about.
- Renumbering left 2 stale cross-refs; the scripted CROSS-REFS sweep (not eyeballing)
  caught both — keep the scripted sweep a standing Plan habit.
- TIME leak: reading the 1922-line ledger in 25k-token pages cost three passes; the
  hand-off's «read entries X..Y» hint would have sufficed for fix-2..5 Plans — noted for
  the next phase's READ-FIRST (delta-tail + named entries instead of end-to-end).

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-24-conveyor-2-fix-1-plan.md` task-by-task (TDD, commit
per green task; full `pytest tests/` for any done claim).

## OUT of scope
- Phases fix-2..fix-5 (their rows sit in the backlog; each starts at its own Plan).
- Any `ai/**` brain edit (polygon-only; the case bank is the carrier — T21 writes THERE).
- The Sonnet→Opus builder switch (F2-17 — Conveyor-5 bake-off validates it).
- F2-69's six deferred topics; Conveyor-3/4 mechanics.
