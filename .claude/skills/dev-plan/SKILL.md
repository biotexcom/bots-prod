---
name: dev-plan
description: Run the Plan stage of the dev cycle — read everything in full, weigh the skills, study the codebase for reuse, then write a zero-context TDD plan and self-verify it before handoff. Invoke when the phase hand-off's NEXT says Plan.
---

# Plan — turn an approved design into a zero-context, verified TDD plan

**LANGUAGE — the plan (and every dev-cycle artifact) is written EXCLUSIVELY in English.** Precise,
unambiguous, tool-friendly. Converse with the owner in his own language; the WRITTEN artifacts are
always English.

Runs in ONE main-context session. Subagents are FORBIDDEN at Plan (they summarize and lose
detail) — every step here, including the plan self-review (§6), is done in main context.
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess** a fact,
file, name, behaviour, or decision. Uncertainty is resolved by asking, not by assuming.

## 1. Read EVERYTHING first — in full, understand 100%
READ (never skim): `CLAUDE.md` · `.claude/rules/process.md` · the design doc · every
`.claude/rules/*.md` the design touches · the related SOURCE code + tests you will change.
Misunderstood existing behaviour is the top cause of broken plans.

## 2. Skill-checklist + audit trail (MANDATORY)
Record the audit trail in the plan doc — for every skill: read (one line — why) or skip (one
line — proof). A plan WITHOUT it is REJECTED.
**Ground EVERY technical choice in the READ skill + the design + the actual code — NEVER model
memory (it lags releases and hallucinates). The skills are the source of truth for HOW we build.**
**Verify-don't-recall (LAW).** Any external or volatile fact — a library / SDK API, its error
classes, retry semantics, config limits, a CLI / config-file format, a version, pricing — is a
HYPOTHESIS to prove against a CURRENT source (`context7` → web → the installed package → official
docs), NEVER an answer from memory. Prove the WHOLE surface the code touches (constructor + call +
errors + retry + limits), not just the happy path — verification is cheap next to a red Execute or
a prod incident. A fact may wait for an Execute "verify hook" ONLY when genuinely unverifiable at
Plan (e.g. a signature in a not-yet-installed package), then EXPLICITLY flagged, never a silent
default. The §6 GROUND-TRUTH gate enforces this.
- ALWAYS READ IN FULL (apply to ~every code change here, and the project's own rules mandate
  them): `python-idioms` (how every line is written), `error-handling-patterns` (every path has
  error / except concerns + the handler matrix), `structured-logging` (logging.md mandates 100%
  behavioural capture on EVERY new code path — drift-locked), `python-testing-strategies` (TDD —
  every task writes tests).
- MANDATORY by File Map (MUST read in full when the change touches that topic; skip only with
  proof the topic is absent): the topic -> skill table lives in `file-map.md` NEXT TO THIS
  SKILL — read it now, then every matching skill — and ANY other relevant skill.
- `context7` — trigger: whenever a task NAMES a library / external API → verify its CURRENT API (§3).
- `/tighten-types` and `/try-except` are EXECUTE-time audit COMMANDS (they edit + verify code) —
  run on the code you write (see `dev-execute`), NOT plan-reading skills.
- If a skill / rule description seems unclear or stale, NOTE it for the owner in the plan doc
  ("suggested skill/rule improvements") — do NOT edit it (rules are read-only; the global skills
  are shared across all projects). When unsure whether it should change, ASK — never assume.

## 3. Find the best solution + study the codebase — reuse before reinvent
(Design picked the APPROACH; Plan picks the concrete LIBRARY / tools + the reuse strategy.)
- **Best library first:** for any non-trivial capability, SEARCH for a maintained, best-in-class
  library before hand-writing; evaluate it (maintained? popular / mature? secure — CVEs?
  license? size-vs-use fit?). Security-sensitive work (crypto / auth / hashing) ALWAYS uses a
  vetted lib. Verify the chosen lib's CURRENT API via `context7` (not model memory — it lags
  releases).
- **External-API verification ledger (MANDATORY).** For EVERY named library / SDK / API /
  external tool the plan touches, the plan carries a filled ledger — each line proven and cited
  per the §2 LAW:
  - [ ] constructor / client + every config knob we actually set
  - [ ] the call — sync / async signature
  - [ ] errors module — the exception classes, and WHICH are retryable (codes / types)
  - [ ] native retry / backoff the SDK already provides — reuse it, don't hand-roll what it does
  - [ ] structured-output / schema limits (nesting, enums, size) — and the fallback if it rejects
  - [ ] EVERY named dep, not only the primary one (client + eval / judge / adapter — each)
  - [ ] for any dep whose surface is NEW to this repo (a new library, or an unexercised surface of
    a known one): a runnable probe in the CONSUMER'S shape — call it the way the plan's code will
    (fixture tree / tmp_path / the real input kind), not only docs-reading or a live-repo run
    (proven dry-3: griffe resolved paths against CWD — invisible in docs and in a live-repo probe;
    surfaced red only at Execute)
