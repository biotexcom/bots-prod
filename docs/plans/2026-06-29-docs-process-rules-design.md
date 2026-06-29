# docs/ + process-rules restructure — design (repo restructure phase 3)

**Status:** Design (brainstorming) — awaiting owner review before Plan.
**Date:** 2026-06-29
**Sequence:** phase 3 of the repo restructure (after `libs/` reorg + `apps/` move). Independent of both — touches only `docs/` process artifacts + the governance rule files; no Python, no `libs/`/`apps/` paths.
**Scope:** (1) move the development PROCESS artifacts into `docs/development/`; (2) decompose the governance prose (currently duplicated across `CLAUDE.md` + `.claude/rules/development-plan.md`) into a thin always-loaded **route** + **on-demand per-stage** files so each session loads only what its stage needs; (3) extract the backlog tables into a freely-editable data file. **Pure docs/governance refactor — zero code, zero behaviour change.**
**Out of scope:** the spec-sync / English-skills / RU/UZ rule consolidation (its OWN later design — those rules STAY untouched in `CLAUDE.md` for this phase); brain specs → `ai/skills/` (ai phase); product/system specs (nobody moves them); `scripts/` (ai phase); `apps/`+`deployment/` (phase 2).

---

## 1. Goal & principle

`CLAUDE.md` (15.9 KB) + `.claude/rules/development-plan.md` (18.6 KB) are loaded **eagerly every session** (Claude Code natively loads `CLAUDE.md` + `.claude/rules/*.md`; `session-start.sh` does NOT — it only prints the date). They **duplicate** each other massively — the hand-off cycle, spec-sync, English-skills rules are written in BOTH (the «mirror of CLAUDE.md» notes). Half the weight is a copy, and the heavy per-stage cycle detail is paid on EVERY session even though a session only ever runs ONE stage.

**Principle — tiered loading.** Anything under `CLAUDE.md` / `.claude/rules/*.md` loads always; anything under `docs/` loads only when `Read`. So: keep a thin always-on **route**, push heavy per-stage detail under `docs/` (loaded on demand by the stage that needs it), and move the mutable backlog table out of the read-only rules into a data file.

**Evidence the tier works:** no `docs/**` file currently appears in-session as a project instruction — confirming `docs/` is NOT eager-loaded.

---

## 2. Locked decisions

- **3-tier layout** (below) — confirmed by owner.
- **The 5 per-stage instruction files are SKILLS** (`.claude/skills/dev-{design,plan,execute,post-work,hand-off}/SKILL.md`) — progressive disclosure (description ~100 tokens eager, body on invocation); explicit `/dev-<stage>` invocation ≈ 95% adherence vs ~70% for advisory prose. Confirmed against Claude Code 2026 docs: skills are the recommended home for procedural, situationally-invoked workflows. (Supersedes the earlier "plain files under `docs/`" choice.)
- **`process.md` is an eager RULE, not a skill** — it is the DISPATCHER; it MUST be in context to tell the session which `dev-*` skill to invoke (a skill cannot auto-launch itself).
- **`dev-hand-off` is a helper skill, not a 5th stage** — it carries the hand-off file's format + create/update/delete rules; all 4 stage skills reference it (DRY), since every stage ends by updating the ONE phase hand-off file.
- **Backlog → `docs/development/backlog.md`** (one FILE, not a folder — it is one table-set; a folder is YAGNI). Co-located with the `plans/`+`handoff/` it indexes.
- **Consequence — `.claude/rules/` becomes fully read-only.** Moving the backlog table out removes the current sole exception («the only allowed touch on `development-plan.md` is the backlog row»). After this phase, `.claude/rules/*` is never edited by the cycle.
- **`development-plan.md` is DISSOLVED** — its content splits into the route + stage files + `backlog.md`. No file by that name remains.
- **`notes/` is NOT created** — the two stray dev how-tos (`scripts/dev_local_bot_api.md`, `scripts/migrate_to_local_bot_api.md`) go to `deployment/dev/` in the apps phase, not here.
- **DEFERRED to the future spec-rule design (NOT this phase):** the spec-pair / English-skills / RU/UZ-table / drift-lock rules. They REMAIN in `CLAUDE.md` verbatim through this phase so nothing is lost; the later phase extracts them into `.claude/rules/specs.md`.

---

## 3. Target layout

```
CLAUDE.md                         # THIN — eager RULE (see §4.1)
.claude/rules/
  process.md                      # NEW — the route/dispatcher, eager RULE, ~30 lines (§4.2)
  {logging,handlers,database,middleware,error-handling,
   templates,timezone,testing,security,dependency-injection,
   dev-setup,main}.md             # UNCHANGED domain rules — stay eager
  development-plan.md             # DELETED (dissolved)
.claude/skills/                   # NEW — stage SKILLS (progressive disclosure; §4.3)
  dev-design/SKILL.md   dev-plan/SKILL.md   dev-execute/SKILL.md
  dev-post-work/SKILL.md   dev-hand-off/SKILL.md
docs/development/                 # NEW home for process DATA artifacts
  backlog.md                      # the tables (§4.4) — freely editable data
  plans/      <feature>-design.md · <feature>.md   (was docs/plans/, 376 files)
  handoff/    <phase>.md                            (was docs/handoff/)
docs/<project>/ … docs/<project>/system/ …         # product/brain specs — UNTOUCHED
```

Three buckets: **eager RULES** (`CLAUDE.md` + `process.md` + domain rules) · **SKILLS** (`.claude/skills/dev-*`, loaded on invocation) · **DATA** (`docs/development/*`, read on access).

---

## 4. Per-file content spec (the heart of this design)

### 4.1 `CLAUDE.md` (thin, eager)
KEEPS (clean prose, no cycle mechanics):
- Project identity — what Call Bot is + the surfaces (`call_bot/`, `potential/`, `webapp/`, conduit).
- Stack (Python 3.13, `uv`, `.env`/`.env.test`).
- Claude budget — the $200/mo Agent-SDK pool constraint.
- Monorepo boundaries + DRY (no cross-project imports; shared → `libs/`).
- «During development» pointers (architecture / async / bilingual / logging skills) — kept as short pointers.
- Git workflow (`master`/`main`, no direct commits to `main`).
- Pre-deploy gate (one line).
- Reference-paths map (updated to new homes).
- Markdown style.
- **ONE imperative pointer:** «Development process is governed by `.claude/rules/process.md` — follow it.»
REMOVES (moves out): the whole `## Development cycle`, `## Hand-off file`, and the cycle parts of `## Phase rules` (phase-completion, read-before-step).
TEMPORARILY RETAINS (deferred): the spec-sync / assistant-delivery=Skills / English-skills bullets — untouched until the spec-rule phase.

