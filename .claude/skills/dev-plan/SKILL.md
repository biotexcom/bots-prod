---
name: dev-plan
description: Run the Plan stage of the dev cycle — read everything in full, weigh the skills, study the codebase for reuse, then write a zero-context TDD plan and self-verify it before handoff. Invoke when the phase hand-off's NEXT says Plan.
---

# Plan — turn an approved design into a zero-context, verified TDD plan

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
- ALWAYS READ IN FULL (apply to ~every code change here, and the project's own rules mandate
  them): `python-idioms` (how every line is written), `error-handling-patterns` (every path has
  error / except concerns + the handler matrix), `structured-logging` (logging.md mandates 100%
  behavioural capture on EVERY new code path — drift-locked), `python-testing-strategies` (TDD —
  every task writes tests).
- MANDATORY by File Map (MUST read in full when the change touches that topic; skip only with
  proof the topic is absent): `python-layered-architecture`
  (new modules / layer placement), `python-design-patterns` (new abstraction / class / service),
  `async-python-patterns` (TaskGroup / background / blocking / cancellation), `telegram-features`
  (bot handlers / keyboards / FSM / webhooks), `postgres-patterns` (SQL / migrations),
  `redis-patterns` (Redis state), `fastapi-patterns` (api/ routes), `test-quality` (complex
  business logic — its own "when NOT" excludes thin CRUD / handlers / repos), `python-performance`
  (perf-sensitive / hot paths), `docker-patterns` + `docker-networking-images` (deployment /
  compose) — and ANY other relevant skill.
- `context7` — trigger: whenever a task NAMES a library / external API → verify its CURRENT API (§3).
- `tighten-types` and `try-except` are EXECUTE-time audit skills (they edit + verify code) —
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
- **Reuse our own code:** grep the repo (the concept / verb) before authoring — reuse > rewrite.
- **Relocation path-grep (MANDATORY when the phase moves / renames ANY file):** for EVERY file
  the phase moves, `grep -rn` its OLD path across the WHOLE repo — `tests/` AND source AND docs
  AND config (`.gitignore` / `.dockerignore` / Dockerfile). EVERY hit (incl. drift-locks reading
  a brain/spec by path, fixtures pointing at a built bundle, and tests that SKIP today so the
  stale ref is hidden) is a repoint the plan MUST list as a task/step. Undercounted test repoints
  are the top cause of a red Execute — enumerate them at Plan, do not let the executor discover
  them one red run at a time.
- **Cross-project DRY scan:** check whether another project already has this logic. If 2+
  projects now need it (Rule of Three — the 3rd copy sharing the SAME reason to change), plan
  the EXTRACTION to `libs/` as a task. NO premature abstraction (no speculative `libs/` move).
- **Design for extraction:** write a NEW service behind a CLEAN interface so moving it to
  `libs/` later is trivial — but keep it in-project until a 2nd consumer actually exists.

## 4. Re-review the design — completeness
Against the design: "what did we miss — is EVERY outcome / branch / error path covered?" Close
every gap or open question NOW (ask the owner, one at a time) — leave NOTHING for the executor
to guess. If planning reveals the design ITSELF is wrong, STOP and return to Design — do not
patch around it.

## 5. Write the plan — `superpowers:writing-plans`
Invoke `superpowers:writing-plans`; write to
`docs/development/plans/<YYYY-MM-DD>-<feature>.md` (same `<feature>` slug as the design /
hand-off). Plan for a ZERO-CONTEXT executor — every task names exact files, the test, the run
command, the expected output. NO placeholders ("TBD" / "handle errors" / "etc."). Structure:
- **Context briefing** — architecture + stack; links to design / rules to read FIRST; global
  constraints (exact limit values); the §2 skill audit trail (read / skip); out of scope.
- **Norms & Safeguards** — naming / logging / error conventions; invariants that must never break.
- **Clarify log** — every ambiguity → its resolution (must end with NOTHING open).
- **Task graph** — order by dependency; mark `[P]` truly-independent tasks.
- **Per task:** files (exact paths) · interfaces (consumes / produces, with signatures) ·
  TDD steps (failing test in full → run cmd → expect FAIL → minimal impl → run → expect PASS →
  commit cmd) · Definition of Done (observable, concrete example values) · risk / rollback.
