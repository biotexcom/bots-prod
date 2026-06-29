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
Update the phase hand-off and its backlog row, then commit (pre-authorized — never ask)
and `/clear`. For the exact format + integrity rules, invoke `dev-hand-off`.

## Where things live
- Backlog (pending work ONLY): `docs/development/backlog.md`
- Active designs + plans: `docs/development/plans/`
- Active hand-offs: `docs/development/handoff/`
- Lifecycle: design / plan / hand-off are EPHEMERAL — at a phase's Post-work, its
  plan + hand-off + backlog row are deleted; a design is deleted at its LAST phase's
  Post-work (multi-phase designs survive until every phase is done). Completed work
  = `git log` — no files kept.

## Hard boundaries (MANDATORY)
- `.claude/rules/*`, `CLAUDE.md`, `.claude/settings.json`, `.claude/hooks/*` are READ-ONLY.
  The cycle edits ONLY `docs/development/**` (pre-authorized). Exception: an owner-authorized
  restructure phase may edit rules — by explicit owner sign-off only, never routine.
- Subagents FORBIDDEN in Design / Plan / Execute, and in every Post-work step
  EXCEPT `/pr-review-toolkit:review-pr`.
```

### 4.3 `.claude/skills/dev-*/SKILL.md` (stage SKILLS — body loads on invocation)
Each is a folder `.claude/skills/dev-<stage>/SKILL.md` with YAML frontmatter (`name`, a precise `description` that drives auto-discovery + names the stage) + the body below. Invoked by the route (`process.md`) at session start.
- **`dev-design`** — `superpowers:brainstorming`; draft BOTH specs (manager behaviour + system) of every touched feature; write `docs/development/plans/YYYY-MM-DD-<feature>-design.md`; seed hand-off (invoke `dev-hand-off`); `/clear`.
- **`dev-plan`** — read `CLAUDE.md` + `process.md` + the design + the skill checklist IN MAIN CONTEXT (subagents forbidden); the FULL skill checklist + the **audit-trail** requirement (skills READ vs SKIPPED with one-line proof) live here; `superpowers:writing-plans` → `docs/development/plans/YYYY-MM-DD-<feature>.md` with TDD steps; re-review both specs; final task = write/refresh the spec PAIR; test-scope note (`pytest tests/call_bot tests/libs tests/potential`).
- **`dev-execute`** — `superpowers:executing-plans`; task-by-task in main context; FINAL task finalizes the spec pair to match shipped code.
- **`dev-post-work`** — STRICTLY SEQUENTIAL clean session: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`; subagents allowed ONLY in `review-pr` (skip+report if unavailable); then DELETE the plan + the hand-off + the backlog row; THEN seed the next phase's hand-off (invoke `dev-hand-off`) if one exists.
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

### 4.4 `docs/development/backlog.md` (data)
- The per-area tables verbatim from today's `development-plan.md` §Backlog: `call_bot`, `potential`, `ad_telegram`, `ad_whatsapp`, `qa`, `infra`, `medtrack` (with their group headers/notes).
- A 2-line header: «pending work only; completed phases live in `git log` + `docs/development/plans/`; row format = title · Status (`NEXT: <step> · hand-off: …`) · Design · Plan».
- Freely editable (under `docs/`). The cycle adds/updates/deletes rows here — no longer in a rules file.

---

## 5. Content-migration map (where each current block goes)

| Current location | Block | New home |
|---|---|---|
| `CLAUDE.md` | Development cycle (4 steps) | `process.md` (brief) + `dev-*` skills (detail) |
| `CLAUDE.md` | Hand-off file — MANDATORY | `dev-hand-off` skill |
| `CLAUDE.md` | Phase rules → phase-completion | `dev-post-work` skill |
| `CLAUDE.md` | Phase rules → read-before-step | `process.md` §"At session start" |
| `CLAUDE.md` | Phase rules → editing-rules-forbidden | `process.md` §"Hard boundaries" + thin CLAUDE.md |
| `CLAUDE.md` | spec-sync / assistant-delivery / English-skills | **STAY (deferred)** |
| `CLAUDE.md` | identity / stack / budget / monorepo / git / pre-deploy / refs / md-style | **STAY (thin CLAUDE.md)** |
| `development-plan.md` | Cycle | `process.md` + the `dev-*` skills |
| `development-plan.md` | Hand-off file | `dev-hand-off` skill |
| `development-plan.md` | Skill checklist + Audit trail | `dev-plan` skill |
| `development-plan.md` | Post-work (strict order) | `dev-post-work` skill |
| `development-plan.md` | Test scope | `dev-plan` + `dev-execute` skills |
| `development-plan.md` | Phase entry format / completion | `process.md` + `backlog.md` header |
| `development-plan.md` | Backlog tables | `docs/development/backlog.md` |
| `development-plan.md` | Persistent project rules | spec-style/English-skills → **STAY (deferred)**; budget/bilingual/state/behavioural-log → folded into thin `CLAUDE.md` pointers / existing domain rules (no duplication) |

De-duplication is the rule: each fact lands in EXACTLY ONE file; the «mirror of CLAUDE.md» copies are collapsed, not moved twice.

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

- **We rewrite the cycle rules while using them.** The hand-off cycle is governed by the very files being moved. Mitigation: do it in ONE Execute pass, and the NEW `process.md` + `process/*.md` must be self-consistent and complete before deleting `development-plan.md`. A fresh session reading only `process.md` must be able to run any stage.
- **No fact lost in de-dup.** Because content is duplicated today, the migration must verify every MANDATORY clause survives in exactly one new home (checklist in the plan: enumerate each current bullet → new file).
- **Rule edits are pre-authorized for THIS phase** (owner-authorized restructure). After it, `.claude/rules/*` is read-only again.
- **Deferred spec rules must stay valid** — leaving them in `CLAUDE.md` is intentional; do not orphan or half-move them.
- **Hand-off discipline during transition** — this phase's OWN hand-off + backlog row follow the CURRENT paths until the move lands, then flip to `docs/development/`.

## 10. Acceptance

- A fresh session, reading only the EAGER tier (thin `CLAUDE.md` + `process.md` + domain rules), can correctly start ANY stage by following the route to invoke the right `dev-*` skill.
- Every MANDATORY clause from today's `CLAUDE.md` + `development-plan.md` exists in exactly one new home (no loss, no duplication) — verified by a migration checklist.
- `docs/development/{process,plans,handoff}/` + `backlog.md` populated; `docs/plans/` + `docs/handoff/` + `.claude/rules/development-plan.md` gone.
- Grep: no stale `docs/plans/` / `docs/handoff/` / `development-plan.md` references outside `docs/development/` (and git history).
- `.claude/rules/` contains no file the cycle needs to edit (backlog lives under `docs/`).
- Eager per-session governance weight drops materially (thin `CLAUDE.md` + ~30-line `process.md` vs today's ~34 KB pair).

## 11. Out of scope (explicit)

Spec-sync / English-skills / RU/UZ-table / drift-lock rule consolidation into `.claude/rules/specs.md` (its OWN later design — stays in `CLAUDE.md` here) · brain specs → `ai/skills/` (ai phase) · product & system specs (untouched) · `scripts/` (ai phase) · `apps/`+`deployment/` (phase 2) · the two stray `scripts/*.md` dev how-tos (→ `deployment/dev/`, apps phase) · any code or behaviour change · path-scoping the 12 domain rules (a future slimming, not now).