#### 4.1.1 FINAL `CLAUDE.md` content
The `## Spec sync` block stays VERBATIM from today's `CLAUDE.md` (shown as a placeholder — deferred
to the future `.claude/rules/specs.md` phase, untouched now). `<200`-line target lands only after
that phase extracts the spec rules; THIS phase removes the cycle / hand-off / phase / backlog bulk.

````markdown
# Call Bot

Telegram bot. Two surfaces: trainee dialing flow (`call_bot/`) + потенциальные pipeline (`potential/`). Webapp Mini App (`webapp/`).

## Stack
- Python 3.13+ (PEP 695 generics, modern type syntax). Dependencies via `uv`.
- `.env` mirrors prod; `.env.test` for local dev (`ENV=test`).
- Run: `ENV=test uvicorn main:create_app --factory --port 8080 --reload`
- Test: `pytest tests/call_bot tests/libs tests/potential` (~15s); full `pytest tests/`.
- Lint/types: `/lint` (ruff + mypy + PyCharm).

## Development process — MANDATORY
Every feature moves through **Design → Plan → Execute → Post-work**, each a FRESH `/clear`'d session.
**The cycle, hand-off rules, stage detail + backlog live in `.claude/rules/process.md` (the route) + the `dev-*` skills it invokes. At the START of every session, read `process.md` and follow it EXACTLY.**

## Rules, skills & config are owner-governed — IMPORTANT
You MUST NOT create or edit `CLAUDE.md`, any `.claude/rules/*`, any skill (`.claude/skills/*` and the global `~/.claude/skills/*`), `.claude/settings.json`, `.claude/hooks/*`, or `.claude/commands/*` WITHOUT the owner's EXPLICIT permission for that specific change — even when you spot a genuine improvement. Do NOT apply it yourself; these files get better ONLY through the owner.
**Actively notice & propose:** at ANY stage, if a rule/skill is unused, stale, contradictory, or could be improved so the rules are followed better, NOTE it and PROPOSE it to the owner at the END of that stage (with the hand-off). Propose — NEVER apply; wait for the owner's decision. Sole exception: an owner-authorized restructure phase (explicit sign-off).

## Claude budget — bot surfaces (since 2026-06-15)
Bot's Claude features (`claude -p` / Agent SDK — potential normalizer + QA assistant) bill from a SEPARATE **$200/mo credit (Max 20x, API rates)** — NOT the subscription weekly limit. Exhaustion stops the bot's Claude features till refresh (managers see «Лимит запросов»; bot keeps running). Any change raising per-question token draw → check the "Agent SDK" line in Usage after deploy (levers if burning fast: lean memory · extra-usage top-up · cap history length).

## During development — MANDATORY
- **Architecture** — read `python-layered-architecture` BEFORE layer boundaries / placement / new services.
- **Design patterns** — read `python-design-patterns` BEFORE new abstractions or class hierarchies.
- **Performance** — read `python-performance` BEFORE perf-sensitive code.
- **Database** — read `postgres-patterns` BEFORE SQL / query code.
- **Async** — `asyncio.gather` / `TaskGroup`; heavy work via `fire_and_forget_*`; trainee MUST NOT wait >500ms for any UI response.
- **Bilingual UI** — every trainee-facing string via `libs.i18n._t(ru, uz)` (hardcoded RU only for persisted enums, log names, exception messages, comments).
- **Structured logging** — every new/changed path MUST emit `structlog` events. Full rules: `.claude/rules/logging.md`.
- **Monorepo boundaries** — cross-project imports (`call_bot` ↔ `potential` ↔ `qa` ↔ `visa`) FORBIDDEN; shared → `libs/` (drift-locked).
- **DRY** — extract duplication (in-project → `common/`; across → `libs/`; rule of three).
- **Architecture up front** — scalable patterns from the start, NO speculative abstraction (YAGNI). Stack LOCKED: modular monolith, layered via Dishka, in-process — NO microservices / broker / CQRS without sign-off.

## Spec sync — MANDATORY
[SPEC SYNC + assistant-delivery + English-skills + RU/UZ-table blocks — kept VERBATIM from today's CLAUDE.md. DEFERRED: they move to `.claude/rules/specs.md` in a future phase; unchanged until then.]

## Pre-deploy gate — MANDATORY
Before `git merge master → main`, run code-quality audits via the slash commands. Fix every finding. No deploy without a clean audit.

## Git workflow
- `master` = dev (all work here). `main` = prod (deploy via `git merge master` → push).
- Direct commits to `main` FORBIDDEN. No feature branches. Rollback via `git revert` / `git reset`.
- **Commits & deploys:** only the dev cycle's OWN commits are pre-authorized (Execute checkpoint, Post-work fix, every stage's hand-off/backlog). Any OTHER commit, any PUSH, any DEPLOY → owner's explicit ask.

## Reference paths
- Dev-process route: `.claude/rules/process.md`; stage skills: `.claude/skills/dev-*`.
- Backlog: `docs/development/backlog.md`. Designs+plans: `docs/development/plans/`. Hand-offs: `docs/development/handoff/`.
- Business specs: `docs/call/`, `docs/potential/`, `docs/visa/`, `docs/webapp/`. Project rules (auto-loaded): `.claude/rules/*.md`.

## Markdown style
No blank lines between bullet items. One blank line before tables and headings only.
````

### 4.2 `.claude/rules/process.md` (route/dispatcher, eager RULE, ~30 lines) — FINAL content

