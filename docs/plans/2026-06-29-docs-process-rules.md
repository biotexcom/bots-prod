# docs/ + process-rules restructure — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Subagents are FORBIDDEN at Execute (house rule) — work in main context on `master`.

**Goal:** Decompose the duplicated `CLAUDE.md` + `.claude/rules/development-plan.md` governance into a thin always-loaded route (`process.md`) + on-demand stage skills (`.claude/skills/dev-*`), move process DATA (`plans/`, `handoff/`, new `backlog.md`) under `docs/development/`, and dissolve `development-plan.md` — losing zero MANDATORY rules and breaking zero working code.

**Architecture:** Three buckets — **EAGER RULES** (thin `CLAUDE.md` + new `process.md` dispatcher + unchanged domain rules), **SKILLS** (`.claude/skills/dev-{design,plan,execute,post-work,hand-off}/SKILL.md`, body loads only on invocation), **DATA** (`docs/development/{backlog.md,plans/,handoff/}`, read on access). All per-file content is fully specified in the design — this plan only sequences the moves, locks the atomicity, and adds the live-state safeguards.

**Tech Stack:** Markdown + git only. **One** tooling change (the `/audit` extension: `pip-audit` + `gitleaks` + edit `.claude/commands/audit.md`). No Python, no behaviour change.

**Design (READ FIRST):** `docs/plans/2026-06-29-docs-process-rules-design.md` — per-file content §4 (CLAUDE.md §4.1.1 · process.md §4.2 · skills §4.3.1-§4.3.5 · backlog §4.4.1 · /audit §4.5), migration map §5, moves §6, citations §7, loading model §8, risks §9, acceptance §10.
**Hand-off:** `docs/handoff/docs-process-rules.md` (moves to `docs/development/handoff/` in Task 1).

## Global Constraints

- **No pytest target — this is a docs/governance refactor.** Acceptance = `grep` checks + a fresh-session read-through (design §10), NOT a test suite. The ONE exception (the `/audit` tooling task, Task 6) has its own tool-runs-green acceptance.
- **VERBATIM from the design.** `process.md` (§4.2), each `dev-*/SKILL.md` (§4.3.1-§4.3.5), and the thin `CLAUDE.md` skeleton (§4.1.1) are pasted EXACTLY as the design gives them. Do NOT paraphrase, reorder, or "improve" them — the design text is owner-approved. NEVER invent a line.
- **ATOMICITY (design §9, hand-off ATOMICITY).** The new route `process.md` and the deletion of `development-plan.md` MUST land in the SAME commit (Task 4). No committed state may have BOTH the new route AND the old monolith eagerly loaded — that is a dual-route = conflicting cycle (a defect). A fresh session reading only `process.md` must be able to run any stage before `development-plan.md` is gone.
- **DE-DUP, one home.** Content is duplicated across `CLAUDE.md` + `development-plan.md` today (the «mirror of CLAUDE.md» notes). Each MANDATORY fact lands in EXACTLY ONE new home — never moved twice. The migration checklist (below) is the completeness gate.
- **SPLIT-NOT-WHOLESALE (design §5 GOTCHA).** Today's `## Phase rules` interleaves KEEP (spec-sync / assistant-delivery / English-skills → STAY) with MOVE-OUT (editing-forbidden → owner-governed + Hard boundaries; phase-completion → `dev-post-work`; read-before-step → `process.md`). Migrate bullet-by-bullet; NEVER move the section wholesale.
- **Spec rules STAY in `CLAUDE.md`** (deferred to a future `.claude/rules/specs.md` phase). Paste them UNCHANGED into the thin CLAUDE.md `## Spec sync` placeholder. Do not orphan or half-move them.
- **Live backlog, not the snapshot.** The backlog migrates from the LIVE `development-plan.md §Backlog` at Execute time — NOT design §4.4.1 (a stale 2026-06-29 snapshot that drops the `ai-brain-bundles` row and downgrades `apps-move`). See GOTCHA-1.
- **Rule edits pre-authorized for THIS phase only** (owner-authorized restructure). Touching `.claude/rules/*`, `CLAUDE.md`, `.claude/commands/audit.md` is permitted here and ONLY here; after this phase `.claude/rules/*` is read-only again.
- **Markdown style:** no blank lines between bullet items; one blank line before tables/headings only.

---

## Context briefing

**Why tiered loading:** `CLAUDE.md` (15.9 KB) + `development-plan.md` (18.6 KB) load eagerly EVERY session yet each session runs only ONE stage, and the two files massively duplicate each other. Thin route + on-demand skills + data-file backlog = pay only for what the stage needs.

**The three buckets after this phase:**
- EAGER RULES — `CLAUDE.md` (thin, §4.1.1) + `.claude/rules/process.md` (route, §4.2) + the 12 unchanged domain rules.
- SKILLS — `.claude/skills/dev-{design,plan,execute,post-work,hand-off}/SKILL.md` (descriptions eager ~100 tok, bodies on invocation).
- DATA — `docs/development/{backlog.md,plans/,handoff/}`.