- **Reuse our own code:** grep the repo (the concept / verb) before authoring — reuse > rewrite.
- **Catalog check (MANDATORY):** read ALL the `dry` skill's card shards
  (`.claude/skills/dry/cards-*.md`) + `docs/system/dry-registry.md` IN FULL. The
  `docs/system/dry-symbols/` shards are GREP-ON-DEMAND, never a full read (generated indexes,
  thousands of lines — owner 2026-07-30): grep the shards of the packages the plan CHANGES for
  the plan's concepts/new symbol names; read only the hits. The plan carries a ledger line
  "catalog checked: cards read <filenames>; symbol shards grepped: <queries>; nearest X, Y; why
  not reused" (or "reused: X") — without it the REUSE-CATALOG gate fails. RE-RUN the reuse probe
  (`uv run python -m tooling.dry.probe.reuse_probe "<concepts>"`) if Plan introduces ANY
  component/concept the design's probe report did not cover; the ledger line cites that report
  (or the re-run).
- **Relocation path-grep (MANDATORY when the phase moves / renames ANY file):** for EVERY file
  the phase moves, `grep -rn` its OLD path across the WHOLE repo — `tests/` AND source AND docs
  AND config (`.gitignore` / `.dockerignore` / Dockerfile). EVERY hit (incl. drift-locks reading
  a brain/spec by path, fixtures pointing at a built bundle, and tests that SKIP today so the
  stale ref is hidden) is a repoint the plan MUST list as a task/step. Undercounted test repoints
  are the top cause of a red Execute — enumerate them at Plan, do not let the executor discover
  them one red run at a time.
- **Cross-project DRY + design for extraction:** check whether another project already has this
  logic; at 2+ consumers (Rule of Three — the 3rd copy sharing the SAME reason to change) plan
  the EXTRACTION to `libs/` as a task — NO speculative `libs/` move. Otherwise write the NEW
  service behind a CLEAN interface in-project, so a later move is trivial.

## 4. Re-review the design — completeness
Against the design: "what did we miss — is EVERY outcome / branch / error path covered?" Close
every gap or open question NOW (ask the owner, one at a time) — leave NOTHING for the executor
to guess. If planning reveals the design ITSELF is wrong, STOP and return to Design — do not
patch around it.
- Re-review the feature's system spec / manager skill / brain — "what outcome did we miss?"
  (`spec-template.md` · `user-template.md` · `brain-template.md`, harden-skill).

## 5. Write the plan — `superpowers:writing-plans`
Invoke `superpowers:writing-plans` for its task structure, bite-sized TDD steps and
No-Placeholders discipline ONLY. Overridden by THIS cycle: the save path is
`docs/development/plans/<YYYY-MM-DD>-<feature>.md` (same `<feature>` slug as the design /
hand-off — never `docs/superpowers/plans/`); no superpowers executor header (subagents are
FORBIDDEN here — the executor is `dev-execute`); and NO end-of-plan "which approach?" question
(the Plan stage asks the owner NOTHING — the hand-off sets `NEXT: Execute`).
Plan for a ZERO-CONTEXT executor — every task names exact files, the test, the run
command, the expected output. NO placeholders ("TBD" / "handle errors" / "etc."). Structure:
- **Context briefing** — architecture + stack; links to design / rules to read FIRST; global
  constraints (exact limit values); the §2 skill audit trail (read / skip); out of scope.
- **Norms & Safeguards** — naming / logging / error conventions; invariants that must never break.
- **Clarify log** — every ambiguity → its resolution (must end with NOTHING open).
- **Task graph** — order by dependency; mark `[P]` truly-independent tasks.
- **Per task:** files (exact paths) · interfaces (consumes / produces, with signatures) ·
  TDD steps (failing test in full → run cmd → expect FAIL → minimal impl → run → expect PASS →
  commit cmd) · Definition of Done (observable, concrete example values) · risk / rollback.
- **Knowledge-sync task** (MANDATORY when the phase creates/changes feature behaviour): its
  steps ENUMERATE the doc-template invocations — which harden-skill template
  (`spec-template.md` · `user-template.md` · `brain-template.md`) syncs which file. A bare
  "sync the docs" step is a placeholder (proven fix-3 `3bce22c0`: the plan's sync task named
  no skills; the executor synced from memory).