```markdown
# Development Process — route (read FIRST, every session)

Thin, always-loaded spine of the dev cycle. Per-stage detail lives in a Skill,
loaded only when that stage runs — invoke it.

## Cycle (MANDATORY)
Every feature moves through four stages, each in a FRESH `/clear`'d session:
**Design → Plan → Execute → Post-work.**

## At session START (MANDATORY, in order)
1. Open the phase hand-off `docs/development/handoff/<phase>.md` (unsure which? list that dir).
   No hand-off yet → it's a NEW, un-seeded phase: read `docs/development/backlog.md`, then
   invoke `dev-design`. The hand-off is created WHEN Design completes (not before).
2. Read its `NEXT:` line → that is your stage.
3. Invoke the matching Skill below and follow it EXACTLY before acting.

## Stage → Skill
| Your stage | Invoke |
|---|---|
| Design | `dev-design` |
| Plan | `dev-plan` |
| Execute | `dev-execute` |
| Post-work | `dev-post-work` |

## At session END (MANDATORY)
Update the phase hand-off and its backlog row — at Post-work, DELETE them + seed the next phase
instead — then commit (pre-authorized — never ask) and `/clear`. For the exact create / update /
delete + integrity rules, invoke `dev-hand-off`.
Also surface to the owner any rule/skill improvement you noticed this stage (unused / stale /
contradictory / would-help-adherence) — PROPOSE it, never apply (see `CLAUDE.md` «owner-governed»).

## Where things live
- Backlog (pending work ONLY): `docs/development/backlog.md`
- Active designs + plans: `docs/development/plans/`
- Active hand-offs: `docs/development/handoff/`
- Lifecycle: design / plan / hand-off are EPHEMERAL — at a phase's Post-work, its
  plan + hand-off + backlog row are deleted; a design is deleted at its LAST phase's
  Post-work (multi-phase designs survive until every phase is done). Completed work
  = `git log` — no files kept.
- **Orphan sweep (keep the tree clean):** every file in `docs/development/plans/` +
  `docs/development/handoff/` MUST be reachable from a `backlog.md` row. A design / plan /
  hand-off with NO backlog row referencing it is an ORPHAN (its phase finished but the file
  was not deleted) → DELETE it; `git log` is the archive. Post-work runs this sweep; a fresh
  session may also delete any orphan it spots.

## Hard boundaries (MANDATORY)
- `.claude/rules/*`, `CLAUDE.md`, `.claude/settings.json`, `.claude/hooks/*` are READ-ONLY.
  The cycle edits ONLY `docs/development/**` (pre-authorized). Exception: an owner-authorized
  restructure phase may edit rules — by explicit owner sign-off only, never routine.
- Subagents FORBIDDEN for the WORK of Design / Plan / Execute (they summarize + lose detail) —
  author and self-review in main context. EXCEPTIONS: read-only RESEARCH agents at Design
  (`dev-design §3` Discover), and `/pr-review-toolkit:review-pr` at Post-work.
```

### 4.3 `.claude/skills/dev-*/SKILL.md` (stage SKILLS — body loads on invocation)
Each is a folder `.claude/skills/dev-<stage>/SKILL.md` with YAML frontmatter (`name`, a precise `description` that drives auto-discovery + names the stage) + the body below. Invoked by the route (`process.md`) at session start.
- **`dev-design`** — front-of-process chain: Triage (Cynefin) → Appetite (timebox) → Discover (MANDATORY research — prior-art / today's best-practice / pitfalls via owner-confirmed parallel agents) → Define (MADR) → Clarify → Brainstorm (`superpowers:brainstorming`, options only) → Decide (weighted matrix) → Grill (`pre-mortem` + red-team + inversion) → write design doc (fixed structure + self-review) → owner approval → CREATE the hand-off (`dev-hand-off`), `NEXT: Plan`, `/clear`. NO specs (deferred to the future specs phase). FULL content §4.3.2.
- **`dev-plan`** — read everything IN MAIN CONTEXT in full (subagents forbidden at Plan) → skill-checklist + **audit-trail** (read/skip with one-line proof, recorded in the plan doc; approach **A** — lean mandate, not a hardcoded list) → find best library + cross-project reuse/extract-to-`libs/` (no premature abstraction) → re-review design completeness → `superpowers:writing-plans` → `docs/development/plans/<date>-<feature>.md` (zero-context TDD tasks + shift-left: typing/lint/errors/tests/logging/security/migrations/perf baked in) → self-verify the written plan against the gate checklist → test-scope → finish `NEXT: Execute`. NO specs (decision A — stay in `CLAUDE.md` until the specs phase). FULL content §4.3.3.
- **`dev-execute`** — `superpowers:executing-plans` driver → per task: TDD (`superpowers:test-driven-development`) + write shift-left-clean (context7 + domain skill) → verify gate (`/lint` + `superpowers:verification-before-completion`; failures → `superpowers:systematic-debugging`) → checkpoint-commit (pre-authorized) → pre-hand-off self-audit (`tighten-types` + `try-except` on the diff) → finish `NEXT: Post-work`. Main context, NO subagents, all on `master`; hard-rule (unsure→ask) + ground-in-skills-not-memory. NO specs (decision A). FULL content §4.3.4.
- **`dev-post-work`** — STRICTLY SEQUENTIAL clean session, EVERY step BLOCKING (no skip / reorder / parallel): 0 verify-gate (`superpowers:verification-before-completion` — full suite green + anti-reward-hacking test-diff check) → 1 `/lint` → 2 conditional gates (`/db-audit` / `/mock-sync` / `/e2e` / `/perf` by what the diff touched) → 3 `/test-quality` → 4 `/audit` (incl. `pip-audit` dep-CVE + secret-scan) → 5 `/pr-review-toolkit:review-pr` (subagents — orthogonal reviewers, the ONLY step allowed; skip+report if unavailable) + process findings via `superpowers:receiving-code-review` (triage fix / push-back / defer) → 6 final verify → 7 `/commit` (post-work fixes only) → 8 close phase: DELETE plan + hand-off + backlog row (+ design at its LAST phase) + orphan sweep, then seed the next phase's hand-off if one exists; NO deploy. FULL content §4.3.5.
- **`dev-hand-off`** (helper, not a stage) — the full hand-off contract (currently the most-duplicated block): what a STRONG hand-off must carry (links, 4-stage checklist + commit hashes, WHAT/LOCKED decisions, SCOPE, READ-FIRST, GOTCHAS, precise `NEXT:`, OUT-of-scope); the action rules (create / update / delete, when, by whom, the grounded Post-work seed exception); the «write only what you have context for» rule; phase-switch rules. The 4 stage skills invoke this whenever they write/update a hand-off (DRY — one source).

#### 4.3.1 `dev-hand-off` — FINAL SKILL.md content

```markdown
---
name: dev-hand-off
description: Format and integrity rules for the per-phase hand-off file docs/development/handoff/<phase>.md. Invoke whenever you write or update a hand-off — at the end of every cycle stage — so the next session inherits a complete briefing plus every subtlety you discovered.
---

# Hand-off — write the phase briefing

## What it is (and why it matters)
- ONE file per phase: `docs/development/handoff/<phase>.md`. `<phase>` = the phase's kebab-case
  slug, SAME stem as its design doc (design `2026-06-29-docs-process-rules-design.md`
  → hand-off `docs-process-rules.md`).
- It is the COMPLETE briefing for the NEXT session: reading ONLY this file + the docs it links,
  that session does the next step without guessing.
- It must carry not just the skeleton but EVERY subtlety you discovered this session — gotchas,
  dead ends, decisions, "watch out for X". If you noticed it and did not write it, it is LOST at
  `/clear`. Add such notes the moment you learn them; never trust memory across `/clear`.
- A thin or vague hand-off is a DEFECT — it makes the next session hallucinate.

