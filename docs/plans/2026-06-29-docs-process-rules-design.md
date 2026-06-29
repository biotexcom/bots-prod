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
- **On-demand stage files are PLAIN FILES under `docs/development/process/`** (NOT skills) — read just-in-time by the cycle. (Skills-as-stages considered and rejected: extra machinery for internal docs that are always read in a known order.)
- **Backlog → `docs/development/backlog.md`** (one FILE, not a folder — it is one table-set; a folder is YAGNI). Co-located with the `plans/`+`handoff/` it indexes.
- **Consequence — `.claude/rules/` becomes fully read-only.** Moving the backlog table out removes the current sole exception («the only allowed touch on `development-plan.md` is the backlog row»). After this phase, `.claude/rules/*` is never edited by the cycle.
- **`development-plan.md` is DISSOLVED** — its content splits into the route + stage files + `backlog.md`. No file by that name remains.
- **`notes/` is NOT created** — the two stray dev how-tos (`scripts/dev_local_bot_api.md`, `scripts/migrate_to_local_bot_api.md`) go to `deployment/dev/` in the apps phase, not here.
- **DEFERRED to the future spec-rule design (NOT this phase):** the spec-pair / English-skills / RU/UZ-table / drift-lock rules. They REMAIN in `CLAUDE.md` verbatim through this phase so nothing is lost; the later phase extracts them into `.claude/rules/specs.md`.

---

## 3. Target layout

```
CLAUDE.md                         # THIN — eager (see §4.1)
.claude/rules/
  process.md                      # NEW — the route, eager, ~30 lines (§4.2)
  {logging,handlers,database,middleware,error-handling,
   templates,timezone,testing,security,dependency-injection,
   dev-setup,main}.md             # UNCHANGED domain rules — stay eager
  development-plan.md             # DELETED (dissolved)
docs/development/                 # NEW home for all process artifacts
  process/                        # on-demand stage rules (§4.3)
    design.md  plan.md  execute.md  post-work.md  hand-off.md
  backlog.md                      # the tables (§4.4) — freely editable data
  plans/      <feature>-design.md · <feature>.md   (was docs/plans/, 376 files)
  handoff/    <phase>.md                            (was docs/handoff/)
docs/<project>/ … docs/<project>/system/ …         # product/brain specs — UNTOUCHED
```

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

### 4.2 `.claude/rules/process.md` (route, eager, ~30 lines)
The always-on switch. Sections:
1. **The cycle** — Design → Plan → Execute → Post-work, each a FRESH session; end every step by writing the hand-off + committing.
2. **Stage → file table:**

   | Stage | Read FIRST |
   |---|---|
   | Design | `docs/development/process/design.md` |
   | Plan | `docs/development/process/plan.md` |
   | Execute | `docs/development/process/execute.md` |
   | Post-work | `docs/development/process/post-work.md` |
   | (writing any hand-off) | `docs/development/process/hand-off.md` |
3. **Where artifacts live** — backlog `docs/development/backlog.md`; active plans `docs/development/plans/`; active hand-offs `docs/development/handoff/`.
4. **Iron mandate** — at session start: open the phase's `docs/development/handoff/<phase>.md`, identify your stage, FULLY read the matching `process/<stage>.md`, then act. (Same force as today's «READ BEFORE EVERY STEP», but pulls ONE stage file, not the monolith.)
5. **`.claude/rules/*` is read-only** — the cycle edits only `docs/development/**` (pre-authorized); never a rules file.

