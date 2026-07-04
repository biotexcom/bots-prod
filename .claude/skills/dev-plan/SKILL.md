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
errors + retry + limits), not just the happy path. Spend the tokens — verification is cheap next to
a red Execute or a prod incident. A fact may be left for an Execute "verify hook" ONLY when it is
genuinely unverifiable at Plan (e.g. a signature in a not-yet-installed package) — and then it is
EXPLICITLY flagged, never a silent default. The §6 GROUND-TRUTH gate enforces this.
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
- **External-API verification ledger (MANDATORY per §2 LAW).** For EVERY named library / SDK / API /
  external tool the plan touches, the plan MUST carry a filled ledger, each line PROVEN via
  `context7` / web / the installed package (cite the source), NOT memory:
  - [ ] constructor / client + every config knob we actually set
  - [ ] the call — sync / async signature
  - [ ] errors module — the exception classes, and WHICH are retryable (codes / types)
  - [ ] native retry / backoff the SDK already provides — reuse it, don't hand-roll what it does
  - [ ] structured-output / schema limits (nesting, enums, size) — and the fallback if it rejects
  - [ ] EVERY named dep, not only the primary one (client + eval / judge / adapter — each)
  Under-verifying here (checking only the happy path) is the recurring defect the GROUND-TRUTH gate
  (§6) blocks. Defer a line to Execute ONLY if unverifiable at Plan, and flag it explicitly.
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
- Re-review the feature's system spec / manager skill / brain — "what outcome did we miss?"
  (`dev-system-spec` · `dev-manager-skill` · `dev-ai-brain`).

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

## 6. Self-verify the WRITTEN plan — gate before handoff (§8 is FORBIDDEN until this passes)
Re-read the finished plan with fresh eyes (main context — no subagent); create ONE todo per item:
- CONSISTENCY: every design decision → a task; terminology matches the design + existing code.
- COMPLETENESS: coverage map has no orphans; every branch / error has a task + test; nothing open.
- GRANULARITY: each task independently testable + reviewer-rejectable; no mega-step; no placeholder.
- DEPENDENCY: topological order valid; every `[P]` truly independent; two-deploy migrations split.
- TESTABILITY: each task states exact test + run cmd + expected output; tests pin the requirement.
- FRESH-EXECUTOR: a zero-context engineer could follow it without a question.
- SAFETY: each risky task has a rollback; irreversible actions flagged for a human checkpoint.
- RELOCATIONS: every moved/renamed path was grepped repo-wide (§3) and EVERY hit has a repoint
  task — no test/fixture/drift-lock/config left pointing at an old path.
- OBSERVABILITY: every new/changed path emits VERBOSE structured events — start / each step /
  decision / complete / fail, with a correlating id; INFO on prod, full payloads at DEBUG — so a dev
  can reconstruct a run on BOTH prod and dev and pinpoint a failure. «Много логинга не бывает»
  (`structured-logging` / `logging.md`).
- ERROR-SURFACING: every prod-reachable error path forwards to the Telegram error topic
  (`logger.error` → `TelegramErrorHandler`); a tool running OUTSIDE the bot process attaches the
  handler itself. No silent failure; a bilingual user-facing fallback where a user is waiting
  (`error-handling.md` §3 / `logging.md` §5).
- GROUND-TRUTH: every external / volatile fact (library API, error classes, retry, schema limits,
  CLI / config format, versions, pricing) is PROVEN against a CURRENT source (`context7` / web /
  installed package) WITH the source cited — never memory; the §3 External-API ledger is filled for
  EVERY named dep across the WHOLE surface (errors + retry + limits), not just happy-path; nothing is
  deferred to Execute without an explicit "unverifiable-at-Plan" flag.
- CROSS-REFS: after the FINAL task numbering, grep the finished doc for EVERY internal
  pointer (`Task N`, `§N`, clarify-log ids) and verify each one points at the intended
  target. Renumbering tasks mid-writing leaves stale pointers that send the executor into
  the WRONG task (proven conduit-1c Plan 2026-07-04: 11 stale `Task N` refs survived the
  first self-verify pass).
- RED-FIXTURES: every TDD fixture the plan claims will FAIL against EXISTING behaviour is
  PROVEN red by actually RUNNING a probe against the live code at Plan time (a one-liner
  `uv run python` / targeted pytest). "New module → ImportError" cases are exempt
  (trivially red). An already-green "failing" fixture teaches the executor a false lesson
  and voids the TDD step (proven same day: the parser-recovery fixtures already passed).
- PATH-PIN: every path the plan cites (source, test, doc, fixture) is verified to EXIST
  (`ls`/glob) OR explicitly marked «created by Task N». Unpinned paths send the executor
  guessing (proven conduit-1c Plan 2026-07-04: 3 unpinned paths survived the first pass).