**Read FIRST (the executor's required reading):** the design doc (all of §4); the CURRENT `CLAUDE.md` (the prose to split/slim + the 3 spec blocks to paste verbatim); the CURRENT `.claude/rules/development-plan.md` (the cycle to dissolve + the LIVE backlog to extract).

**Verified facts (live, 2026-06-29):**
- **No production code reads `docs/plans` / `docs/handoff` / `development-plan.md`.** Grep across `*.py *.sh *.json *.yaml *.toml *.cfg *.ini` found only TWO test-file COMMENTS (docstrings) — neither affects execution. → the `git mv` and the deletion break no code.
- The docs drift-lock suite (`tests/libs/docs/`) asserts only about `docs/<project>/system/` (which do NOT move) + parametrizes over `docs/potential` + `docs/call` (which do NOT move). It is unaffected.
- `.claude/commands/audit.md` exists (2731 bytes) — Task 6 edits it.
- `docs/plans/` currently holds 378 `.md`; `docs/handoff/` holds 5 in-flight files: `ai-brain-bundles.md`, `apps-move.md`, `docs-process-rules.md`, `lab3-manager-wiring.md`, `libs-reorg.md`.

## Norms & Safeguards

- **Atomicity invariant** (above) — the single hard rule that protects the working cycle. Honor the commit grouping exactly.
- **Verbatim invariant** — design text is the source; copy, don't compose.
- **One-home invariant** — the migration checklist below maps every MANDATORY clause to exactly one destination; verify each survives before deleting `development-plan.md`.
- **Live-data invariant** — backlog rows come from the live file, verified row-for-row.
- **No-code-touched invariant** — outside Task 6, zero `.py`/`.sh`/config edits. If any task tempts you to touch code, STOP — you have misread scope.
- **Owner-governed** — the rule edits in this phase are the owner-authorized exception; do not extend them to anything not listed here.
- **If EVER unsure, STOP and ASK the owner. Never invent or guess** a clause's home, a path, or a backlog row.

## Skill audit trail (MANDATORY — read/skip with proof)

This phase writes NO Python and has NO test suite, so the code-and-test skills do not apply. Recorded per the development-plan.md mandate:

- `superpowers:writing-plans` — **READ/USED**: this plan was authored with it (adapted: acceptance = grep + read-through, not pytest TDD, since the phase is docs-only).
- `python-design-patterns` — **SKIP**: no Python abstractions / class hierarchies introduced.
- `python-performance` — **SKIP**: no perf-sensitive code; only markdown + a CLI dep pin.
- `postgres-patterns` — **SKIP**: no SQL / migrations / repos.
- `python-layered-architecture` — **SKIP**: file/dir reorg, not Python module-layer placement; no imports change.
- `python-idioms` — **SKIP**: no Python authored.
- `async-python-patterns` — **SKIP**: no async code.
- `error-handling-patterns` — **SKIP**: no code paths / exceptions.
- `fastapi-patterns` — **SKIP**: no API routes.
- `docker-patterns` / `docker-networking-images` — **SKIP**: `pip-audit`/`gitleaks` are CLI dev tools pinned in the dependency group + run on the LAB host; no Dockerfile/compose change in this phase (deployment split is the apps phase).
- `redis-patterns` — **SKIP**: no Redis code.
- `telegram-features` — **SKIP**: no bot handlers / keyboards / FSM.
- `python-testing-strategies` — **SKIP**: no pytest target; acceptance is grep + read-through.
- `structured-logging` — **SKIP**: no code paths to log.
- `test-quality` — **SKIP**: no business logic / tests written.
- `security.md` (domain rule) — **CONSULTED** for Task 6 only: `pip-audit` (dep CVE, advisory) + `gitleaks` (secret scan, BLOCKING) align with security.md §9 (dependency audit) — recorded, no new code.

## Clarify log (every ambiguity → resolution; must end with nothing open for the executor)

1. **Backlog source — snapshot vs live?** → RESOLVED: **live** `development-plan.md §Backlog`. Design §4.4.1 is a stale guide for header/format/path-rewrite ONLY (GOTCHA-1).
2. **How many in-flight hand-offs move?** → RESOLVED: **5** (`ai-brain-bundles`, `apps-move`, `docs-process-rules`, `lab3-manager-wiring`, `libs-reorg`) — design §7 named only 2; all move, all internal links re-point.
3. **Historical plan files' internal `docs/plans/` cross-refs (~120 files)?** → RESOLVED: NOT rewritten. They move INTO `docs/development/plans/`; their stale refs are then INSIDE `docs/development/`, which the acceptance grep ("0 stale refs *outside* `docs/development/`") does not flag. They are frozen archives; bulk rewrite is out of scope and risky.
4. **The 3 stragglers outside `docs/development/` (`docs/ad_telegram/system/ad-intake.md`, `webapp/.claude/rules/webapp-dev-plan.md`, `webapp/PROGRESS.md`)?** → PARTIALLY RESOLVED: `ad_telegram/system/ad-intake.md` is a main-bot system spec → re-point its umbrella link (Task 5). The two **webapp/** files belong to webapp's SEPARATE governance domain (its own `.claude/rules/`, its own cycle).
   - **OWNER QUESTION (Task 5 carries a default):** re-point the webapp files too, or leave webapp out of scope? **Recommended default: leave webapp OUT of scope** (do not edit another domain's rule file under this phase's authorization) and exclude `webapp/` from the acceptance grep, noting the deferral. Editing `webapp/.claude/rules/webapp-dev-plan.md` would need webapp-owner sign-off. Ask before touching webapp.
5. **Two test-file comments mention `development-plan.md`** (`tests/potential/scenarios/test_card_actions_after_save.py:20`, `tests/libs/docs/test_docs_system_structure.py:54`). → RESOLVED: neutralize/redirect the dead path in both (comment-only edits, zero execution risk) so the acceptance grep is literally clean (Task 5).
6. **`apps-move` row status after the snapshot drift?** → RESOLVED: preserve the LIVE status (`NEXT: Plan · hand-off: …`), do not regress to `scoped` (GOTCHA-1).
7. **State-persistence + behavioural-log persistent rules — do they survive the slim?** → RESOLVED: behavioural-log is carried by the thin `## During development` → "Structured logging — Full rules: `.claude/rules/logging.md`" (logging.md §4/§10 hold 100% behavioural capture). State-persistence is carried by domain rules `middleware.md §16` (RedisStorage 7-day TTL) + `handlers.md §7` (FSM storage = Redis). The migration checklist records both as STAY-via-domain-rule; if the executor judges either inadequately covered, FLAG to owner — do NOT silently drop (design §5 intent: "fold into existing domain rules, no duplication").

---

## Migration checklist — every MANDATORY clause → its single new home (the completeness gate)

Verify EACH row survives in EXACTLY ONE destination BEFORE the Task 4 deletion of `development-plan.md`. (Sources: current `CLAUDE.md` + `development-plan.md`; destinations per design §5.)

### From `CLAUDE.md`
| Current block | New home |
|---|---|
| `# Call Bot` identity + surfaces | thin `CLAUDE.md` (§4.1.1) |
| `## Stack` | thin `CLAUDE.md` (+ run/test/lint lines) |
| `## Claude budget` | thin `CLAUDE.md` (single copy — de-dup the mirror) |
| `## Development cycle — MANDATORY` (4 steps) | `process.md` §Cycle + the `dev-*` skills (detail) |
| `## Hand-off file — MANDATORY` | `dev-hand-off` skill (§4.3.1) |
| `## Phase rules` → editing rules/CLAUDE.md FORBIDDEN | thin `CLAUDE.md` «owner-governed» + `process.md` §Hard boundaries |
| `## Phase rules` → SPEC SYNC | **STAY** — thin `CLAUDE.md` `## Spec sync` (verbatim, deferred) |
| `## Phase rules` → ASSISTANT DELIVERY = Skills | **STAY** — `## Spec sync` (verbatim, deferred) |
| `## Phase rules` → ENGLISH SKILLS + RU/UZ TABLE | **STAY** — `## Spec sync` (verbatim, deferred) |
| `## Phase rules` → PHASE COMPLETION | `dev-post-work` skill §8 (+ `process.md` lifecycle) |
| `## Phase rules` → READ BEFORE EVERY STEP | `process.md` §"At session START" |
| `## Pre-deploy gate` | thin `CLAUDE.md` (one line) |
| `## During development` (architecture/design-patterns/perf/db/async/bilingual/structured-logging/monorepo/DRY/arch-up-front) | thin `CLAUDE.md` `## During development` (short pointers, §4.1.1) |
| `## Git workflow` | thin `CLAUDE.md` (+ commit/deploy authorization line) |
| `## Reference paths` | thin `CLAUDE.md` (re-pointed to `docs/development/…` + `process.md`/skills) |
| `## Markdown style` | thin `CLAUDE.md` |

### From `.claude/rules/development-plan.md`
| Current block | New home |
|---|---|
| `## Phase entry format` | `backlog.md` 2-line header (§4.4) |
| `## Phase completion` | `dev-post-work` skill §8 |
| `## Read before every step` | `process.md` §"At session START" |
| `## Cycle (mirror)` | `process.md` + `dev-*` skills |
| `## Hand-off file (mirror)` | `dev-hand-off` skill |
| `## Skill checklist — BEFORE writing a plan` | `dev-plan` skill §2 |
| `### Audit trail — MANDATORY in the plan` | `dev-plan` skill §2 (+ §5 plan structure) |
| `## Test scope` | `dev-plan` §7 + `dev-execute` (test-scope) |
| `## Post-work — STRICTLY SEQUENTIAL` | `dev-post-work` skill (§4.3.5) |
| `## Backlog` (all 7 area tables + headers/notes) | `docs/development/backlog.md` (LIVE rows, §4.4) |
| Persistent rule: Claude budget (mirror) | **STAY** — thin `CLAUDE.md` budget (de-dup, single copy) |
| Persistent rule: Bilingual UI | thin `CLAUDE.md` `## During development` bilingual pointer → `.claude/rules/templates.md` |
| Persistent rule: State persistence | **STAY-via-domain-rule** — `middleware.md §16` + `handlers.md §7` (verify; flag owner if gap — Clarify #7) |
| Persistent rule: 100% behavioural log | **STAY-via-domain-rule** — `logging.md §4/§10` (pointed to by thin `## During development` structured-logging bullet) |
| Persistent rule: Spec style (TWO files) | **STAY** — thin `CLAUDE.md` `## Spec sync` (verbatim, deferred) |
| Persistent rule: English skills + RU/UZ | **STAY** — `## Spec sync` (verbatim, deferred) |

Acceptance of the checklist: every "moved" block appears in its destination file after Tasks 2-4; every "STAY" block is present unchanged in the thin `CLAUDE.md`; no block appears in two homes.

---

## Task graph

- **Task 1** — relocate DATA (`git mv` plans + handoff). *(independent; safe — single route still `development-plan.md`)*
- **Task 2** — author the 5 `dev-*` skills. *(independent of T1; skills inert until invoked)*
- **Task 3** — author `backlog.md` from LIVE rows. *(after T1, so paths point at the new home)*
- **Task 4** — **ATOMIC SWAP**: `process.md` + slim `CLAUDE.md` + `git rm development-plan.md`. *(after T2+T3 — the new route must be complete + the data must exist before the monolith dies)*
- **Task 5** — re-point active path citations + neutralize test comments. *(after T4)*
- **Task 6** — `/audit` tooling (`pip-audit` + `gitleaks` + edit `audit.md`). *(independent — own acceptance)*
- **Task 7** — final acceptance + loading-model verification (design §8/§10). *(after T1-T6)*
- **Task 8** — close Execute: hand-off + backlog sync on post-move paths. *(last)*

`[P]` truly-independent: T2 and T6 may run in any order relative to T1/T3 (they touch disjoint files). T4 depends on T2+T3. T5 depends on T4. T7 depends on all. Keep them as separate commits for reviewability — EXCEPT T4's three sub-changes, which are ONE commit (atomicity).

---

### Task 1: Relocate process DATA artifacts (`git mv`)

**Files:**
- Move: `docs/plans/` (378 `.md`) → `docs/development/plans/`
- Move: `docs/handoff/` (5 `.md`) → `docs/development/handoff/`

**Interfaces:**
- Produces: the new `docs/development/{plans,handoff}/` tree that Tasks 3-5 + 8 reference. THIS phase's own hand-off file is now `docs/development/handoff/docs-process-rules.md`.

- [ ] **Step 1: Record the pre-move acceptance baseline**

Run:
```bash
ls -1 docs/plans/ | wc -l        # expect 378 (record the exact number)
ls -1 docs/handoff/ | wc -l      # expect 5
```
Expected: note both counts — Step 4 must reproduce them at the new location.

- [ ] **Step 2: Move both directories with history preserved**

Run:
```bash
mkdir -p docs/development
git mv docs/plans docs/development/plans
git mv docs/handoff docs/development/handoff
```
Expected: no error; `git status` shows the renames (R).

- [ ] **Step 3: Verify the move**

Run:
```bash
test ! -e docs/plans && test ! -e docs/handoff && echo "OLD GONE"
ls -1 docs/development/plans/ | wc -l    # must equal Step 1's 378
ls -1 docs/development/handoff/ | wc -l  # must equal 5
git status --porcelain | grep -c '^R' # rename count > 0
```
Expected: `OLD GONE`; counts match Step 1; renames present.

- [ ] **Step 4: Commit**

```bash
git add -A
git commit -m "docs(repo-arch): relocate plans/ + handoff/ under docs/development/"
```

**Definition of Done:** `docs/plans` + `docs/handoff` no longer exist; `docs/development/{plans,handoff}/` hold the same file counts (378 + 5); history preserved (`git log --follow` on any moved file works). NOTE: at this point `CLAUDE.md` + `development-plan.md` + the 5 hand-offs still cite the OLD paths — a transient, acceptable stale-link state (single route intact, no code broken); fixed in Tasks 3-5.

**Risk / rollback:** `git reset --hard HEAD~1` restores the pre-move tree.

---

### Task 2: Author the 5 `dev-*` stage skills

**Files:**
- Create: `.claude/skills/dev-hand-off/SKILL.md`   (verbatim design §4.3.1)
- Create: `.claude/skills/dev-design/SKILL.md`      (verbatim design §4.3.2)
- Create: `.claude/skills/dev-plan/SKILL.md`        (verbatim design §4.3.3)
- Create: `.claude/skills/dev-execute/SKILL.md`     (verbatim design §4.3.4)
- Create: `.claude/skills/dev-post-work/SKILL.md`   (verbatim design §4.3.5)

**Interfaces:**
- Produces: 5 skills invokable by name (`dev-design` … `dev-hand-off`). The route in Task 4 dispatches to them. Each has YAML frontmatter (`name:` matching the folder, `description:`) + body — copied EXACTLY from the design.

- [ ] **Step 1: Define the acceptance check (run BEFORE creating — expect 0)**

Run:
```bash
ls .claude/skills/dev-*/SKILL.md 2>/dev/null | wc -l
```
Expected: `0` (none exist yet).

- [ ] **Step 2: Create each skill file VERBATIM from the design**

For each stage, create `.claude/skills/dev-<stage>/SKILL.md` with the EXACT content of the matching design section (§4.3.1 hand-off, §4.3.2 design, §4.3.3 plan, §4.3.4 execute, §4.3.5 post-work) — including the YAML frontmatter block (`---` … `---`). Copy the design fenced content character-for-character; do NOT paraphrase or trim. (Read the design section immediately before writing each file to avoid drift.)

- [ ] **Step 3: Verify all five exist with valid frontmatter**

Run:
```bash
ls .claude/skills/dev-*/SKILL.md | wc -l   # expect 5
for f in design plan execute post-work hand-off; do
  echo "== dev-$f =="
  head -4 ".claude/skills/dev-$f/SKILL.md"   # must show ---, name: dev-$f, description:, ---
done
grep -L "^name: dev-" .claude/skills/dev-*/SKILL.md   # expect EMPTY (every file has the name line)
```
Expected: 5 files; each frontmatter `name:` equals its folder stem; no file missing the `name:` line.

- [ ] **Step 4: Commit**

```bash
git add .claude/skills/dev-design .claude/skills/dev-plan .claude/skills/dev-execute .claude/skills/dev-post-work .claude/skills/dev-hand-off
git commit -m "docs(repo-arch): add dev-* stage skills (design/plan/execute/post-work/hand-off)"
```

**Definition of Done:** 5 `SKILL.md` files exist, each frontmatter `name:` matches its folder, bodies match the design sections. Skills are inert until invoked — `development-plan.md` remains the live route, so this commit cannot break the cycle.

**Risk / rollback:** delete the 5 folders; `git reset --hard HEAD~1`.

---

### Task 3: Author `docs/development/backlog.md` from the LIVE rows (lose nothing)

**Files:**
- Create: `docs/development/backlog.md`
- Read-only source: `.claude/rules/development-plan.md` §Backlog (LIVE — the authority, NOT design §4.4.1)

**Interfaces:**
- Produces: `docs/development/backlog.md` — the freely-editable backlog the cycle now edits. Tasks 4/8 + the `process.md` route reference it.

- [ ] **Step 1: Extract the LIVE backlog + its row inventory (the source of truth)**

Run:
```bash
sed -n '/^## Backlog/,/^## Persistent project rules/p' .claude/rules/development-plan.md > /tmp/claude-0/-root-clinic-bot/e54d6972-ebf5-41e6-a821-3c82143e9516/scratchpad/live_backlog.md
echo "== data rows (lines starting with '| ' but not header/separator) =="
grep -E '^\| ' /tmp/claude-0/-root-clinic-bot/e54d6972-ebf5-41e6-a821-3c82143e9516/scratchpad/live_backlog.md | grep -vE '^\| Phase|^\|---' | wc -l
echo "== infra section MUST contain ai-brain-bundles (the snapshot dropped it) =="
grep -c 'ai/ brain bundles' /tmp/claude-0/-root-clinic-bot/e54d6972-ebf5-41e6-a821-3c82143e9516/scratchpad/live_backlog.md   # expect 1
echo "== apps-move MUST keep its live status (NEXT: Plan), not 'scoped' =="
grep 'apps/ move' /tmp/claude-0/-root-clinic-bot/e54d6972-ebf5-41e6-a821-3c82143e9516/scratchpad/live_backlog.md
```
Expected: record the live data-row count (the migrated file must match it exactly); `ai/ brain bundles` present (1); `apps/ move` shows `NEXT: Plan · hand-off:`.

> **GOTCHA-1 (critical):** Do NOT paste design §4.4.1. It is a stale snapshot that (a) OMITS the `ai-brain-bundles` infra row and (b) downgrades `apps-move` to `scoped`. Source EVERY row from the live `## Backlog` above. §4.4.1 is only the model for the 2-line header + the path-rewrite pattern.

- [ ] **Step 2: Write `backlog.md` = 2-line header + the LIVE rows with paths re-pointed**

Create `docs/development/backlog.md`:
- Top: the 2-line header (design §4.4): «pending work only; completed phases live in `git log` (their design/plan files are deleted at Post-work — git log is the archive); row format = title · Status (`NEXT: <step> · hand-off: …`) · Design · Plan».
- Body: the ENTIRE live `## Backlog` (all 7 area sections — `call_bot`, `potential`, `ad_telegram`, `ad_whatsapp`, `qa`, `infra`, `medtrack` — WITH their group headers/notes), copied verbatim EXCEPT every path rewritten: `docs/plans/` → `docs/development/plans/` and `docs/handoff/` → `docs/development/handoff/`.
- Keep the `docs-process-rules` infra row as-is for now (its Status is bumped to `NEXT: Post-work` in Task 8; it deletes itself at this phase's Post-work).

- [ ] **Step 3: Verify row-for-row completeness + path rewrite**

Run:
```bash
echo "== row counts must match (live vs new) =="
grep -E '^\| ' /tmp/.../live_backlog.md | grep -vE '^\| Phase|^\|---' | wc -l
grep -E '^\| ' docs/development/backlog.md | grep -vE '^\| Phase|^\|---' | wc -l
echo "== no OLD paths remain in backlog.md =="
grep -nE 'docs/plans/|docs/handoff/' docs/development/backlog.md   # expect EMPTY
echo "== spot-check the rows the snapshot got wrong =="
grep -c 'ai/ brain bundles' docs/development/backlog.md            # expect 1
grep 'apps/ move' docs/development/backlog.md                      # must show NEXT: Plan
echo "== every area header present =="
for a in call_bot potential ad_telegram ad_whatsapp qa infra medtrack; do grep -q "### $a" docs/development/backlog.md && echo "OK $a" || echo "MISSING $a"; done
```
Expected: the two row counts are EQUAL; zero `docs/plans/`/`docs/handoff/` left (all re-pointed); `ai/ brain bundles` present; `apps/ move` keeps `NEXT: Plan`; all 7 area headers `OK`.

- [ ] **Step 4: Commit**

```bash
git add docs/development/backlog.md
git commit -m "docs(repo-arch): extract backlog into docs/development/backlog.md (live rows, paths re-pointed)"
```

**Definition of Done:** `backlog.md` holds every live backlog row (count verified equal), all area sections + group notes, paths re-pointed, `ai-brain-bundles` + `apps-move` preserved. `development-plan.md` still authoritative until Task 4 — no data is lost in between.

**Risk / rollback:** delete `backlog.md`; `git reset --hard HEAD~1`. (Until Task 4 the live `development-plan.md §Backlog` is still the source — recovery is trivial.)

---

### Task 4: ATOMIC governance swap — `process.md` + slim `CLAUDE.md` + delete `development-plan.md`

**Files:**
- Create: `.claude/rules/process.md`              (verbatim design §4.2)
- Modify: `CLAUDE.md`                             (replace with thin skeleton §4.1.1 + pasted spec blocks)
- Delete: `.claude/rules/development-plan.md`     (`git rm`)

**Interfaces:**
- Consumes: the 5 `dev-*` skills (Task 2) + `backlog.md` (Task 3) — both MUST already exist, since the new route points at them.
- Produces: the single new route. After this commit, a fresh session reading the eager tier can run any stage.

> **ATOMICITY — these three changes are ONE commit.** Creating `process.md` while `development-plan.md` still exists = two eager routes with conflicting cycle text (a defect); slimming `CLAUDE.md` to point at a not-yet-existing `process.md` = a dangling route. So: stage all three together, verify, commit once. This is the deliberate exception to "one tiny commit per step."

- [ ] **Step 1: Author `.claude/rules/process.md` VERBATIM from design §4.2**

Create `.claude/rules/process.md` with the EXACT fenced content of design §4.2 (the route/dispatcher: `# Development Process — route`, the Cycle / At-session-START / Stage→Skill table / At-session-END / Where-things-live / Hard-boundaries sections). Character-for-character; no paraphrase.

- [ ] **Step 2: Capture today's 3 spec blocks verbatim (for the paste)**

Run:
```bash
# Pull the three deferred spec bullets from the CURRENT committed CLAUDE.md to paste UNCHANGED.
git show HEAD:CLAUDE.md | sed -n '/SPEC SYNC — MANDATORY/,/SUPERSEDES the former rule/p' > /tmp/.../spec_sync.txt
git show HEAD:CLAUDE.md | grep -n 'ASSISTANT DELIVERY = Skills' 
git show HEAD:CLAUDE.md | grep -n 'ENGLISH SKILLS + RU/UZ STRINGS TABLE'
```
Expected: the SPEC SYNC, ASSISTANT DELIVERY, and ENGLISH SKILLS bullets located in the current `## Phase rules`. These three paste UNCHANGED into the thin CLAUDE.md `## Spec sync` placeholder (design §4.1.1 line 117). Do not edit a word of them.

- [ ] **Step 3: Replace `CLAUDE.md` with the thin skeleton (design §4.1.1)**

Overwrite `CLAUDE.md` with the EXACT §4.1.1 content (identity / Stack / Development-process pointer / owner-governed / Claude budget / During development / Spec sync / Pre-deploy / Git workflow / Reference paths / Markdown style). In the `## Spec sync` section, REPLACE the placeholder line `[SPEC SYNC + assistant-delivery + … unchanged until then.]` with the three verbatim blocks from Step 2 (SPEC SYNC, then ASSISTANT DELIVERY, then ENGLISH SKILLS). Everything else in §4.1.1 stays exactly as written (it already cites the new `docs/development/…` + `process.md`/`dev-*` paths).

- [ ] **Step 4: Cross-check the migration checklist (no MANDATORY clause lost) BEFORE deleting**

Run:
```bash
echo "== STAY blocks present in the new CLAUDE.md =="
grep -c 'SPEC SYNC' CLAUDE.md            # >=1
grep -c 'ASSISTANT DELIVERY' CLAUDE.md   # >=1
grep -c 'ENGLISH SKILLS' CLAUDE.md       # >=1
grep -c 'Claude budget' CLAUDE.md        # >=1 (single copy)
grep -c 'Pre-deploy gate' CLAUDE.md      # >=1
grep -c 'process.md' CLAUDE.md           # route pointer present
echo "== MOVED blocks now live in their new homes =="
grep -c 'At session START' .claude/rules/process.md       # read-before-step
grep -c 'Hard boundaries' .claude/rules/process.md        # editing-forbidden
grep -rc 'Close the phase' .claude/skills/dev-post-work/SKILL.md  # phase-completion
grep -rc 'write the phase briefing' .claude/skills/dev-hand-off/SKILL.md  # hand-off
```
Manually walk the migration checklist table above: tick each row's destination. If ANY MANDATORY clause has no home, STOP — fix before deleting. (Pay special attention to Clarify #7: confirm state-persistence + behavioural-log are covered by their domain rules; flag the owner if not.)

- [ ] **Step 5: Delete the monolith**

Run:
```bash
git rm .claude/rules/development-plan.md
```

- [ ] **Step 6: Verify the single-route state + that no drift-lock broke**

Run:
```bash
test -f .claude/rules/process.md && test ! -e .claude/rules/development-plan.md && echo "SINGLE ROUTE"
# the cycle must be runnable from process.md alone:
grep -q 'Stage → Skill' .claude/rules/process.md && echo "ROUTE HAS DISPATCH TABLE"
# nothing else still references the deleted file as a live rule (git history excluded):
grep -rn 'development-plan' --include='*.md' . | grep -v '\.git/' | grep -v 'docs/development/'
# prove the docs drift-lock suite is unaffected by the swap:
pytest tests/libs/docs/ -q
```
Expected: `SINGLE ROUTE`; `ROUTE HAS DISPATCH TABLE`; the `development-plan` grep returns only the 2 known test comments (fixed in Task 5) + design/handoff archives under `docs/development/` (acceptable) — nothing claiming it as a live rule; `tests/libs/docs/` PASSES (moving plans + deleting development-plan.md broke no assertion).

- [ ] **Step 7: Commit (ATOMIC — all three changes together)**

```bash
git add CLAUDE.md .claude/rules/process.md
git add -A .claude/rules/development-plan.md   # stages the deletion
git commit -m "docs(repo-arch): dissolve development-plan.md → thin CLAUDE.md + process.md route"
```

**Definition of Done:** ONE commit in which `process.md` appears AND `development-plan.md` disappears AND `CLAUDE.md` is slim — no committed state ever has both routes. The thin `CLAUDE.md` carries every STAY block (spec rules verbatim); `process.md` + the `dev-*` skills carry every MOVED block; `tests/libs/docs/` is green.

**Risk / rollback:** `git reset --hard HEAD~1` restores `development-plan.md` + the full `CLAUDE.md` together (the atomic commit is also an atomic undo).

---

### Task 5: Re-point active path citations + neutralize stale test comments

**Files:**
- Modify: `docs/development/handoff/{ai-brain-bundles,apps-move,docs-process-rules,lab3-manager-wiring,libs-reorg}.md` (internal links → `docs/development/…`; backlog-link line → `docs/development/backlog.md`)
- Modify: `docs/ad_telegram/system/ad-intake.md` (umbrella link `docs/plans/` → `docs/development/plans/`)
- Modify: `tests/potential/scenarios/test_card_actions_after_save.py` (neutralize the dead `development-plan.md` comment ref)
- Modify: `tests/libs/docs/test_docs_system_structure.py` (neutralize the dead `development-plan.md` comment ref)
- **DEFER (owner question, Clarify #4):** `webapp/.claude/rules/webapp-dev-plan.md`, `webapp/PROGRESS.md`

**Interfaces:**
- Consumes: the new `docs/development/` tree (Task 1) + `backlog.md` (Task 3).
- Produces: an acceptance-clean reference graph for all ACTIVE main-bot docs.

- [ ] **Step 1: Re-point the 5 in-flight hand-offs**

In each `docs/development/handoff/*.md`, rewrite internal references: `docs/plans/` → `docs/development/plans/`, `docs/handoff/` → `docs/development/handoff/`, and the «Backlog row: `.claude/rules/development-plan.md` → …» line → «Backlog row: `docs/development/backlog.md` → …». (These files are the active cross-session briefings — their links MUST resolve.)

Run after editing:
```bash
grep -rnE 'docs/plans/|docs/handoff/|development-plan' docs/development/handoff/   # expect EMPTY
```
Expected: no old paths remain in any hand-off.

- [ ] **Step 2: Re-point the `ad_telegram` system spec**

In `docs/ad_telegram/system/ad-intake.md` rewrite the umbrella link `docs/plans/2026-05-31-ad-whatsapp-intake-design.md` → `docs/development/plans/2026-05-31-ad-whatsapp-intake-design.md`.

Run:
```bash
grep -nE 'docs/plans/|docs/handoff/' docs/ad_telegram/system/ad-intake.md   # expect EMPTY
test -f docs/development/plans/2026-05-31-ad-whatsapp-intake-design.md && echo "TARGET EXISTS"
```
Expected: no old path; the re-pointed target file exists.

- [ ] **Step 3: Neutralize the two stale test comments**

- `tests/potential/scenarios/test_card_actions_after_save.py` line ~20: change the docstring `Phase S10 spec: \`.claude/rules/development-plan.md\` §"Phase S10".` → reference git history instead (e.g. `Phase S10 spec: see git history (development-plan.md dissolved 2026-06-29).`). Comment-only; no assertion touched.
- `tests/libs/docs/test_docs_system_structure.py` line ~54: the comment names `development-plan.md` as what a deleted doc duplicated — rewrite to `... duplicated CLAUDE.md + the dev-cycle rules (development-plan.md, since dissolved).` Keep the historical meaning; drop the live-path implication.

Run:
```bash
python -m pytest tests/potential/scenarios/test_card_actions_after_save.py tests/libs/docs/test_docs_system_structure.py -q
```
Expected: PASS (comment edits change nothing executable).

- [ ] **Step 4: Acceptance grep — 0 stale refs outside `docs/development/` (webapp deferred)**

Run:
```bash
grep -rnE 'docs/plans/|docs/handoff/|\.claude/rules/development-plan' \
  --include='*.md' --include='*.py' . 2>/dev/null \
  | grep -v '\.git/' | grep -v '^\./docs/development/' | grep -v '^\./webapp/'
```
Expected: EMPTY. (Refs INSIDE `docs/development/` are frozen archives — out of scope, Clarify #3. `webapp/` is the deferred owner-decision — Clarify #4.)

> **OWNER QUESTION before committing:** ask whether to also re-point `webapp/.claude/rules/webapp-dev-plan.md` + `webapp/PROGRESS.md` (webapp's own governance domain) or leave them. Default = leave (do not edit webapp's rule file without webapp-owner sign-off). Record the answer in the hand-off.

- [ ] **Step 5: Commit**

```bash
git add docs/development/handoff docs/ad_telegram/system/ad-intake.md tests/potential/scenarios/test_card_actions_after_save.py tests/libs/docs/test_docs_system_structure.py
git commit -m "docs(repo-arch): re-point active path citations to docs/development/"
```

**Definition of Done:** every ACTIVE main-bot doc (the 5 hand-offs + the ad_telegram system spec) resolves to `docs/development/…`; the two test comments no longer imply a live `development-plan.md`; the acceptance grep is empty outside `docs/development/` + `webapp/`; full suite still green.

**Risk / rollback:** `git reset --hard HEAD~1` (text-only; no behaviour).

---

### Task 6: `/audit` tooling — `pip-audit` + `gitleaks` (the only non-docs change)

**Files:**
- Modify: `pyproject.toml` (pin `pip-audit` + `gitleaks` in the dev dependency group) + `uv.lock`
- Modify: `.claude/commands/audit.md` (add the two steps; owner-authorized for this phase)

**Interfaces:**
- Produces: `dev-post-work §4`'s referenced `pip-audit` (dep-CVE) + secret-scan now actually run by `/audit`.

- [ ] **Step 1: Add the two tools to the dev dependency group**

Run:
```bash
uv add --group dev pip-audit
# gitleaks is a Go binary, not PyPI: prefer the system/precompiled install on the LAB box.
gitleaks version 2>/dev/null || echo "NEEDS INSTALL: fetch the gitleaks release binary onto LAB"
```
Expected: `pip-audit` lands in `[dependency-groups] dev` of `pyproject.toml` + `uv.lock` updates; confirm/install `gitleaks` on the LAB host. (If `gitleaks` cannot be pinned via uv, document the binary install in the hand-off — do NOT fake a pin.)

- [ ] **Step 2: Verify both actually RUN on LAB**

Run:
```bash
uv run pip-audit --version && echo "pip-audit OK"
uv run pip-audit 2>&1 | tail -5          # runs against the lockfile (advisory output)
gitleaks version && echo "gitleaks OK"
gitleaks detect --no-banner --redact -v 2>&1 | tail -10   # secret scan on the repo
```
Expected: both report a version; `pip-audit` enumerates (or clears) CVEs; `gitleaks detect` completes. Record any real finding — a leaked secret BLOCKS (see Step 3 semantics).

- [ ] **Step 3: Edit `.claude/commands/audit.md`**

Add two steps to the audit command:
- «Dependency CVEs (`pip-audit`)» — ADVISORY (record findings, fix the real ones; don't hard-block on transitive low-sev).
- «Secret scan (`gitleaks detect`)» — BLOCKING (any leaked secret always stops the gate).
Match the file's existing step style; do NOT restructure unrelated content.

Run:
```bash
grep -c 'pip-audit' .claude/commands/audit.md   # >=1
grep -c 'gitleaks' .claude/commands/audit.md    # >=1
```
Expected: both present.

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml uv.lock .claude/commands/audit.md
git commit -m "chore(audit): add pip-audit (dep CVEs) + gitleaks (secret scan) to /audit"
```

**Definition of Done:** `uv run pip-audit` + `gitleaks detect` both run on LAB; `/audit` invokes both (pip-audit advisory, gitleaks blocking). NO Python source touched — only the dep group + the command file.

**Risk / rollback:** `git reset --hard HEAD~1` + `uv sync` restores the prior lock. Optional `gitleaks` pre-commit hook is a nice-to-have — only if it does not slow normal commits; otherwise skip (note in hand-off).

---

### Task 7: Final acceptance + loading-model verification (design §8 + §10)

**Files:** none (verification only).

- [ ] **Step 1: Fresh-session read-through of the EAGER tier (design §10 bullet 1)**

Read ONLY `CLAUDE.md` + `.claude/rules/process.md` (+ the domain rules) as a fresh session would. Confirm: the «Development process» pointer in `CLAUDE.md` sends you to `process.md`; `process.md` §"At session START" tells you to open the phase hand-off, read `NEXT:`, and invoke the matching `dev-*` skill; the Stage→Skill table maps all four stages; the cold-start path (no hand-off → read `backlog.md` → `dev-design`) is present. You can correctly START any stage without `development-plan.md`.

- [ ] **Step 2: Run the full acceptance grep set (design §10)**

Run:
```bash
echo "== old homes gone =="
test ! -e docs/plans && test ! -e docs/handoff && test ! -e .claude/rules/development-plan.md && echo "OLD GONE"
echo "== new homes populated =="
ls docs/development/backlog.md .claude/skills/dev-*/SKILL.md .claude/rules/process.md >/dev/null && echo "NEW PRESENT"
ls -1 docs/development/plans | wc -l    # 378+ (this plan added 1)
echo "== no stale refs outside docs/development + webapp =="
grep -rnE 'docs/plans/|docs/handoff/|\.claude/rules/development-plan' --include='*.md' --include='*.py' . \
  | grep -v '\.git/' | grep -v '^\./docs/development/' | grep -v '^\./webapp/'   # EMPTY
echo "== .claude/rules has no file the cycle must edit (backlog now under docs/) =="
test ! -e .claude/rules/development-plan.md && echo "RULES READ-ONLY"
```
Expected: `OLD GONE`; `NEW PRESENT`; the stale-ref grep EMPTY; `RULES READ-ONLY`.

- [ ] **Step 3: Confirm no test regressed (the whole point of "don't break working code")**

Run:
```bash
pytest tests/call_bot tests/libs tests/potential -q
```
Expected: same green result as before the phase (the restructure touched no code path; `tests/libs/docs/` + the two comment-edited tests pass). NOTE: this run is a safety confirmation, not a phase deliverable — the docs phase has no pytest target; the post-work chain owns the full-suite gate.

- [ ] **Step 4: (no commit)** — verification only; if Step 2/3 surface a gap, fix in the owning task and re-verify.

**Definition of Done:** all design §10 acceptance bullets pass; a fresh session can route to any stage from the eager tier alone; the test suite is unbroken.

---

### Task 8: Close Execute — hand-off + backlog sync on POST-MOVE paths

**Files:**
- Modify: `docs/development/handoff/docs-process-rules.md` (moved in Task 1)
- Modify: `docs/development/backlog.md` (the `docs-process-rules` row Status)

> **GOTCHA-2:** this phase's OWN hand-off + backlog row flipped location mid-phase (Task 1 moved the hand-off; Task 3 created the new backlog). The end-of-Execute update therefore edits the files at their NEW homes — NOT `docs/handoff/` or `development-plan.md` (both gone).

- [ ] **Step 1: Tick Execute in the hand-off + re-aim it at Post-work**

In `docs/development/handoff/docs-process-rules.md`: tick `- [x] Execute` with the Task 8 (or last work) commit hash; set `NEXT: Post-work`; refresh SCOPE/READ-FIRST/GOTCHAS for the Post-work chain (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`; note this is docs-only so most gates report "not triggered"; note the new `pip-audit`/`gitleaks` steps land in this phase's own `/audit`). Follow `dev-hand-off` format.

- [ ] **Step 2: Sync the backlog row**

In `docs/development/backlog.md`, set the `docs-process-rules` infra row Status → `NEXT: Post-work · hand-off: docs/development/handoff/docs-process-rules.md`.

- [ ] **Step 3: Commit the work, then the hand-off (hash discipline)**

```bash
git add -A
git commit -m "docs(repo-arch): docs/process-rules restructure — Execute complete (NEXT: Post-work)"
```
(Hand-off + backlog edits are pre-authorized — do not ask.)

- [ ] **Step 4: `/clear`** — Post-work starts in a fresh session.

**Definition of Done:** the hand-off (at its new path) ticks Execute + points to Post-work; the backlog row matches; both committed. The phase is ready for its Post-work gate.

---

## Spec-coverage map (design requirement → task)

| Design / hand-off requirement | Task |
|---|---|
| Move `docs/plans` → `docs/development/plans` (§6) | T1 |
| Move `docs/handoff` → `docs/development/handoff` (§6) | T1 |
| Author 5 `dev-*` skills verbatim (§4.3.1-§4.3.5) | T2 |
| `backlog.md` from rows, lose nothing (§4.4, §4.4.1, hand-off batch c) | T3 |
| Author `process.md` route verbatim (§4.2) | T4 |
| Slim `CLAUDE.md` to §4.1.1 + paste spec blocks (split-not-wholesale, §4.1.1, §5) | T4 |
| Delete `development-plan.md` (§6) | T4 |
| ATOMICITY — route+delete one pass (§9, hand-off) | T4 |
| Migration checklist — no clause lost (§5, §10 bullet 2) | Checklist + T4 Step 4 |
| Re-point path citations + in-flight hand-offs (§7) | T5 |
| `/audit` tooling: pip-audit + gitleaks + audit.md (§4.5) | T6 |
| Fresh-session read-through + acceptance greps (§8, §10) | T7 |
| Don't break working code (suite green) | T7 Step 3 |
| Close Execute on post-move paths | T8 |
| Skill audit trail | this doc §Skill audit trail |

No orphan requirement; no orphan task.

## Out of scope (do NOT touch)

Spec-sync / English-skills / RU/UZ / drift-lock rules (stay verbatim in `CLAUDE.md`; future `.claude/rules/specs.md`) · brain specs → `ai/skills/` (ai phase) · product & system specs beyond the single `ad-intake.md` link · `scripts/` + the two stray `scripts/*.md` how-tos (apps phase) · `apps/` + `deployment/` (phase 2) · the ~120 historical plan files' internal cross-refs (frozen archives, inside `docs/development/`) · `webapp/` governance (owner-decision, Clarify #4) · path-scoping the 12 domain rules (future) · ANY Python / behaviour change (Task 6 is deps + a command file only).

## Self-review (author checklist — run against the design)

- **Spec coverage:** every design §4-§10 requirement maps to a task (coverage map above) — no gap found.
- **Placeholder scan:** no "TBD"/"handle errors"/"etc." — each task names exact files, exact commands, exact expected output. The verbatim-from-design steps point to the precise design section to copy (the design IS the content; reproducing 200+ lines of skill text here would risk drift — pointing to the owner-approved source is correct and safer).
- **Type/term consistency:** paths consistent throughout (`docs/development/plans`, `docs/development/handoff`, `docs/development/backlog.md`, `.claude/rules/process.md`, `.claude/skills/dev-<stage>/SKILL.md`); the atomicity rule stated identically in Global Constraints + T4; the live-vs-snapshot rule stated in Global Constraints + Clarify #1 + GOTCHA-1 + T3.
- **Don't-break-code:** verified no code reads the moved paths; T4 Step 6 + T7 Step 3 run the suite to prove it; the atomic commit grouping prevents any dual-route or dangling-route committed state.
- **Lose-nothing:** the migration checklist + T3's live-row count match + T4 Step 4's checklist walk are three independent guards against dropping a MANDATORY clause or a backlog row.