## The file — copy this template, fill EVERY field, delete the hints
```markdown
# Hand-off — <phase name>

**Backlog row:** `docs/development/backlog.md` → <section> → "<phase>".
**Design:** `docs/development/plans/<...>-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/<...>.md`  (or: — not written yet)

## Checklist
- [ ] Design · commit `<hash>`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
<one short paragraph: the goal>

## LOCKED decisions
- <decision already settled — never re-litigate> — <why>

## SCOPE of next step
<the concrete files / changes for the NEXT stage only>

## READ-FIRST
1. <exact doc / spec / source the next session must open, + why> (phase-specific, not generic)

## GOTCHAS
- <every trap, edge case, dead end, subtlety you hit or foresee>

## NEXT
<stage> — invoke `dev-<stage>` → <deliverable path>.

## OUT of scope
<what the next session must NOT touch>
```

## Updating at the end of a stage
Open the EXISTING file (do not recreate it):
- Tick the finished stage with its work-commit hash (see the hash rule below).
- Re-aim SCOPE / READ-FIRST / GOTCHAS / NEXT at the UPCOMING stage.
- Keep prior LOCKED decisions; append any new ones.
- Fold in everything you learned this session (especially GOTCHAS).
- Sync the backlog row's Status to the new `NEXT:`.

## Integrity rules (MANDATORY)
- Write ONLY what you have context for. Tick a stage ONLY if YOU completed it. Never invent
  progress or decisions.
- Commit hash = the stage's WORK commit. Commit the work FIRST, read its short hash, write it
  into the checklist, THEN commit the hand-off — never tick a hash you have not created yet.
- Keep the hand-off and its backlog row in SYNC — update BOTH together; the row's Status = the
  new `NEXT:`.