- **Spec-coverage map** — requirement → task(s); no orphan requirement, no orphan task.

Shift-left — bake quality into each task so Post-work only CONFIRMS (does not repair):
- TYPING: name the types / Protocols / signatures (passes `mypy --strict` first time; no `Any`,
  no bare generics). Name the STRICT form for every new value in the plan itself: a closed
  string set → `StrEnum` / `Literal` (a bare `str` for a closed set is a DEFECT — proven
  conduit-1c Plan 2026-07-04: `doc_type`/`matched_on` shipped as `str` and the owner caught
  them); constant collections → `frozenset`; new data shapes → frozen dataclass
  (`slots=True`) in-process, Pydantic models at I/O boundaries; interfaces → `Protocol`;
  absence → `| None` — never sentinel strings.
- LINT: target the ruff families for the touched files (F E W I UP B C4 SIM RET PTH TC; +ANN/S).
  Any code SNIPPET embedded in the plan that the executor will copy verbatim must already satisfy
  the line-length limit (≤88 cols) — a long line copied from the plan becomes lint debt the task's
  own suite run won't catch (only `/lint` does).
- ERRORS: per task — exceptions raised (hierarchy slot), narrow catches, retry policy
  (backoff+jitter, transient-only) per outbound I/O, bilingual fallback + logger.exception.
- TESTS: per task name the test(s) at the right layer (unit / integration / E2E), happy AND
  failure path, edge cases parametrized; continuity/concurrency predicates: CONTINUITY-WIRING (§6).
- LOGGING: name the structured events (flow_run_id + *_started / *_completed).
- SECURITY: input validation, no SQL interpolation, secrets only in env.
- MIGRATIONS: backward-compatible (expand→migrate→contract; two deploys for rename/drop) +
  tested rollback.
- PERFORMANCE: explicit budget on perf-sensitive paths (≤500ms UI; no O(n²)).

## 6. Self-verify the WRITTEN plan — gate before handoff (§8 is FORBIDDEN until this passes)
Re-read the finished plan with fresh eyes (main context — no subagent); create ONE todo per item.
Nineteen items, CONSISTENCY through LINT-FORECAST — the full checklist lives in
[self-verify-items.md](self-verify-items.md) (load it now; work every item against the plan you
just wrote).

Fix every finding. Then append to the plan a `## Self-verify (gate — Plan)` block, one line per
item (ALL of the above — including OBSERVABILITY, ERROR-SURFACING, GROUND-TRUTH, CROSS-REFS,
RED-FIXTURES, PATH-PIN, BLAST-GREP, REUSE-CATALOG):
`- [x] CONSISTENCY: PASS — <proof>` or `- [N/A] CONSISTENCY: N/A — <reason>` (no item left
`- [ ]`). That block is the evidence the gate ran; without it — or missing any of the EIGHT named
gates (OBSERVABILITY / ERROR-SURFACING / GROUND-TRUTH / CROSS-REFS /
RED-FIXTURES / PATH-PIN / BLAST-GREP / REUSE-CATALOG) — the plan is incomplete and
§8 must not start (a commit hook — `.claude/hooks/require-selfverify.sh` — enforces BOTH that the
block is complete AND that all eight are present).

## 7. Test scope
`pytest tests/` — the one canonical command (`testing.md` §1; the enumerated fast subset is
retired).

## 8. Finish (FORBIDDEN until §6's PASS block exists in the plan)
- Confirm the `## Self-verify (gate — Plan)` block is present in the plan with every item PASS or
  N/A — if it is not, go back to §6.
- **Step ledger (BLOCKING) — write `docs/development/ledger.md`:** a `## Step ledger` with one
  line per step §1–§8 — `- [x] Step N: DONE — <evidence>` or `- [skip] Step N: SKIPPED —
  <reason>` (no `- [ ]` left); `git add docs/development/ledger.md` into the finish commit
  (the `dev-ledger-gate.sh` hook blocks the commit until the ledger is complete — it records
  accountability, not truthfulness). Every step line ALSO carries `look-back: <what did I
  re-check — did I call everything, what did I miss>` (D26; the ledger gate blocks a step
  without it). Step 2's line MUST name the skills read/skipped; Step 3's
  line MUST name the External-API ledger deps verified (which dep · which source).
- THEN UPDATE the phase hand-off (invoke `dev-hand-off`), set
  `NEXT: Execute`, update the backlog row, commit (pre-authorized — never ask), `/clear`.
