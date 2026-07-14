# Hand-off — conveyor-2-verdict (ф5)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф5 conveyor-2-verdict".
**Design:** `docs/development/plans/2026-07-14-conveyor-2-verdict-design.md` (the full ф5 spec).
Parent spec of record: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
(survives until ф9's Post-work; map §4.23-A amended 2026-07-14 — ф5а inserted).
**Plan:** `docs/development/plans/2026-07-14-conveyor-2-verdict-plan.md` (15 tasks, all shipped;
AMENDED at Execute `ad2e9518` — see LOCKED, the dependency correction).

## Checklist
- [x] Design · commit `85b9c978`
- [x] Plan · commit `9d4f830a`
- [x] Execute · commit `aefb3248` (the phase's last work commit; 15 task commits + the audit —
      `89fe5fe8` `29fc7e7f` `0b560c75` `7a1af896` `8040e0a3` `7051f4f8` `899fc5a3` `e3914638`
      `b59a0770` `9e555e18` `e56afef9` `fc088fbe` `ee95f02b` `35f23454` `aefb3248`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The doctor PRONOUNCES. ф4 delivered the girl into the doctor's group; ф5 made the topic talk: the
doctor brain (the first conveyor LLM surface), the verdict-kind buttons, the interrogation-to-
completeness flow, `record_response` with hard code invariants, the `doctor_verdict` event
(motivation + evidence — the "copy of the doctor" corpus), the pinned normalized verdict, and the
manager card's bare 🟢/🔴 close of the blue line. **All 15 tasks are shipped and green.**

## LOCKED decisions (never re-litigate)
- **ф5а `conveyor-2-group-engine`** (owner 2026-07-14): batching · per-topic FIFO/dialog-state
  re-key · rebuild-before-send · §4.18-B1/B2 are NOT ф5. ф5 shipped only A1 speaker attribution +
  A5 silent pass. ф5's Post-work SEEDS ф5а.
- **Supplement stays EMPTY until ф6** — no supplement writer shipped; the donor question after a
  doctor-1 reject is brain-rule-only (no tool, answer to history).
- **Owner is a WRITER in both doctor groups** — resolved via `managers` as a named speaker with
  role «менеджер» (`speakers.py::resolve_speaker`); rights still refuse him a verdict.
- Verdict kinds are 3-valued; the 4 buttons' first two merge into `approved` at the event.
- No DB migration in ф5 — JSONB/text rides existing columns.
- FSM keying stays `USER_IN_TOPIC` (G1 ACCEPTED — documented at the top of
  `apps/doctor/features/dialog/handlers.py`; ф5а re-keys. Do not "fix" it).
- **Plan amendment (Execute `ad2e9518`)**: `ClaudeProcessManager.__init__` reads the brain bundle
  EAGERLY (`claude_process_manager.py:292`), so the provider cannot resolve before the brain files
  exist → Task 5 depends on Task 12, and Task 8 does NOT depend on Task 5. Order run:
  6 → 8 → 12 → 5 → 7 → 9 → 10 → 11 → 13 → 14 → 15.

## SCOPE of next step
**Post-work** (`dev-post-work`) — the quality gate over the phase diff (`bcd8bff8..aefb3248`,
36+ files): the reviewer fan-out, `/lint` → `/test-quality` → `/audit`, the orphan sweep, then
close ф5 (delete its plan + hand-off + backlog row) and SEED ф5а `conveyor-2-group-engine`
(hand-off + backlog row, English, from the parent map §4.23-A ф5а + §4.18-A2/A3/A4 + B1/B2 +
the concurrency item below).

**IN SCOPE for this Post-work (owner 2026-07-14 — moved OUT of «⚠️ Owner — proposals», where they
had already survived one phase; APPLY them, or write down why not — they may not be re-deferred
into the next hand-off silently):**
- **The 5 code-simplifier refactors on `apps/doctor/`** (ф4 review, behaviour-preserving; re-runnable
  via `/simplify`). Verified STILL OPEN in code at ф5's close: hand-rolled `_chunks`
  (`board_service.py:109`, `itertools.batched` candidate) · function-local `styled_button` imports
  (`features/board/render.py:109,123,232`) · the `round_no` param (`board_service.py:139,691`) ·
  the `_send_by_kind` helper · registry-lookup dedup — and ф5 made the LAST one cheaper to fix:
  `DoctorRegistry.duty_row_for_doctor` (`config.py:83`) now does almost exactly what
  `DoctorBoardService._cfg_for_doctor` (`board_service.py:832`) loops for by hand.
- **The type-design hardening list** (ф4): `file_no` monotonic validator · `gcs_ref` collapse ·
  `DispatchResult` → NamedTuple · `DoctorCaseNotFoundError` · duty/enum drift-lock · registry
  one-active-primary assertion. NOTE: ф5's `tighten-types` pass covered ONLY ф5's own new code
  (`bot: Any` → `Bot`) — this ф4 list is untouched.
- **The test-hardening list** (ф4): `_IN_FLIGHT_WINDOW` 2-min boundary untested; `run_sweep_once`
  per-item exception isolation untested.

## READ-FIRST
1. This hand-off, then `docs/system/apps/doctor/verdict.md` — the shipped spec (screens↔files,
   the 8 invariants, the commit chain, the heal, the residuals). It is the fastest true map of
   what ф5 actually built.
2. `docs/development/ledger.md` — the Execute step ledger (what was verified, and how).
3. The design's §5 Grill table — G1/G2/G6/G7/G10 dispositions are what the reviewers should
   pressure-test against the code.
4. `others/acceptance/conveyor-2/verdict/README.md` — the live brain belt (9 probes, 9/9 PASS
   2026-07-14). Re-runnable; a red probe is a WORDING claim, never a logic change.

## GOTCHAS (everything this session learned)
- **Stage/commit hook:** `git add` and `git commit` MUST be separate Bash calls
  (`require-selfverify.sh` blocks a combined call — hit live again this session).
- **Parallel-session dirty files** `docs/development/plans/2026-07-10-dry-4-research-brief.md` +
  `tooling/dry/probe/kpi.json` are NOT ours — never stage them (pathspec commits only).
- **DI scope is the phase's sharpest trap.** An MCP tool resolves from the APP PARENT container
  (it never sees a request container), so anything `record_response` needs must be APP-scoped —
  `DoctorRegistryRepository` was REQUEST-scoped and every live verdict would have died with
  `NoFactoryError`. Caught ONLY by the E2E (`ee95f02b`), never by unit tests.
- **A new provider is a graph-wide event.** `DoctorDialogProvider` needs `ManagerAuthChecker` +
  `CaseHistoryReader`; Dishka validates the WHOLE graph at build, so every test container that
  includes the doctor providers (doctor providers/scenarios, lab providers) had to gain those
  deps. If a future container reds with `GraphMissingFactoryError`, this is why.
- **The brain must exist on disk before its provider resolves** (the eager `_read_brain`).
- **DRY ratchets are shrink-only.** No new `# noqa` may land: the C901/PLR0913 pressure was
  answered by refactoring (`DoctorDialogService`, `RecordedVerdict`, `DoctorVerdictRecord`,
  extracted fold/router bodies). Regenerate the symbol shards after adding public symbols:
  `uv run python -m tooling.dry.symbols.build_symbols`.
- **The handler DI cap is real** (`handlers.md` §2, max 5): the first doctor-dialog handler had 7
  DI deps — the composer service exists to obey the rule, not just to please the linter.
- **`error-handling.md` §5 is not optional**: a "degrade, never fail" catch around an outbound
  Telegram call must be transient-COMPLETE (`_DEGRADE_ERRORS` in `board_service.py`). The audit
  found the pin/re-title catches too narrow — a network blip would have undone a committed verdict.
- **Probe heuristics can be wrong about a brain that is right** (probe 2, 2026-07-14): read the
  transcript before touching the brain.
- **`by_thread` is group-scoped** — always pass `registry.doctor_ids(chat_id)`; thread ids are
  unique per group only.
- **Nurse repeat flag is a literal `False`** at both call sites (tool + tap rights) — ф9 wires it.
- **Dispatch idempotency is at-least-once, NOT concurrency-safe** (ф4 residual, owner-proposal
  below) — no ф5 write assumes single delivery.

## NOT DONE / residual (mandatory)
- **Post-work not started.** The quality gate (reviewer fan-out, `/lint` `/test-quality` `/audit`,
  orphan sweep) has NOT run — Execute's own audits (`tighten-types`, `try-except`, ruff, mypy) are
  a shift-left pass, not that gate.
- **The verdict flow has never run against a real Telegram group or a real doctor.** Everything is
  proven by tests (6637 passed, 1 xfailed — full `pytest tests/`, fresh) + 9/9 live-brain probes;
  live acceptance on the LAB stand is still owed (and the conveyor is NOT deployed — owner
  big-bang).
- **G10 residual stands by design**: a crash between the committed candidate event and the pin
  leaves a decided case with no verdict in the topic until the next rebuild (`_heal_verdict`
  re-posts it; tested). The candidate event remains the commit point.
- **The `[[SILENT:]]` marker is engine-wide** — the other brain-dialog surfaces (lab, producer)
  now *could* emit it; none of their brains do, and none were changed. Not a behaviour change
  today, but it is a shared surface now.
- **`donor_verdict_at` on `Doctor2ndState` is not set by the conveyor branch** (no live consumer —
  grep-verified; the renders moved off it). Flagged, not fixed.
- **process-observations: this session appended 2 lines** — and it appended them LATE (at close,
  after the owner asked, not at the moment the trigger fired, which is what the file demands).
  Both are `plan-blindspot`: (1) the provider-graph fan-out — the SECOND occurrence of the ф4 row,
  this time from a provider born mid-phase, and `dependency-injection.md` §6's «zero edits
  elsewhere» is the sentence that makes it feel safe (true for prod auto-discovery, false for
  every hand-assembled test container); (2) a `[P]` task that was not parallel because
  `ClaudeProcessManager.__init__` reads the brain from disk eagerly. The ⚠️ owner-proposals block
  below stays where it is: those items are product/design debt, and the accumulator is explicitly
  «NOT product bugs».
- Pre-existing dirty files (dry-4 brief + kpi.json) are parallel-session work — left unstaged.

## NEXT
Post-work — invoke `dev-post-work` → run the gate over `bcd8bff8..aefb3248`, then close ф5 and
seed ф5а `conveyor-2-group-engine`.

## OUT of scope
- ф5а: batching · FIFO/dialog-state re-key · rebuild-before-send · §4.18-B1/B2 (seed it, do not
  build it).
- ф6+: gates/toasts · plan hints · rounds 2+ · reject branching/forward/switch/stop renders ·
  supplement writer · `doctor_message`/badges/inbox/`read_case_file` (ф7) · triage/shelf (ф8) ·
  program questions/assembled decisions/repeat machinery (ф9).
- Deployment (owner big-bang). Do not merge to `main`.

## ⚠️ Owner — proposals
- **applied-sync (CLAUDE.md standing exception 2)**: `.claude/rules/timezone.md` — the doctor-fold
  row now also covers the ф5 verdict `closed_at`, and a new row records the topic speaker prefix
  (`now_tashkent()` in `speakers.py`). Shipped inside `35f23454` for after-the-fact review.
- **doc-debt (ф4, still open)**: plan-only citation codes (`T8`/`C1`/`Grill-N`) in ф4 code comments
  became unresolvable when the ф4 plan was deleted; a follow-up could inline the reasons.

## Owner decisions taken at ф5's close (2026-07-14) — the ⚠️ block was EMPTIED into real scope
The two carried-over ф4 items had already survived a whole phase inside a proposals block, which is
how debt goes round a third time. The owner routed them:
- **The 5 refactors + the type-hardening list + the test-hardening list → THIS Post-work's SCOPE**
  (see above). They are no longer proposals; they are work, or a written refusal.
- **The double-dispatch concurrency window → ф5а `conveyor-2-group-engine`.** It belongs there by
  nature: ф5а IS the races phase (per-topic FIFO, debounce batching, rebuild-before-send), and a
  double dispatch is the same family — two concurrent events corrupting one girl's surface. ф5а's
  design decides the mechanism (an unlocked pre-side-effect SELECT today; the close is a
  `pg_advisory_xact_lock(contact_id)` or a unique `DISPATCH_STARTED` row + migration). Until then
  the LOCKED at-least-once trade-off (§4.5) stands and no ф5 write assumes single delivery.
  **Post-work MUST carry this into the ф5а seed (hand-off + backlog row).**