### 4.3 `docs/development/process/*.md` (on-demand stage detail)
- **`design.md`** — `superpowers:brainstorming`; draft BOTH specs (manager behaviour + system) of every touched feature; write `docs/development/plans/YYYY-MM-DD-<feature>-design.md`; seed hand-off; `/clear`.
- **`plan.md`** — read `CLAUDE.md` + `process.md` + the design + the skill checklist IN MAIN CONTEXT (subagents forbidden); the FULL skill checklist + the **audit-trail** requirement (skills READ vs SKIPPED with one-line proof) live here; `superpowers:writing-plans` → `docs/development/plans/YYYY-MM-DD-<feature>.md` with TDD steps; re-review both specs; final task = write/refresh the spec PAIR; test-scope note (`pytest tests/call_bot tests/libs tests/potential`).
- **`execute.md`** — `superpowers:executing-plans`; task-by-task in main context; FINAL task finalizes the spec pair to match shipped code.
- **`post-work.md`** — STRICTLY SEQUENTIAL clean session: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`; subagents allowed ONLY in `review-pr` (skip+report if unavailable); then DELETE the plan + the hand-off + the backlog row; THEN seed the next phase's hand-off if one exists.
- **`hand-off.md`** — the full hand-off contract (currently the most-duplicated block): what a STRONG hand-off must carry (links, 4-stage checklist + commit hashes, WHAT/LOCKED decisions, SCOPE, READ-FIRST, GOTCHAS, precise `NEXT:`, OUT-of-scope); the action rules (create / update / delete, when, by whom, the grounded Post-work seed exception); the «write only what you have context for» rule; phase-switch rules. Read whenever a session writes/updates a hand-off.

### 4.4 `docs/development/backlog.md` (data)
- The per-area tables verbatim from today's `development-plan.md` §Backlog: `call_bot`, `potential`, `ad_telegram`, `ad_whatsapp`, `qa`, `infra`, `medtrack` (with their group headers/notes).
- A 2-line header: «pending work only; completed phases live in `git log` + `docs/development/plans/`; row format = title · Status (`NEXT: <step> · hand-off: …`) · Design · Plan».
- Freely editable (under `docs/`). The cycle adds/updates/deletes rows here — no longer in a rules file.

---

## 5. Content-migration map (where each current block goes)

| Current location | Block | New home |
|---|---|---|
| `CLAUDE.md` | Development cycle (4 steps) | `process.md` §1 (brief) + `process/*.md` (detail) |
| `CLAUDE.md` | Hand-off file — MANDATORY | `process/hand-off.md` |
| `CLAUDE.md` | Phase rules → phase-completion | `process/post-work.md` |
| `CLAUDE.md` | Phase rules → read-before-step | `process.md` §4 |
| `CLAUDE.md` | Phase rules → editing-rules-forbidden | `process.md` §5 + thin CLAUDE.md |
| `CLAUDE.md` | spec-sync / assistant-delivery / English-skills | **STAY (deferred)** |
| `CLAUDE.md` | identity / stack / budget / monorepo / git / pre-deploy / refs / md-style | **STAY (thin CLAUDE.md)** |
| `development-plan.md` | Cycle / Hand-off file | `process.md` + `process/hand-off.md` |
| `development-plan.md` | Skill checklist + Audit trail | `process/plan.md` |
| `development-plan.md` | Post-work (strict order) | `process/post-work.md` |
| `development-plan.md` | Test scope | `process/plan.md` + `process/execute.md` |
| `development-plan.md` | Phase entry format / completion | `process.md` + `backlog.md` header |
| `development-plan.md` | Backlog tables | `docs/development/backlog.md` |
| `development-plan.md` | Persistent project rules | spec-style/English-skills → **STAY (deferred)**; budget/bilingual/state/behavioural-log → folded into thin `CLAUDE.md` pointers / existing domain rules (no duplication) |

De-duplication is the rule: each fact lands in EXACTLY ONE file; the «mirror of CLAUDE.md» copies are collapsed, not moved twice.

## 6. File moves (process artifacts)

| From | To |
|---|---|
| `docs/plans/` (376 `.md`) | `docs/development/plans/` |
| `docs/handoff/` (`<phase>.md`) | `docs/development/handoff/` |
| (new) | `docs/development/process/{design,plan,execute,post-work,hand-off}.md` |
| (new) | `docs/development/backlog.md` |
| `.claude/rules/development-plan.md` | DELETED |
| (new) | `.claude/rules/process.md` |

`git mv` preserves history. The two stray `scripts/*.md` dev how-tos are NOT handled here (→ `deployment/dev/`, apps phase).

## 7. Path-citation rewrites

`docs/plans` / `docs/handoff` are cited in exactly **2 files** (grep 2026-06-29): `CLAUDE.md` + `.claude/rules/development-plan.md` — both are rewritten/dissolved here anyway. Also rewrite any in-repo doc that links them (the in-flight hand-off files themselves, design docs that reference sibling plans). Acceptance greps `docs/plans/` / `docs/handoff/` / `development-plan.md` → 0 stale references outside `docs/development/` and historical commit text.

The in-flight hand-offs (`libs-reorg.md`, `lab3-manager-wiring.md`) + their backlog rows move with the rest; their internal links re-point to `docs/development/…`.

## 8. Mini-research (confirm before Execute)

A ~10-min check (claude-code-guide / Claude Code docs) to confirm the loading model the tiers rely on:
1. Claude Code eager-loads `CLAUDE.md` + `.claude/rules/*.md` (already strongly evidenced — they appear as instructions; `session-start.sh` doesn't load them).
2. Claude Code does NOT eager-load `docs/**` (evidenced — no `docs/` file is in-session).
3. Whether `.claude/rules/` is loaded RECURSIVELY (sub-folders) — only matters if someone later nests rules; we sidestep it by putting stage files under `docs/`.
If (1)/(2) somehow differ, revisit before Execute. No code depends on this — pure loading behaviour.

## 9. Risks / gotchas

- **We rewrite the cycle rules while using them.** The hand-off cycle is governed by the very files being moved. Mitigation: do it in ONE Execute pass, and the NEW `process.md` + `process/*.md` must be self-consistent and complete before deleting `development-plan.md`. A fresh session reading only `process.md` must be able to run any stage.
- **No fact lost in de-dup.** Because content is duplicated today, the migration must verify every MANDATORY clause survives in exactly one new home (checklist in the plan: enumerate each current bullet → new file).
- **Rule edits are pre-authorized for THIS phase** (owner-authorized restructure). After it, `.claude/rules/*` is read-only again.
- **Deferred spec rules must stay valid** — leaving them in `CLAUDE.md` is intentional; do not orphan or half-move them.
- **Hand-off discipline during transition** — this phase's OWN hand-off + backlog row follow the CURRENT paths until the move lands, then flip to `docs/development/`.

## 10. Acceptance

- A fresh session, reading only the EAGER tier (thin `CLAUDE.md` + `process.md` + domain rules), can correctly start ANY stage by following the route to the right `process/<stage>.md`.
- Every MANDATORY clause from today's `CLAUDE.md` + `development-plan.md` exists in exactly one new home (no loss, no duplication) — verified by a migration checklist.
- `docs/development/{process,plans,handoff}/` + `backlog.md` populated; `docs/plans/` + `docs/handoff/` + `.claude/rules/development-plan.md` gone.
- Grep: no stale `docs/plans/` / `docs/handoff/` / `development-plan.md` references outside `docs/development/` (and git history).
- `.claude/rules/` contains no file the cycle needs to edit (backlog lives under `docs/`).
- Eager per-session governance weight drops materially (thin `CLAUDE.md` + ~30-line `process.md` vs today's ~34 KB pair).

## 11. Out of scope (explicit)

Spec-sync / English-skills / RU/UZ-table / drift-lock rule consolidation into `.claude/rules/specs.md` (its OWN later design — stays in `CLAUDE.md` here) · brain specs → `ai/skills/` (ai phase) · product & system specs (untouched) · `scripts/` (ai phase) · `apps/`+`deployment/` (phase 2) · the two stray `scripts/*.md` dev how-tos (→ `deployment/dev/`, apps phase) · any code or behaviour change · making stage rules into Skills (rejected — plain files).