- BLAST-GREP: any task that adds a DI dependency or changes a container graph enumerates ALL
  construction sites found by grep (`make_async_container`, container test fixtures) — every
  site gets a task line (proven conduit-1b Execute discovery C3b: two un-enumerated container
  test files raised `GraphMissingFactoryError`).

Fix every finding. Then append to the plan a `## Self-verify (gate — Plan)` block, one line per
item (ALL of the above — including OBSERVABILITY, ERROR-SURFACING, GROUND-TRUTH, CROSS-REFS,
RED-FIXTURES, PATH-PIN, BLAST-GREP), PLUS a GEMINI-REVIEW line (below):
`- [x] CONSISTENCY: PASS — <proof>` or `- [N/A] CONSISTENCY: N/A — <reason>` (no item left
`- [ ]`). That block is the evidence the gate ran; without it — or missing any of the EIGHT named
gates (OBSERVABILITY / ERROR-SURFACING / GROUND-TRUTH / GEMINI-REVIEW / CROSS-REFS /
RED-FIXTURES / PATH-PIN / BLAST-GREP) — the plan is incomplete and
§8 must not start (a commit hook — `.claude/hooks/require-selfverify.sh` — enforces BOTH that the
block is complete AND that all eight are present).

Cross-vendor Gemini review — MANDATORY for a NON-TRIVIAL phase (per §1 triage; a TRIVIAL change may
SKIP with a recorded reason). Run it ONCE at the END of self-review, BEFORE the hand-off — NEVER
defer it to Execute:
  1. Call the `gemini_review` MCP tool with FULL-FIDELITY input, VERBATIM — never a summary. A
     paraphrase drops the exact wording where rule violations live AND invents phantom asymmetries
     (proven conduit-1a Plan 2026-07-03: a condensed plan produced a false "ambiguous column"
     finding + a weaker run). Pass: the ENTIRE plan doc text; the VERBATIM text of every
     `.claude/rules/*` the plan touches (DI / error-handling / logging / database / testing …); the
     diff since the phase-start commit; and your honest self-review (INCLUDING anything you
     "accepted but have not yet applied" — the reviewer cross-checks claims against the doc). Input
     fidelity IS the lever: the same reviewer on a summary finds ~1 real issue of 4; on the full
     verbatim doc + rules it finds them all.
  2. VERIFY every returned finding by re-reading the cited source: keep it only if its
     evidence_quote actually checks out (confirmed); drop the rest (refuted); mark genuinely
     uncertain ones needs-owner. Trust evidence, never eloquence.
  3. Surface to the owner ONLY confirmed findings + genuine disagreements, with your
     recommendation. NEVER auto-apply.
  4. If the tool is unavailable / errors / the budget is exhausted: record the SKIP + reason and
     continue — review NEVER blocks the phase.
Record the outcome in the Self-verify block as EITHER
`- [x] GEMINI-REVIEW: ran on full verbatim plan+rules — <N confirmed / M refuted>; cost row in gemini-costs.csv`
OR `- [skip] GEMINI-REVIEW: SKIPPED — <trivial per triage / tool down / budget exhausted>`.
Cost is real but tiny: **~USD 0.06 (small plan) … ~USD 0.40 (large plan, full verbatim
input)**; ONE run. (Written as "USD", not a dollar sign + digit — a literal `$0` in skill
text gets variable-substituted by the skill launcher at invocation and renders as garbage.)
Each call appends a row to docs/development/gemini-costs.csv.

## 7. Test scope
Default to the fast per-project test subset (~15s); use the full `pytest tests/` when the
change is cross-cutting.

## 8. Finish (FORBIDDEN until §6's PASS block exists in the plan)
- Confirm the `## Self-verify (gate — Plan)` block is present in the plan with every item PASS or
  N/A — if it is not, go back to §6.
- **Step ledger (BLOCKING) — write `docs/development/ledger.md`:** a `## Step ledger` with one
  line per step §1–§8 — `- [x] Step N: DONE — <evidence>` or `- [skip] Step N: SKIPPED —
  <reason>` (no `- [ ]` left); `git add docs/development/ledger.md` into the finish commit
  (the `dev-ledger-gate.sh` hook blocks the commit until the ledger is complete — it records
  accountability, not truthfulness). Step 2's line MUST name the skills read/skipped; Step 3's
  line MUST name the External-API ledger deps verified (which dep · which source).
- THEN UPDATE the phase hand-off (invoke `dev-hand-off`), set
  `NEXT: Execute`, update the backlog row, commit (pre-authorized — never ask), `/clear`.