- **Spec-coverage map** — requirement → task(s); no orphan requirement, no orphan task.

Shift-left — bake quality into each task so Post-work only CONFIRMS (does not repair):
- TYPING: name the types / Protocols / signatures (passes `mypy --strict` first time; no `Any`,
  no bare generics).
- LINT: target the ruff families for the touched files (F E W I UP B C4 SIM RET PTH TC; +ANN/S).
- ERRORS: per task — which exceptions it raises (hierarchy slot), narrow catches, retry policy
  (backoff+jitter, transient-only) per outbound I/O, bilingual fallback + logger.exception
  (no silent failure).
- TESTS: per task name the test(s) at the right layer (unit / integration / E2E), happy AND
  failure path, edge cases parametrized.
- LOGGING: name the structured events (flow_run_id + *_started / *_completed).
- SECURITY: input validation, no SQL interpolation, secrets only in env.
- MIGRATIONS: backward-compatible (expand→migrate→contract; two deploys for rename/drop) +
  tested rollback.
- PERFORMANCE: explicit budget on perf-sensitive paths (≤500ms UI; no O(n²)).

## 6. Self-verify the WRITTEN plan — BLOCKING GATE (the plan is NOT done until this passes)
**Why this gate exists:** a Plan that skips self-verify ships plan↔design↔code drift straight
into Execute, where it is far costlier to find and fix. So this gate is on the critical path:
**writing the hand-off (§8) is FORBIDDEN until this gate's PASS block exists in the plan doc.**
**Violating the letter of this gate is violating its spirit** — "I checked it in my head" does
not count; the block below is the only evidence that counts.

FIRST — create ONE todo per checklist item below, before doing anything else in this section
(the unchecked todos are your visible proof you did not skip). Then verify each, against the
finished plan, with fresh eyes (main context — no subagent):
- [ ] CONSISTENCY — every design decision → a task; terminology matches the design + existing code.
- [ ] COMPLETENESS — coverage map has no orphans; every branch / error has a task + test; nothing open.
- [ ] GRANULARITY — each task independently testable + reviewer-rejectable; no mega-step; no placeholder.
- [ ] DEPENDENCY — topological order valid; every `[P]` truly independent; two-deploy migrations split.
- [ ] TESTABILITY — each task states exact test + run cmd + expected output; tests pin the requirement.
- [ ] FRESH-EXECUTOR — a zero-context engineer could follow it without a question.
- [ ] SAFETY — each risky task has a rollback; irreversible actions flagged for a human checkpoint.
- [ ] RELOCATIONS — every moved/renamed path was grepped repo-wide (§3) and EVERY hit has a repoint
  task — no test/fixture/drift-lock/config left pointing at an old path.

**ARTIFACT (required) — append to the plan doc a `## Self-verify (gate — Plan)` block**, one line
per item: `- [x] CONSISTENCY: PASS — <one-line proof>` OR `- [N/A] CONSISTENCY: N/A — <reason>`.
No item may stay `- [ ]`. Fix every finding in the plan BEFORE writing its line. The block IS the
evidence the gate ran; a plan without it is INCOMPLETE and §8 must not start.

**Red flags — STOP, you are about to skip the gate:**
| Excuse | Reality |
|---|---|
| "The plan obviously looks right" | Obvious plans hide the most drift — run all items anyway. |
| "I'll verify while writing the hand-off" | No — the gate runs to completion BEFORE §8. |
| "Only some items apply here" | Output N/A + a one-line reason per item — never silently drop one. |
| "I'm confident, skip the block" | Confidence ≠ evidence. The PASS block is the evidence. |

**Flow:** write plan (§5) → run THIS gate → all items PASS or N/A? → **no:** fix the plan & re-run
→ **yes:** write the `## Self-verify (gate — Plan)` block, THEN proceed to §8.

## 7. Test scope
Default `pytest tests/call_bot tests/libs tests/potential` (~15s); full `pytest tests/` when the
change is cross-cutting.

## 8. Finish (FORBIDDEN until §6's PASS block exists in the plan)
Confirm the `## Self-verify (gate — Plan)` block is present in the plan with every item PASS or
N/A — if it is not, go back to §6. THEN UPDATE the phase hand-off (invoke `dev-hand-off`), set
`NEXT: Execute`, update the backlog row, commit (pre-authorized — never ask), `/clear`.