- These edits + their commits are PRE-AUTHORIZED — do them automatically, never ask.
- SEED exception (at Post-work, creating the NEXT phase's hand-off): fill Links / WHAT / SCOPE /
  READ-FIRST / NEXT from that phase's DESIGN + backlog row, and tick NO stage. This is grounded
  from existing docs — not invented progress.

## Not here (other skills own the TIMING)
WHEN to create (end of Design) → `dev-design`. WHEN to delete + seed the next phase (Post-work)
→ `dev-post-work`. This skill owns the FORMAT (including how a seeded hand-off looks) + integrity.
```

#### 4.3.2 `dev-design` — FINAL SKILL.md content

````markdown
---
name: dev-design
description: Run the Design stage of the dev cycle — frame the problem, choose an approach, pressure-test it, and write the design doc. Invoke at the start of a Design session (the phase hand-off's NEXT says Design, or it is a new un-seeded phase).
---

# Design — frame the problem, choose, pressure-test, write the doc

Run all steps in ONE session (no `/clear` between them — they share context).
SCALE every step to the problem (see Triage): a trivial change runs this in minutes; a big one
earns the full chain. Do NOT ritualize small work.
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess** a fact,
file, name, behaviour, or decision. Uncertainty is resolved by asking, not by assuming.

## 1. Triage — one line (Cynefin lens)
Is this TRIVIAL (obvious, one clear way) or NON-TRIVIAL?
- TRIVIAL → short path: Define (§4) + a one-paragraph approach → brief doc (§9) → finish (§11).
  Skip research / matrix / Grill (a purely mechanical change has nothing to research).
- NON-TRIVIAL → run the full chain below.

## 2. Appetite — set the timebox FIRST
Decide how much this problem is worth (a few hours / a day) BEFORE researching. That budget
caps Discover so it cannot balloon.

## 3. Discover — research (MANDATORY by default; timeboxed by the appetite)
Always research a design decision. Skip ONLY a purely mechanical change with ZERO design
decision (rename / typo / obvious one-liner) — and state why you skipped.
1. Draft the research questions across the standard angles:
   - Prior art / reuse: has someone built this? OSS / libraries / products to reuse or adapt?
   - Current best practice: the up-to-date recommended approach / API / pattern AS OF TODAY's
     date (use the session date — NEVER hardcode a year).
   - Pitfalls: what others report going wrong.
   - Our codebase (local): READ the related code + prior designs IN FULL — understand 100% how
     it works, never skim (misreading existing behaviour is the top cause of wrong designs).
     Find existing patterns to REUSE and duplication to EXTRACT to a shared module
     (`libs/` when 2+ projects use it; rule of three).
2. Show the OWNER the research plan (the questions + how many agents); get confirmation
   BEFORE launching.
3. Launch one agent per angle (parallel / background); each MUST cite sources.
4. Synthesize: what exists, how close, reuse-or-build; capture constraints (hard=must /
   soft=nice); tag each scale pressure FOUNDATIONAL (build the seam now) or SPECULATIVE
   (defer — YAGNI).
Depth (agent count / rounds) is capped by the appetite. Stop at the timebox; carry open
questions to Define.

## 4. Define — compress to one problem statement (MADR shape)
- Context: 2-3 sentences (or a question).
- Decision drivers: the qualities / constraints / forces (these become the scoring criteria).
- Success criteria: how we will know it worked.
- Out of scope: what we are NOT solving.

## 5. Clarify — resolve ambiguity BEFORE brainstorming
List every unclear / open point in the statement. Resolve each: ASK the owner (one question at a
time) or dig back into Discover. Never brainstorm on a fuzzy problem.

## 6. Brainstorm — generate options ONLY
The problem is already framed (§3-5) — do NOT re-run problem discovery. Invoke
`superpowers:brainstorming` solely for its solution work: propose 2-3 approaches to the DEFINED
problem and use its approval discipline. (Write the doc yourself per §9 — our path + structure.)

## 7. Decide — weighted matrix (when ≥3 options AND ≥4 criteria)
Criteria (from the decision drivers) + weights summing to 100, SET BEFORE scoring. Score each
option 1-5, multiply, sum, sensitivity-check the top weights. For a 2-option or one-dominant-
criterion call, skip the matrix — just state the reason.

## 8. Grill — pressure-test the CHOSEN option (before writing the doc)
Invoke `pre-mortem` (failure-imagination: "it is 3 months later and this failed — why?", ≥5 causes).
Then add:
- Red-team: argue as a hostile reviewer / future maintainer — "what happens when
  <concurrency / scale / bad input / partial failure>?"
- Inversion: what would guarantee failure? are we doing any of it?
For each risk: mitigate now / accept / defer. If something is unanswerable → loop back to
Define; do NOT proceed.

## 9. Write the design doc
Path: `docs/development/plans/<YYYY-MM-DD>-<feature>-design.md` (date = today; `<feature>` =
short kebab-case slug, reused as the hand-off filename stem). Structure:
```
# <feature> — design
## 1. Problem            (Define: context + drivers + success + out-of-scope)
## 2. Decision           (options + weighted matrix → chosen, with the "why")
## 3. Changes — overview  (TABLE: №, what changes, files)
## 4. Detail             (per change: 4.1, 4.2, 4.3 …)
## 5. Grill results      (pre-mortem / red-team findings + mitigations)
## 6. Self-review        (record that the self-review passed)
## 7. Out of scope
```
**MANDATORY: split big work into clear medium phases. A super-large monolithic design is
FORBIDDEN.** If §3 spans many independent changes, decompose into phases, design the FIRST,
and list the rest as follow-up phases.
**Decide architecture & placement explicitly** — module boundaries, where code lives, any NEW
package, and what is SHARED (2+ projects → `libs/`). Think the scaling path; read
`python-layered-architecture` + `python-design-patterns` BEFORE settling boundaries or new
abstractions. Scalable patterns up front (no later rewrite); NO speculative abstraction (YAGNI).
**PROPOSE the folder / package layout to the OWNER and get approval (research current
best-practice layouts per §3 BEFORE proposing). Never scaffold a folder/package unconfirmed —
Design only proposes; the structure is created later (Execute) per the approved plan.**
**Number everything** — all sections AND the §3 changes list (1, 2, 3 …). §3 is the completeness
gate: present that numbered overview to the OWNER FIRST ("anything missing?") before writing the
§4 detail, so nothing is dropped — then the owner reviews the full doc (§11) and can request a
change by section / item number.

## 10. Self-review (author-only, main context — no subagent; the §3 research agents are read-only discovery, never reviewers)
Check the doc for: duplication · bottlenecks (perf / contention / single point of failure) ·
ambiguous wording · contradictions between sections · scope (too big? → split into phases) ·
every outcome / edge case covered · unproven assumptions. Fix inline.

## 11. Finish
- Present the design doc to the OWNER; proceed ONLY after approval (revise + re-review if changes
  requested).
- Then CREATE the phase hand-off (invoke `dev-hand-off`), set `NEXT: Plan`, add/update the backlog
  row, commit (pre-authorized — never ask), `/clear`.
````

#### 4.3.3 `dev-plan` — FINAL SKILL.md content

````markdown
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
- `tighten-types` and `try-except` are EXECUTE-time audit commands (they edit + verify code) —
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

## 6. Self-verify the WRITTEN plan (gate — before handoff)
Re-read the finished plan yourself, with fresh eyes, against this checklist (main context — no
subagent):
- CONSISTENCY: every design decision → a task; terminology matches the design + existing code.
- COMPLETENESS: coverage map has no orphans; every branch / error has a task + test; nothing open.
- GRANULARITY: each task independently testable + reviewer-rejectable; no mega-step; no placeholder.
- DEPENDENCY: topological order valid; every `[P]` truly independent; two-deploy migrations split.
- TESTABILITY: each task states exact test + run cmd + expected output; tests pin the requirement.
- FRESH-EXECUTOR: a zero-context engineer could follow it without a question.
- SAFETY: each risky task has a rollback; irreversible actions flagged for a human checkpoint.
Fix every finding before handoff.

## 7. Test scope
Default `pytest tests/call_bot tests/libs tests/potential` (~15s); full `pytest tests/` when the
change is cross-cutting.

## 8. Finish
UPDATE the phase hand-off (invoke `dev-hand-off`), set `NEXT: Execute`, update the
backlog row, commit (pre-authorized — never ask), `/clear`.
````

#### 4.3.4 `dev-execute` — FINAL SKILL.md content

````markdown
---
name: dev-execute
description: Run the Execute stage — implement the approved plan task-by-task with TDD, verify every change, commit each green task. Invoke when the phase hand-off's NEXT says Execute.
---

# Execute — implement the plan task-by-task, TDD, verified

Runs in ONE main-context session. Subagents FORBIDDEN at Execute (house rule); all work on
`master` (no feature branches / worktrees).
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess** a fact,
file, name, behaviour, or decision. Ground every line in the plan + design + the actual code +
the relevant skill — never model memory.
**MANDATORY skills — INVOKE them, do NOT deliberate or skip** (the only judgement is WHEN each
fires per the steps, never WHETHER): `superpowers:executing-plans` (once — §1) ·
`superpowers:test-driven-development` (every task — §2) · `superpowers:verification-before-completion`
(every completion gate — §3) · `superpowers:systematic-debugging` (every failure/surprise — §3) ·
`/lint` (every task — §3) · `tighten-types` + `try-except` (end self-audit — §6) · `context7`
(any unfamiliar library / API — §2). Plus the domain skill for each file touched (the plan's skill list).

## 1. Start — `superpowers:executing-plans`
Load the plan, review it critically, build one todo per task. Check `git log` + the plan for
already-done tasks — NEVER redo completed work (the §4 checkpoint commits are your resume point).
Skip that skill's worktree / subagent / merge sub-steps — house rules.

## 2. Each task — TDD (`superpowers:test-driven-development`)
- RED: write ONE failing test for the behaviour; run it; confirm it fails for the RIGHT reason.
- GREEN: the MINIMAL code to pass (YAGNI — no extra features). Run the test → pass; run the
  suite (the plan's test-scope) → still green.
- REFACTOR: clean up while green; no new behaviour.
Write strict-typed / narrow-except / logged code AS YOU GO — per the plan's per-task shift-left
spec; read the relevant domain skill for the file you touch (the plan's skill list says which:
postgres / async / fastapi / structured-logging …). Unfamiliar library / API → `context7`
(current signatures, not memory).

## 3. Verify before claiming "done" (`superpowers:verification-before-completion`)
The completion GATE (distinct from the TDD loop's iterative runs):
- `/lint` the CHANGED files (ruff + mypy) → fix to green.
- Run the task's proving command FRESH + FULL; read output + exit code — claim done ONLY on that
  evidence, never "should pass". (TDD's RED step already proved the test catches the behaviour.)
- Any failure / surprise → `superpowers:systematic-debugging` (root cause FIRST; NEVER edit the
  test to go green; never guess-patch).

## 4. Checkpoint commit (pre-authorized — do NOT ask)
Commit each green task as a small, single-purpose commit. `git log` is the durable progress
ledger — it (plus the plan) is what you trust after a context compaction; re-running done tasks
is the costliest failure.

## 5. Divergence / scope
- Plan step wrong, or reality differs → STOP. Amend the PLAN first (say so, commit it), then the
  code — never drift silently. If the DESIGN itself is wrong → STOP, return to Design.
- Touching files the plan did NOT name (esp. config / deploy / deps / security) → STOP, confirm
  scope with the owner.

## 6. Pre-hand-off self-audit (once, on the whole diff)
Run the per-file audit commands over everything you changed: `tighten-types`, then `try-except`.
Re-run the suite → green; commit the cleanups. This is the shift-left pass so Post-work's
`/lint` → `/test-quality` → `/audit` CONFIRM rather than repair.

## 7. Finish
All tasks done and the suite green (from §6). Update the phase hand-off (`dev-hand-off`)
`NEXT: Post-work` + the backlog row, commit them (pre-authorized), `/clear`. Do NOT merge / PR
— the Post-work chain owns that.
````

#### 4.3.5 `dev-post-work` — FINAL SKILL.md content

````markdown
---
name: dev-post-work
description: Run the Post-work stage — the strict sequential quality gate that finishes a phase. Invoke when the phase hand-off's NEXT says Post-work.
---

# Post-work — the quality gate (strict · sequential · blocking)

Runs in ONE clean session AFTER `/clear` from Execute. Subagents are FORBIDDEN everywhere
EXCEPT step 5.
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess.** Ground
every verdict in the actual command output + the `main..HEAD` diff + the relevant skill — never
model memory.

**MANDATORY — run EVERY step, in THIS order. Skipping, reordering, or parallelising any step is
a defect; do NOT deliberate WHETHER to run a step — only act:**
`0 verify-gate → 1 /lint → 2 conditional gates → 3 /test-quality → 4 /audit →
5 /pr-review-toolkit:review-pr + receiving-code-review → 6 final verify → 7 /commit → 8 close phase`
Each step is **BLOCKING**: do not advance until it is green / every finding is resolved.

## 0. Verify-gate (`superpowers:verification-before-completion`) — BLOCKING
- Run the FULL suite `pytest tests/` → require 0 failures (drift-locks included). Red = STOP, fix first.
- Anti-reward-hacking: read the test diff `git diff main..HEAD -- tests/`. New tests for new
  behaviour are expected; a WEAKENED or DELETED assertion that exists only to make code pass is a
  defect → STOP, fix the CODE, never the test.

## 1. `/lint` — BLOCKING
ruff + mypy + PyCharm on the changed files → loop until all three are clean.

## 2. Conditional gates — run EACH whose trigger the diff matches (MANDATORY when triggered)
- migrations / repo / SQL touched → `/db-audit`
- a `bot.*` call or aiogram update-type added / changed → `/mock-sync`
- a feature flow added / changed → `/e2e`
- a hot path touched → `/perf` (advisory: record findings, fix only the real ones)
State which triggered and which did not — never skip silently.

## 3. `/test-quality` — BLOCKING
hypothesis property tests + manual mutation analysis on the changed services. A failing example
is fixed in PRODUCTION code, never by weakening the test.

## 4. `/audit` — BLOCKING on high-confidence findings
complexity + dead code + bandit + `pip-audit` (dependency CVEs) + secret-scan + `tighten-types` +
`try-except` + pre-mortem. BLOCK on high-confidence reachable issues (hardcoded secret, SQLi,
critical CVE); complexity / dead-code / advisory CVEs → fix or record WITH a reason.

## 5. `/pr-review-toolkit:review-pr` — subagents REQUIRED (the ONLY step that allows them)
Dispatch the orthogonal reviewers on the `main..HEAD` diff — code-reviewer · code-simplifier ·
silent-failure-hunter · type-design-analyzer · comment-analyzer · pr-test-analyzer — each owns
ONE dimension; do NOT average them into a vote. If subagents are UNAVAILABLE → SKIP this step and
REPORT it; NEVER fall back to a single-context self-review (confirmation bias).
Then process findings with `superpowers:receiving-code-review`: verify each against the codebase,
triage (fix / reasoned push-back / defer), implement one at a time and test each. No performative
agreement — push back with technical reasoning when a finding is wrong.

## 6. Final verify (`superpowers:verification-before-completion`) — BLOCKING
After ALL fixes from steps 1-5: re-run `pytest tests/` → green; re-run `/lint` on the changed
files → clean. Claim the phase done ONLY on this fresh evidence.

## 7. `/commit`
Commit the post-work FIXES (the changes from steps 1-6) — English conventional message, files by
name, never `.env` / secrets. Nothing changed → no-op. (Execute already committed the green code
task-by-task; this commits only what Post-work repaired.)

## 8. Close the phase (`dev-hand-off` owns the format)
- DELETE the finished phase's plan + its hand-off file + its backlog row. The DESIGN is deleted
  only when its LAST phase finishes (a design shared by several phases survives until all are
  done); `git log` is the archive — no files kept for completed work.
- Orphan sweep (per `process.md`): any file in `docs/development/plans/` or `handoff/` with NO
  backlog row referencing it → DELETE (its phase finished). A design / plan still referenced by a
  pending row (incl. a multi-phase design) is NOT an orphan.
- If a NEXT / continuation phase exists → SEED its hand-off (invoke `dev-hand-off`, `NEXT:` = its
  first undone stage) from its design + backlog row. If none → create nothing.
- Commit these deletions + the seed as a SEPARATE docs commit (pre-authorized — never ask).
- Do NOT deploy — deployment is a separate, owner-authorised step.
- Then `/clear` — the next phase starts in a fresh session.
````

### 4.4 `docs/development/backlog.md` (data)
- The per-area tables verbatim from today's `development-plan.md` §Backlog: `call_bot`, `potential`, `ad_telegram`, `ad_whatsapp`, `qa`, `infra`, `medtrack` (with their group headers/notes).
- **MIGRATE EVERY ROW — lose nothing.** When the Plan/Execute step writes `backlog.md`, it copies ALL pending rows (every area + its group headers + notes) out of `development-plan.md` §Backlog FIRST, verifies the new file is row-for-row complete, and only THEN deletes `development-plan.md`. A dropped row = lost planned work = defect.
- A 2-line header: «pending work only; completed phases live in `git log` (their design/plan files are deleted at Post-work — git log is the archive); row format = title · Status (`NEXT: <step> · hand-off: …`) · Design · Plan».
- Freely editable (under `docs/`). The cycle adds/updates/deletes rows here — no longer in a rules file.

#### 4.4.1 Verbatim rows to migrate (snapshot 2026-06-29 — lose NOTHING)
Execute drops EXACTLY this into `docs/development/backlog.md` (2-line header on top per §4.4),
re-pointing every path `docs/plans/` → `docs/development/plans/` and `docs/handoff/` →
`docs/development/handoff/` (the §6 file move). Verify row-for-row against `development-plan.md
§Backlog` BEFORE deleting that file. The `docs-process-rules` row deletes itself at THIS phase's
own Post-work; every other row carries over unchanged.

```markdown
## Backlog

### call_bot
| Phase | Status | Design | Plan |
|---|---|---|---|
| 83 — SIP cause codes (FAIL/18, FAIL/31, FAIL/65) + retry card + auto-trash | scoped | `docs/development/plans/2026-05-05-phase-83-design.md` | — |

### potential
| Phase | Status | Design | Plan |
|---|---|---|---|

### ad_telegram (public lead capture — 3 phases, AD1→AD2→AD3)
| Phase | Status | Design | Plan |
|---|---|---|---|

### ad_whatsapp (WhatsApp ad intake — 3 phases, W1→W2→W3)
| Phase | Status | Design | Plan |
|---|---|---|---|
| W2 — WhatsApp webhook intake + migration 011 + parked + WA badge | scoped | `docs/development/plans/2026-05-31-ad-whatsapp-w2-webhook-intake-design.md` | — |
| W3 — reconciliation poller (chakrahq API safety net) | scoped | `docs/development/plans/2026-05-31-ad-whatsapp-w3-poller-design.md` | — |

### qa (assistant MCP tools platform — umbrella concept: `docs/development/plans/2026-06-11-assistant-mcp-platform-design.md`; per-phase design at each Design step; order after MCP1 = owner's choice)
| Phase | Status | Design | Plan |
|---|---|---|---|
| MCP2 — Обзвон report (`report_obzvon` + 📊 menu entry; needs its own report spec first) | concept | umbrella §Phase 2 | — |
| MCP3 — Training: PDF guidebook (flow map + per-screen pages, RU/UZ, rebuilt on deploy) + live demo cards (`show_demo_card`, `demo:` namespace, production renderers) | concept | umbrella §Phase 3 | — |
| MCP4 — Owner logs: `query_logs` owner-ONLY tool + code→human dictionary from logging-events + "All strings" (drift-locked) + forbidden-list in owner prompt + log retention | concept | umbrella §Phase 4 | — |
| MCP5 — Advisor rules (deterministic next-step rules over the fold, collected from owner) + dynamic ❓-tab badge (`❓ Помощник · 2🟠 1🟡`) | concept | umbrella §Phase 5 | — |
| MCP6 — Advisor quality (Claude critique of notes/sequences, BATCHED nightly — Agent SDK budget guard) | concept | umbrella §Phase 6 | — |

### infra
| Phase | Status | Design | Plan |
|---|---|---|---|
| REPO-ARCH: libs/ reorg (layout A — core/llm/reporting; dissolve common/ + root files) | NEXT: Plan · hand-off: `docs/development/handoff/libs-reorg.md` | `docs/development/plans/2026-06-29-libs-reorg-design.md` | — |
| REPO-ARCH: apps/ move + deployment prod/dev split (next AFTER libs) | scoped | `docs/development/plans/2026-06-29-apps-move-design.md` | — |
| REPO-ARCH: docs/ + process-rules (tiered loading — thin CLAUDE.md + `process.md` route + on-demand stage skills; backlog→`docs/development/backlog.md`; dissolve development-plan.md) | NEXT: Plan · hand-off: `docs/development/handoff/docs-process-rules.md` | `docs/development/plans/2026-06-29-docs-process-rules-design.md` | — |
| SELFOPT — nightly self-optimization on a prod-clone (LAB), human PROD gate. FIRST build = Axis A only (logging-first + normalizer-brain testing: Langfuse + DeepEval/Opus 4.8 judge + GEPA). Code-health (Axis B = 100% code check) + product proposals (Axis C) + Splink identity-resolution parked in design §6. Build AFTER conduit is live. | concept | `docs/development/plans/2026-06-26-selfopt-design.md` | — |

### medtrack (medical conduit — SEPARATE projects `lab/` + `doctor/` (distinct entities) + `potential/` manager wiring; common machinery in `libs/`, no cross-project imports; re-sliced 2026-06-25 per design §0a)
Design doc = `docs/development/plans/2026-06-18-lab-system-unified-design.md` (cited as `design §X`); build spine = `docs/development/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (cited as `reuse`). Each phase runs its OWN Design→Plan→Execute→Post-work; the FINAL Execute task of each writes its spec PAIR (manager + system) + adds the project to `SKILL_PROJECTS` + events-catalog + logging-events.
| Phase | Status | Design | Plan |
|---|---|---|---|
| LAB3 — manager wiring 🧪: producer (passport vision, combined photo+date, send-to-lab), receive states (🟡/🟠/🔵/🟢/🔴 + deviations), reschedule/no-show via ✍️, Q&A (observers, native-reply, deliver), 💬 badge (3-row tab + list + card), board auto-cleanup, history via the normalizer | NEXT: Design · hand-off: `docs/development/handoff/lab3-manager-wiring.md` | design §4 + §5 + §4.7a | — |
| MED-DOC — doctor conduit (NEW `doctor/` project; 1st+2nd, one role-aware brain): doctor groups + topics, record-response (4 outcomes/2 buckets), set-program-gate (DIF/flight), send-to-doctor (auto when all-ours / manager-confirm when external), auto-transitions (collected→doctor, verdict→close), verdict = text in ▸ (no circles), donor routing | scoped | design §13 (§13.1/§13.8a) | — |
| MED-TREAT — treatment + purchase-control: ✍️ activation (timing), money (SELF/REIMBURSE/PREPAY), anti-fraud flags, closing gate, after-treatment loop | scoped | design §13.7/§13.7d + `docs/libs/normalizer/purchase-control.md` | — |
| MED-OTHER — «Другое» (re-take / outside consult): finish §13.10.3 design first (Б/А money, consult, after-treatment, 2nd-doctor screens), then build | concept | design §13.10 (§13.10.3) | — |
```

### 4.5 Tooling: `/audit` extension (the ONLY code/tool change in this phase)
`dev-post-work §4` references `pip-audit` + secret-scan, which `/audit` does not yet run. Fold a
small tooling task into THIS phase's Execute (owner-authorized — the only non-docs work here):
- Install `pip-audit` (dependency-CVE scan) + `gitleaks` (secret scan beyond bandit's in-`.py`
  hardcoded-secret check — covers `.env` / history / non-`.py`); pin in the dev dependency group.
- Verify both actually RUN on the LAB box (`pip-audit` against the lockfile; `gitleaks detect`).
- Edit `.claude/commands/audit.md` (read-only normally; permitted here by owner sign-off): add a
  step «Dependency CVEs (`pip-audit`)» (advisory — record, don't hard-block) and a step «Secret
  scan (`gitleaks`)» (BLOCKING — a leaked secret always stops the gate).
- Optional: a pre-commit hook for `gitleaks`.
- This task has its OWN acceptance (the two tools run + `/audit` invokes them) — separate from the
  docs-only grep/read-through acceptance (§10). Note it in the Plan.

## 5. Content-migration map (where each current block goes)

| Current location | Block | New home |
|---|---|---|
| `CLAUDE.md` | Development cycle (4 steps) | `process.md` (brief) + `dev-*` skills (detail) |
| `CLAUDE.md` | Hand-off file — MANDATORY | `dev-hand-off` skill |
| `CLAUDE.md` | Phase rules → phase-completion | `dev-post-work` skill |
| `CLAUDE.md` | Phase rules → read-before-step | `process.md` §"At session start" |
| `CLAUDE.md` | Phase rules → editing-rules-forbidden | `process.md` §"Hard boundaries" + thin CLAUDE.md |
| `CLAUDE.md` | spec-sync / assistant-delivery / English-skills | **STAY (deferred)** |
| `CLAUDE.md` | identity / stack / budget / `## During development` (architecture / design-patterns / performance / database / async / bilingual / structured-logging / monorepo / DRY / arch-up-front — kept as SHORT pointers) / git / pre-deploy / refs / md-style | **STAY (thin CLAUDE.md, §4.1.1)** |
| `development-plan.md` | Cycle | `process.md` + the `dev-*` skills |
| `development-plan.md` | Hand-off file | `dev-hand-off` skill |
| `development-plan.md` | Skill checklist + Audit trail | `dev-plan` skill |
| `development-plan.md` | Post-work (strict order) | `dev-post-work` skill |
| `development-plan.md` | Test scope | `dev-plan` + `dev-execute` skills |
| `development-plan.md` | Phase entry format / completion | `process.md` + `backlog.md` header |
| `development-plan.md` | Backlog tables | `docs/development/backlog.md` |
| `development-plan.md` | Persistent project rules | spec-style/English-skills → **STAY (deferred)**; budget/bilingual/state/behavioural-log → folded into thin `CLAUDE.md` pointers / existing domain rules (no duplication) |

De-duplication is the rule: each fact lands in EXACTLY ONE file; the «mirror of CLAUDE.md» copies are collapsed, not moved twice.

**Split-not-wholesale GOTCHA (read before slimming `CLAUDE.md`):** today's `## Phase rules` section INTERLEAVES keep with remove. KEEP (deferred): spec-sync / assistant-delivery / English-skills. MOVE OUT: editing-rules-forbidden (→ thin CLAUDE.md «owner-governed» + `process.md` Hard boundaries), phase-completion (→ `dev-post-work`), read-before-step (→ `process.md`). Migrate bullet-by-bullet — NEVER move the section wholesale. The FINAL thin-CLAUDE.md text is **§4.1.1**: take it verbatim and paste today's spec-sync / assistant-delivery / English-skills blocks unchanged into its `## Spec sync` placeholder. Likewise the backlog body is **§4.4.1** and the `/audit` tooling task is **§4.5**.

## 6. File moves (process artifacts)

| From | To |
|---|---|
| `docs/plans/` (376 `.md`) | `docs/development/plans/` |
| `docs/handoff/` (`<phase>.md`) | `docs/development/handoff/` |
| (new) | `.claude/skills/dev-{design,plan,execute,post-work,hand-off}/SKILL.md` |
| (new) | `docs/development/backlog.md` |
| `.claude/rules/development-plan.md` | DELETED |
| (new) | `.claude/rules/process.md` (route/dispatcher) |

`git mv` preserves history. The two stray `scripts/*.md` dev how-tos are NOT handled here (→ `deployment/dev/`, apps phase).

## 7. Path-citation rewrites

`docs/plans` / `docs/handoff` are cited in exactly **2 files** (grep 2026-06-29): `CLAUDE.md` + `.claude/rules/development-plan.md` — both are rewritten/dissolved here anyway. Also rewrite any in-repo doc that links them (the in-flight hand-off files themselves, design docs that reference sibling plans). Acceptance greps `docs/plans/` / `docs/handoff/` / `development-plan.md` → 0 stale references outside `docs/development/` and historical commit text.

The in-flight hand-offs (`libs-reorg.md`, `lab3-manager-wiring.md`) + their backlog rows move with the rest; their internal links re-point to `docs/development/…`.

## 8. Loading model (researched 2026-06-29 against Claude Code docs)

Confirmed by the claude-code-guide research:
1. Claude Code eager-loads `CLAUDE.md` + `.claude/rules/*.md` (native; `session-start.sh` does not — it only prints the date). Path-scoped rules (`paths:` frontmatter) and eager `@path` imports exist (noted for a future domain-rule slimming — out of scope here).
2. `docs/**` is NOT eager-loaded (evidenced — no `docs/` file is ever in-session).
3. **Skills** = progressive disclosure: the `description` (~100 tokens) loads at session start; the SKILL.md body loads only on invocation. Explicit `/dev-<stage>` invocation ≈ 95% adherence; description-driven auto-invocation ≈ 70%. → the route MANDATES explicit invocation.
4. Instructions are ~70% advisory; 100%-must actions belong in HOOKS (we already have `block-git-push.sh`). The process files use imperative MANDATORY/FORBIDDEN phrasing + consequences; truly non-negotiable gates stay hook-enforced.
No code depends on any of this — pure loading behaviour.

## 9. Risks / gotchas

- **We rewrite the cycle rules while using them.** The hand-off cycle is governed by the very files being moved. Mitigation: do it in ONE Execute pass, and the NEW `process.md` + the `dev-*` skills must be self-consistent and complete before deleting `development-plan.md`. A fresh session reading only `process.md` must be able to run any stage.
- **No fact lost in de-dup.** Because content is duplicated today, the migration must verify every MANDATORY clause survives in exactly one new home (checklist in the plan: enumerate each current bullet → new file).
- **Rule edits are pre-authorized for THIS phase** (owner-authorized restructure). After it, `.claude/rules/*` is read-only again.
- **Deferred spec rules must stay valid** — leaving them in `CLAUDE.md` is intentional; do not orphan or half-move them.
- **Hand-off discipline during transition** — this phase's OWN hand-off + backlog row follow the CURRENT paths until the move lands, then flip to `docs/development/`.

## 10. Acceptance

- A fresh session, reading only the EAGER tier (thin `CLAUDE.md` + `process.md` + domain rules), can correctly start ANY stage by following the route to invoke the right `dev-*` skill.
- Every MANDATORY clause from today's `CLAUDE.md` + `development-plan.md` exists in exactly one new home (no loss, no duplication) — verified by a migration checklist.
- `docs/development/{plans,handoff}/` + `backlog.md` + `.claude/skills/dev-*/` populated; `docs/plans/` + `docs/handoff/` + `.claude/rules/development-plan.md` gone.
- Grep: no stale `docs/plans/` / `docs/handoff/` / `development-plan.md` references outside `docs/development/` (and git history).
- `.claude/rules/` contains no file the cycle needs to edit (backlog lives under `docs/`).
- Eager per-session governance weight drops materially (thin `CLAUDE.md` + ~30-line `process.md` vs today's ~34 KB pair).

## 11. Out of scope (explicit)

Spec-sync / English-skills / RU/UZ-table / drift-lock rule consolidation into `.claude/rules/specs.md` (its OWN later design — stays in `CLAUDE.md` here) · brain specs → `ai/skills/` (ai phase) · product & system specs (untouched) · `scripts/` (ai phase) · `apps/`+`deployment/` (phase 2) · the two stray `scripts/*.md` dev how-tos (→ `deployment/dev/`, apps phase) · any code or behaviour change · path-scoping the 12 domain rules (a future slimming, not now).
