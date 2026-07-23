# selfheal-ф5 — CLAUDE.md rewrite — Implementation Plan

**Goal:** Rewrite the root `CLAUDE.md` into the D4 principles-only brain (~≤60 lines): D4 blocks ·
D13 "where to find things" map · D28 "# Compact instructions" section; everything else moves to
rules (pure verbatim moves through the open `/prove-pure-move` door) or dies as a duplicate — under
a zero-broken-links guard, with the CLAUDE.md door opening via the rules-gate afterwards (owner
decision 2026-07-23).

**Architecture:** Text restructure, no runtime code. New auto-loaded rules receive the unique
content (`claude-budget.md`, `architecture.md`, `markdown-style.md`, additions to `process.md` /
`dev-setup.md`); duplicates die; every citation of moved text is repointed and pinned by extending
the existing guard file `tests/test_selfheal_guards.py` (hand-off gotcha: extend, never a second
mechanism). Two owner checkpoints: the hook-batch click (T3) and the rewritten-CLAUDE.md «ok» (T4).

**Tech stack:** markdown estate files · pytest drift-locks (stdlib only) · bash hook + battery-c
sandbox · `/prove-pure-move` (md mode).

## Global constraints
- Design: `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` §D4/§D13/§D28/§D18/§I —
  the ONE design for all nine phases; read FIRST.
- New CLAUDE.md size cap: **≤60 lines** (design D4 target ~40; cap enforced by guard test).
- Pure verbatim moves = OPEN door via `/prove-pure-move <base> md` (own commit, proof in the
  commit message). ANY reworded content = the owner-reviewed T4 diff — never mixed with moves.
- Hooks + `settings.json` = owner button (D18). T3 prepares diffs + green battery; owner says «да»
  in chat before anything lands in `.claude/hooks/`; `approved-config.sha256` regenerated after.
- Frozen limits (D22) untouched. Report = DB rows, no Telegram. Machine time UTC (D25).
- Rules-gate law: a commit ADDING an uppercase promise (MUST/NEVER/ALWAYS/FORBIDDEN/MANDATORY) to
  a rule must stage a `tests/**.py` / `.claude/hooks/*.sh` change, or the promise line itself must
  cite an existing guard file. Every task below staging rule edits also stages the guard test.
- Markdown style everywhere (incl. new rule files): no blank lines between bullet items.
- Test scope: `pytest tests/` is the ONE canonical done-command (`testing.md` §1).
- Language: all artifacts English.

## Skill audit trail (§2)
- `python-idioms` — READ: guard-test code style (EAFP file reads, tuples, comprehensions, ≤2 nesting).
- `python-testing-strategies` — READ: AAA, one concept per test. NOTE: its strict-mode default is
  overridden by project `testing.md` §1 (auto mode + xdist) — project rules win.
- `error-handling-patterns` — READ: minimal try scope in sweep loops — only `path.read_text()`
  inside `try`; `except (OSError, UnicodeDecodeError): continue` (mirrors the existing guards).
- `structured-logging` — READ: ф5 creates NO runtime code path → no events owed; `logging.md` is
  touched only to drop its stale mirror sentence.
- `dry` — READ (catalog check §3 below).
- `superpowers:writing-plans` — READ: task structure + No-Placeholders; cycle overrides applied
  (save path, no subagent header, no end-question).
- `harden-skill/claude-md.md` — READ: content routing tree used for the map; its Guardrails go
  stale at ф5 → synced in T6.
- SKIP `test-quality` — no complex business logic; drift-lock sweeps are its own "when NOT" case.
- SKIP `python-layered-architecture` — no new modules/layers (file map: *.md + one test file + one
  bash battery).
- SKIP `python-design-patterns` — no new abstraction/class/service.
- SKIP `async-python-patterns` — zero async code touched.
- SKIP `telegram-features`/`postgres-patterns`/`redis-patterns`/`fastapi-patterns`/
  `docker-patterns`/`docker-networking-images`/`python-performance` — no bot handler, SQL, Redis,
  API route, deployment or hot path in the file map.
- `context7` — N/A: no library/SDK named by any task. The one external fact (compaction mechanics)
  verified against official docs (ledger below).
- `tighten-types` / `try-except` — Execute-time audit skills, run on written code at dev-execute.

## External-API verification ledger (§3)
No library / SDK / DB surface is touched — no constructor/call/errors/retry rows apply. Verified
external + internal tool facts, each against a CURRENT source:
- [x] **Claude Code compaction mechanics (D28)** — verified 2026-07-23 via
  `code.claude.com/docs/en/context-window` («What survives compaction») + `/docs/en/memory`:
  there is NO documented "# Compact instructions" official mechanism. Documented reality:
  project-root CLAUDE.md is **re-injected from disk after compaction**; `/compact <focus>` takes
  manual focus instructions; path-scoped rules and nested CLAUDE.md are LOST until re-read.
  Consequence: the D28 section ships as a community-pattern instruction (CLAUDE.md sits in the
  summarized history AND is re-injected — both levers real), with provenance corrected. Design's
  "official mechanism" claim journaled as repair **132** (2026-07-23).
- [x] **CLAUDE.md size guidance** — same docs: official target "under 200 lines"; our 60-line cap
  is the design's own stricter bar (D4), not a doc figure.
- [x] **`/prove-pure-move` md mode** — read in full (`.claude/commands/prove-pure-move.md`): md
  mode keeps EVERY non-blank line (no import-stripping); intended edits appear as `<`/`>` and are
  eyeballed per its rule (i); copies show as `>`.
- [x] **rules-gate.sh contract** — read in full: `RULES` filter at
  `.claude/hooks/rules-gate.sh:25` (`^\.claude/rules/.+\.md$`), promise-word set, staged-guard OR
  promise-line-citation escape (repair 51), guard-strip check, fail-closed. Battery:
  `tooling/selfheal/batteries/battery-c.sh` cases 1–8b, `HOOKS_DIR`-parameterized sandbox.
- [x] **journal CLI** — exercised live 2026-07-23 (repairs 132, 133 written; consumer-shape probe).
- Deferrals: none.

## Catalog check (§3, REUSE-CATALOG)
Catalog checked: cards read `cards-libs.md`, `cards-lab.md`, `cards-libs-flows.md`,
`cards-libs-llm.md` + `docs/system/dry-registry.md`; `docs/system/dry-symbols/` shards N/A (no
`apps/`/`libs/` code touched — only `tests/test_selfheal_guards.py`). Reuse probe RE-RUN
2026-07-23 (`uv run python -m tooling.dry.probe.reuse_probe "claude-md size shape guard test,
stale citation repoint guard, architecture rule file, budget rule file, markdown style rule"`):
no estate-maintenance neighbour; only unrelated `apps/potential` render duplicate families.
Nearest components: the sweep pattern of `tests/test_selfheal_guards.py::
test_no_references_to_dead_accumulators` — REUSED (extended with a second tuple + the shape test,
same file, per the hand-off gotcha); `/prove-pure-move`, `rules-gate.sh`+`battery-c.sh`,
`docs/system/tooling/selfheal.md` §Journaling — all reused. Nothing new is authored where a
neighbour exists.

## Relocation path-grep (§3)
No FILE is moved or renamed in ф5 (text moves only) — the file-relocation grep is N/A. Its
text-move equivalent, the full-repo citation sweep, was run at Plan (2026-07-23): the ONLY
citations of CLAUDE.md's moved/dying sections live in `.claude/` (list in the Map below); `ai/`,
`apps/`, `libs/`, `docs/system/`, `tooling/`, `scripts/`, `db/`, `webapp/` are clean.

## Clarify log — all resolved, nothing open
1. **CLAUDE.md door after ф5** — owner 2026-07-23: «1а, как в дизайне» → OPEN via rules-gate
   (D18 row "Rules + CLAUDE.md"). Mechanics: T3 (hook diff + battery + owner click), T5 (doors row).
2. **Sign-off mechanics** — owner 2026-07-23: pure verbatim moves commit autonomously with
   `/prove-pure-move` proof; the fully rewritten CLAUDE.md is shown to the owner in chat at T4,
   his «ok» gates that single commit.
3. **Governance text home** — owner challenged keeping the long block; per design D15 the doors
   table in `selfheal.md` IS the authority; CLAUDE.md keeps ONE governance line; the old
   «owner-governed» block + its 3 standing exceptions die as superseded (skills/rules doors are
   open; the restructure exception lives on in `process.md` Hard boundaries; the dry-autonomy
   exception is subsumed by the open skills door).
4. **Budget line** — design D4's "bot AI budget $200/mo one line" is SUPERSEDED by the owner-locked
   correction 2026-07-22 (shared Max 20x subscription, no $200 pool — hand-off LOCKED, do not
   re-ask): the new line names the shared rate limit; the full corrected block moves verbatim to
   `.claude/rules/claude-budget.md`.
5. **D28 provenance** — "# Compact instructions" is NOT an official mechanism (ledger above);
   shipped as guidance; repair 132.
6. **Header** — «Call Bot» → «Clinic Bot», one monorepo line (D4; the old header is the design's
   live LIE example).
7. **Commands door gap** — `selfheal.md` doors table lacks a Commands row though D19 grants that
   door; OUT of ф5 scope; journaled as repair **133** (proposal, owner wording).
8. **Anchor timing** — the `"During development"` dead-anchor enters the guard tuple only at T4:
   until the rewrite lands, CLAUDE.md's own `## During development` heading would false-hit it.
9. **Anchor spelling (Execute amendment, 2026-07-23)** — the Plan's anchor strings drop the
   backticks that the real citations carry: `dependency-injection.md:19` and `process.md:30` write
   `` `CLAUDE.md` «…» ``, while `dev-hand-off/SKILL.md:74` and `require-agent-model-tag.sh:3,13`
   write it bare. As drafted the guard was VACUOUSLY GREEN (proven at Execute: PASS where the plan
   predicted 1 offender). Fix: the sweep strips backticks from the scanned text before matching, so
   ONE anchor form catches both spellings — every anchor string in T1/T2/T4/T5 stays as written.
   RED restored: exactly `\.claude/rules/dependency-injection.md -> CLAUDE.md «Claude budget»`.

## The Map — every current CLAUDE.md block → destination (read before any task)
Current file: 85 lines, headings pinned 2026-07-23 (`grep -n "^#" CLAUDE.md`).

| # | Block (lines) | Destination | How |
|---|---|---|---|
| 1 | `# Call Bot` header + intro (1–4) | rewritten header `# Clinic Bot` + one monorepo line | T4 (reword) |
| 2 | `## Stack` (5–10) | `.env`-mirrors-prod line → `dev-setup.md` §Environment (T1); Python/uv + run + lint lines DIE (duplicates of `dev-setup.md` Prerequisites/Running; `/lint` reachable via the map) | T1 + T4 |
| 3 | `## Development process` (11–14) | stays, compressed to 2 lines | T4 (reword) |
| 4 | `## Self-heal order` (15–20) | stays as-is (already the ф1 D3 block) | T4 (keep) |
| 5 | `## …owner-governed` (21–27) | DIES (superseded by the doors table — Clarify 3); ONE governance line remains | T4; citation repoint T2 |
| 6 | `## Propose improvements` (28–36) | DIES (duplicate of `selfheal.md` order + `dev-hand-off` §proposals + spec §Journaling) | T4; citation repoint T2 |
| 7 | `## Claude budget` (37–41) | **verbatim move** → NEW `.claude/rules/claude-budget.md`; 1-line pointer stays | T1 (move) + T4 (line) |
| 8 | `## Agent model tiers` (42–53) | DIES (canonical: `.claude/rules/agent-models.md`, design §C); its NOTE deleted same commit | T4; hook message repoint T3 |
| 9 | `## During development` (54–67) | 4 unique bullets (Async · State · Monorepo boundaries · Architecture-up-front+DRY) **verbatim move** → NEW `.claude/rules/architecture.md` (T2); skill-pointer bullets (Architecture/Design/Perf/DB) DIE into the D13 map; Bilingual DIES (dup `templates.md` §11); Logging DIES (dup `logging.md`; its "short mirror" sentence dropped T2); Evidence bullet → principles line (T4) | T2 + T4 |
| 10 | `## Pre-deploy gate` (68–70) | **verbatim move** → `process.md` new section | T2 |
| 11 | `## Git workflow` (71–75) | detail bullets **verbatim move** → `process.md` new section; 1-line principle stays | T2 + T4 |
| 12 | `## Scratch & throwaway` (76–78) | compressed to a principles line (+ `docs/compact-snapshots/` owner exception, D29-M) | T4 (reword) |
| 13 | `## Reference paths` (79–83) | replaced by the D13 "Where to find things" map | T4 (reword) |
| 14 | `## Markdown style` (84–85) | **verbatim move** → NEW `.claude/rules/markdown-style.md` | T2 |
| — | NEW: STRICT ENGLISH · scalability · reuse-before-new principles; `# Compact instructions` | born in the rewrite (D4/D28) | T4 |

**Citation repoints (zero-broken-links inventory — complete, from the Plan sweep):**
| Cite site | Today points at | Repointed to | Task |
|---|---|---|---|
| `.claude/rules/dependency-injection.md:19` | `CLAUDE.md` «Claude budget» | `.claude/rules/claude-budget.md` | T1 |
| `.claude/rules/process.md:30` | `CLAUDE.md` «owner-governed» | the doors table, `.claude/rules/selfheal.md` | T2 |
| `.claude/rules/logging.md:2` | "CLAUDE.md (During development) carries a short mirror" | sentence dropped (no mirror after ф5) | T2 |
| `.claude/skills/dev-hand-off/SKILL.md:74` | `CLAUDE.md` «Propose improvements» | `docs/system/tooling/selfheal.md` §Journaling | T2 |
| `.claude/skills/dev-design/SKILL.md:182` | `"During development"` + rules | `.claude/rules/*` (incl. `architecture.md`) | T2 |
| `.claude/hooks/require-agent-model-tag.sh:3,13` | `CLAUDE.md` «Agent model tiers» | `.claude/rules/agent-models.md` | T3 (owner click) |
| `.claude/rules/agent-models.md:3–4` (NOTE) | "until the ф5 rewrite drops it" | NOTE deleted | T4 |
| `.claude/rules/selfheal.md:32` (doors row) | "CLOSED … revisited at the ф5" | OPEN via rules-gate | T5 |
| `.claude/skills/harden-skill/claude-md.md:76–80` | owner-governed guardrails + preserve-list | doors-aware guardrails + new shape | T6 |

## Norms & safeguards
- Every task = its own commit; rollback = `git revert <that sha>`.
- Verbatim means verbatim: delta edits only; `/prove-pure-move <pre-task-sha> md` after every move
  commit; intended `<`/`>` lines (repoints, `##`→`#` heading rank) enumerated in the commit message.
- The guard tuple `_DEAD_CLAUDE_ANCHORS` only GROWS; every rules commit stages the guard test file
  (satisfies rules-gate mechanically AND pins the repoint).
- No content invention: every moved line's source is a CLAUDE.md line range in the Map.
- Naked promises relocated as-is (500ms, Redis-state) — pre-existing guard debt, NOT new promises;
  surfaced in the Execute owner report, not silently "fixed".
- Test code: ≤88 cols, stdlib only, mirrors existing guard style in the same file.

---

## Task graph
T1 → T2 → T3 (owner click) → T4 (owner «ok») → T5 → T6. Strictly sequential — every task edits
CLAUDE.md, the guard file, or artifacts the next task's proof depends on. No `[P]` tasks.

### Task 1: Budget rule (pure move) + first guard anchor
**Files:**
- Create: `.claude/rules/claude-budget.md`
- Modify: `CLAUDE.md` (cut lines 37–41), `.claude/rules/dependency-injection.md:19` (one
  citation), `tests/test_selfheal_guards.py` (append tuple + test)
**Interfaces:**
- Consumes: current CLAUDE.md «Claude budget» block (lines 37–41).
- Produces: `.claude/rules/claude-budget.md` (auto-loads); `_DEAD_CLAUDE_ANCHORS: tuple[str, ...]`
  and `test_no_stale_claude_md_citations()` in `tests/test_selfheal_guards.py` — later tasks ONLY
  append strings to this tuple.

- [ ] **Step 1: Write the failing guard test** — append to `tests/test_selfheal_guards.py`
  (below `test_no_references_to_dead_accumulators`, reusing `_SCANNED_DIRS`/`iter_repo_files`):

```python
# f5 zero-broken-links guard (design §I precedent, hand-off gotcha: extend this
# file, never a second mechanism). Each string is a citation form of a
# CLAUDE.md section that f5 moved or killed — a live hit is a broken pointer.
_DEAD_CLAUDE_ANCHORS = (
    "CLAUDE.md «Claude budget»",
)


def test_no_stale_claude_md_citations() -> None:
    offenders: list[str] = []
    scanned = 0
    this_file = Path(__file__).resolve()
    for path in iter_repo_files():
        relative = path.relative_to(_REPO_ROOT)
        if path.resolve() == this_file:
            continue
        if relative.parts[0] == "docs" and relative.parts[1:2] == ("development",):
            continue  # ephemeral cycle artifacts legitimately narrate the move
        if relative.parts[0] not in (*_SCANNED_DIRS, "CLAUDE.md"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        # Citations write the filename both bare and as `CLAUDE.md` — strip the
        # backticks so ONE anchor form catches both spellings.
        text = text.replace("`", "")
        for anchor in _DEAD_CLAUDE_ANCHORS:
            if anchor in text:
                offenders.append(f"{relative} -> {anchor}")
    assert scanned > 100, f"the sweep only reached {scanned} files"
    assert offenders == [], "stale CLAUDE.md citations:\n" + "\n".join(offenders)
```

- [ ] **Step 2: Run — expect FAIL.** `pytest tests/test_selfheal_guards.py::test_no_stale_claude_md_citations -v`
  → FAIL with exactly `\.claude/rules/dependency-injection.md -> CLAUDE.md «Claude budget»`
  (RED proven at Plan: 1 live hit).
- [ ] **Step 3: Move the block.** Create `.claude/rules/claude-budget.md` = CLAUDE.md lines 37–41
  verbatim, with only the heading rank changed (`## Claude budget — bot surfaces (corrected
  2026-07-22, owner-approved)` → `# Claude budget — bot surfaces (corrected 2026-07-22,
  owner-approved)`). Delete lines 37–41 from `CLAUDE.md` (heading included; the 1-line pointer is
  T4's, not this task's).
- [ ] **Step 4: Repoint DI.** In `.claude/rules/dependency-injection.md:19` replace
  `see \`CLAUDE.md\` «Claude budget»` → `see \`.claude/rules/claude-budget.md\``.
- [ ] **Step 5: Run — expect PASS.** Same command as Step 2 → PASS. Then full `pytest tests/` →
  all green.
- [ ] **Step 6: Commit + proof.** `git add -A && git commit` (message: `feat(selfheal f5): move
  Claude-budget block to rules/claude-budget.md (pure move + DI repoint + citation guard)`).
  Then `/prove-pure-move HEAD~1 md` — expect: block lines unchanged as a multiset; intended
  `<`/`>`: the heading rank pair, the DI citation pair, the test-file additions. Paste the
  eyeball verdict into the ledger.

**DoD:** rule file exists and auto-loads (no `paths:` frontmatter); `grep -rn "CLAUDE.md «Claude
budget»" .claude/ tests/ tooling/` → 0 hits; suite green.
**Risk/rollback:** one revert restores block + citation; guard test reverts with it.

### Task 2: Engineering/process/markdown moves + 4 repoints
**Files:**
- Create: `.claude/rules/architecture.md`, `.claude/rules/markdown-style.md`
- Modify: `CLAUDE.md` (cut moved lines), `.claude/rules/process.md` (2 new sections + 1
  repoint), `.claude/rules/dev-setup.md` (1 line), `.claude/rules/logging.md:2`,
  `.claude/skills/dev-hand-off/SKILL.md:74`, `.claude/skills/dev-design/SKILL.md:182`,
  `tests/test_selfheal_guards.py` (append 2 anchors)
**Interfaces:**
- Consumes: `_DEAD_CLAUDE_ANCHORS` from T1.
- Produces: `.claude/rules/architecture.md` + `.claude/rules/markdown-style.md` (auto-load);
  `process.md` sections «Pre-deploy gate — MANDATORY» + «Git workflow».

- [ ] **Step 1: Extend the guard (failing first).** Append to `_DEAD_CLAUDE_ANCHORS`:
  `"CLAUDE.md «owner-governed»"` and `"CLAUDE.md «Propose improvements»"` (NOT
  `"During development"` — Clarify 8). Run
  `pytest tests/test_selfheal_guards.py::test_no_stale_claude_md_citations -v` → FAIL with 2
  offenders: `.claude/rules/process.md`, `.claude/skills/dev-hand-off/SKILL.md`.
- [ ] **Step 2: Create `.claude/rules/architecture.md`** — the 4 unique «During development»
  bullets, verbatim from CLAUDE.md (Map row 9), under a new H1:

```markdown
# Architecture — monorepo invariants
- **Async** — `asyncio.gather` / `TaskGroup`; heavy work via `fire_and_forget_*`; trainee MUST NOT wait >500ms for any UI response.
- **State** — every per-user / per-session state lives in Redis; a bot restart MUST NOT lose any in-progress flow. Only truly process-local state (asyncio.Task strong-reference sets, lossy TTLCaches with acceptable post-restart cache miss) may live in memory.
- **Monorepo boundaries** — cross-project imports (`call_bot` ↔ `potential` ↔ `qa` ↔ `visa`) FORBIDDEN; shared → `libs/` (drift-locked).
- **DRY** — extract duplication (in-project → `common/`; across → `libs/`; rule of three).
- **Architecture up front** — scalable patterns from the start, NO speculative abstraction (YAGNI). Stack LOCKED: modular monolith, layered via Dishka, in-process — NO microservices / broker / CQRS without sign-off.
```

  (Only the H1 line is new; every bullet is byte-identical to its CLAUDE.md source line.)
- [ ] **Step 3: Create `.claude/rules/markdown-style.md`** — CLAUDE.md lines 84–85 verbatim under
  `# Markdown style` (heading rank change only).
- [ ] **Step 4: Extend `process.md`.** Append two sections BEFORE «Hard boundaries», verbatim from
  CLAUDE.md lines 68–70 and 72–75 (the three Git bullets; the `##` headings kept as-is).
- [ ] **Step 5: `dev-setup.md`** §Environment gains the verbatim line from CLAUDE.md:7:
  `- \`.env\` mirrors prod; \`.env.test\` for local dev (\`ENV=test\`).`
- [ ] **Step 6: Cut the moved lines from `CLAUDE.md`** (Map rows 2, 9-unique, 10, 11-detail, 14).
  Blocks 5/6/8 and the duplicate bullets stay UNTOUCHED until T4 (they die by rewording — owner
  diff).
- [ ] **Step 7: Repoints.**
  `process.md:30`: `(see \`CLAUDE.md\` «owner-governed»)` → `(the doors table:
  \`.claude/rules/selfheal.md\`)`.
  `logging.md:2`: `Canonical logging rules for the monorepo. \`CLAUDE.md\` (During development)
  carries a short mirror.` → `Canonical logging rules for the monorepo.`
  `dev-hand-off/SKILL.md:74`: `see CLAUDE.md «Propose improvements»` → `usage:
  \`docs/system/tooling/selfheal.md\` §Journaling`.
  `dev-design/SKILL.md:182`: replace the `"During development" + \`.claude/rules/*\`` phrase with
  `\`.claude/rules/*\` (incl. \`architecture.md\`)` (read the surrounding sentence first; keep its
  meaning).
- [ ] **Step 8: Run — expect PASS.** Guard test green; full `pytest tests/` green.
- [ ] **Step 9: Commit + proof.** Own commit (`feat(selfheal f5): move engineering/process/markdown
  blocks to rules (pure moves + 4 repoints)`); `/prove-pure-move HEAD~1 md`; eyeball verdict:
  multiset unchanged except the enumerated repoint pairs + 2 new H1 lines + guard-test additions.

**DoD:** 3 rule homes live; `grep -rn "«owner-governed»\|«Propose improvements»" .claude/` hits
only `selfheal`-plan/journal artifacts under `docs/development/` (exempt); suite green.
**Risk/rollback:** one revert; no runtime behaviour involved.

### Task 3: Hook batch — rules-gate covers CLAUDE.md (OWNER CLICK)
**Files:**
- Create: `others/selfheal-f5-hooks/rules-gate.sh`, `others/selfheal-f5-hooks/require-agent-model-tag.sh`
  (staged copies; `others/` is gitignored — the diffs land in `.claude/hooks/` only on the click)
- Modify: `tooling/selfheal/batteries/battery-c.sh` (new cases), then — owner click —
  `.claude/hooks/rules-gate.sh`, `.claude/hooks/require-agent-model-tag.sh`,
  `.claude/approved-config.sha256`
**Interfaces:**
- Consumes: `battery-c.sh` `HOOKS_DIR` parameterization (proven ф2 pattern).
- Produces: rules-gate that treats root `CLAUDE.md` as a gated rule — T4's rewrite commits under
  it; the door T5 flips open.

- [ ] **Step 1: Stage the rules-gate diff.** Copy `.claude/hooks/rules-gate.sh` to
  `others/selfheal-f5-hooks/` and apply TWO deltas:
  line 25: `grep -E '^\.claude/rules/.+\.md$'` → `grep -E '^(\.claude/rules/.+\.md|CLAUDE\.md)$'`;
  guard-strip check: `grep -rql -- "$base" "$ROOT/.claude/rules/"` → add `"$ROOT/CLAUDE.md"` as a
  second search root. Comment header gains one line naming the ф5 extension.
- [ ] **Step 2: Stage the tag-hook repoint.** Copy `require-agent-model-tag.sh`; replace BOTH
  occurrences of `CLAUDE.md «Agent model tiers»` (lines 3, 13) with
  `.claude/rules/agent-models.md`. No logic change.
- [ ] **Step 3: Write failing battery cases.** Append to `battery-c.sh` after case 8b:
  case 8c «CLAUDE.md promise edit, no guard staged → exit 2» (sandbox repo: commit staging a
  CLAUDE.md diff adding `MUST`), case 8d «same + staged tests/x.py → exit 0», case 8e «CLAUDE.md
  non-promise edit → exit 0». Run `HOOKS_DIR=others/selfheal-f5-hooks bash
  tooling/selfheal/batteries/battery-c.sh` → cases 8c–8e PASS on the staged set; run against the
  INSTALLED set (`bash tooling/selfheal/batteries/battery-c.sh`) → case 8c FAILs (old gate ignores
  CLAUDE.md) — that asymmetry IS the RED proof of the extension.
  **Execute amendments (2026-07-23):** (a) the plan's "case 9/9b/9c" numbering COLLIDES — cases
  9–16 already belong to `selfheal-write-gate` / watchman / harden-marker; the new cases are 8c/8d/
  8e so the rules-gate block stays contiguous. (b) `others/selfheal-f5-hooks/` must be a copy of
  the WHOLE `.claude/hooks/` dir, not two lone files: `rules-gate.sh` sources `lib-git-classify.sh`
  from beside itself and fail-closes without it (that is exactly what case 8b proves).
- [ ] **Step 4: OWNER CHECKPOINT.** Show the owner in chat: both diffs (`diff -u` installed vs
  staged) + the battery result table. Wait for his «да». NOTHING in `.claude/hooks/` changes
  before it.
- [ ] **Step 5: Install on «да».** Copy both staged files over `.claude/hooks/`; regenerate the
  stamp: `bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`.
- [ ] **Step 6: Verify.** `bash tooling/selfheal/batteries/battery-c.sh` (installed dir) → ALL
  cases incl. 9/9b/9c PASS; `pytest tests/` → green (incl.
  `test_settings_and_hooks_match_owner_approved_sha`).
- [ ] **Step 7: Commit** (`feat(selfheal f5): rules-gate covers root CLAUDE.md + tag-hook repoint
  (owner-approved batch)` — the commit carries hooks + sha + battery; the rules-gate sees no rule
  file staged → passes).

**DoD:** case 9 blocks / 9b passes on the installed gate; sha test green; the hook messages no
longer cite the dying CLAUDE.md section.
**Risk/rollback:** revert the commit AND regenerate the sha from the reverted tree (same
`lib-config-sha.sh` command) — the stamp must always match the owner-approved state.

### Task 4: The CLAUDE.md rewrite (OWNER «ok» on the full text)
**Files:**
- Modify: `CLAUDE.md` (full rewrite to the draft below), `.claude/rules/agent-models.md` (delete
  the NOTE, lines 3–4), `tests/test_selfheal_guards.py` (shape test + 3 anchors)
**Interfaces:**
- Consumes: T1–T3 results (moved blocks gone, gate live).
- Produces: the ≤60-line brain; `test_claude_md_rewrite_shape()` — the mechanical guard the open
  door relies on (T5 cites it).

- [ ] **Step 1: Write the failing shape test** (same guard file):

```python
def test_claude_md_rewrite_shape() -> None:
    text = (_REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    assert len(lines) <= 60, (
        f"CLAUDE.md is {len(lines)} lines — the f5 cap is 60 (design D4: "
        "principles only; move detail to rules/skills)"
    )
    for required in (
        "# Clinic Bot",
        "## Self-heal order",
        "# Compact instructions",
        ".claude/rules/selfheal.md",
    ):
        assert required in text, f"required CLAUDE.md block missing: {required}"
```

- [ ] **Step 2: Run — expect FAIL** (RED proven at Plan: 85 lines… minus T1/T2 cuts still >60 with
  blocks 5/6/8/9-dup intact; header still `# Call Bot`; no compact section). Command:
  `pytest tests/test_selfheal_guards.py::test_claude_md_rewrite_shape -v`.
- [ ] **Step 3: Rewrite CLAUDE.md to this draft** (final wording may only shrink; content set is
  FIXED — additions need the owner):

```markdown
# Clinic Bot
Monorepo of the clinic's Telegram surfaces: обзвон (`apps/call_bot`) · потенциальные (`apps/potential`) · lab (`apps/lab`) · doctor (`apps/doctor`) · qa assistant (`apps/qa`) · ad intake (`apps/ad_telegram`) · Mini App (`webapp/`). A new project must NOT grow this file.

## Development process — MANDATORY
Every feature moves through Design → Plan → Execute → Post-work, each a FRESH `/clear`'d session.
At session START read `.claude/rules/process.md` (the route) and follow it EXACTLY.

## Self-heal order — MANDATORY
Tripping over a broken instruction = an estate defect → repair it through an open door or
journal it to the selfheal DB — never walk past silently (doors + ruler:
`.claude/rules/selfheal.md`). After significant work: self-review with fresh eyes (ruler §9).
Never grade your own repair.

## Principles — MANDATORY, one line each
- STRICT ENGLISH everywhere — code, comments, any file, backlog, commits. The exceptions are enumerated by skills/rules: user-facing strings via `_t(ru, uz)`, RU/UZ verbatim tables, persisted RU enums.
- Evidence or it didn't happen — every "done / clean / green / verified" claim carries its proof: the command + result, a file:line, or a commit sha. A claim you cannot prove is written as NOT DONE.
- Throwaway files ONLY in `others/` (gitignored). Owner-granted exception: `docs/compact-snapshots/` (gitignored, drift-locked).
- Scalability without littering — no new files at the repo root; a new thing = a folder designed for growth; tools live in the tools' home.
- Reuse before new — check the `dry` catalog before authoring any component; rule of three, no speculative abstraction.
- Doors — hooks, `settings.json`, prod brains (`ai/**`): owner's button ONLY. Every other estate door: the table in `.claude/rules/selfheal.md`.
- Git — `master` = dev, `main` = prod. Any push or deploy: owner's explicit ask. Only the dev cycle's own commits are pre-authorized (`.claude/rules/process.md`).
- Claude budget — every Claude surface runs on the shared Max 20x subscription; the scarce resource is the shared RATE LIMIT, not dollars. Detail: `.claude/rules/claude-budget.md`.

## Where to find things
- Feature behaviour truth (consult BEFORE changing a feature): `docs/system/apps/<proj>/` + `docs/system/libs/`; user-behavior skills: `ai/surfaces/qa-assistant/<proj>/skills/`.
- Technical knowledge: skills, found by description. Reuse: the `dry` skill. Estate repair: `harden-skill` + `.claude/rules/selfheal.md`.
- Process route: `.claude/rules/process.md`; stage skills `.claude/skills/dev-*`. Lint/types: `/lint`.
- Code rules (auto-load): `.claude/rules/*.md`. Backlog: `docs/development/backlog.md`; designs+plans: `docs/development/plans/`; hand-offs: `docs/development/handoff/`.

# Compact instructions
When compacting, ALWAYS preserve: the current stage/task and its exact next step · open owner questions and his answers · exact paths of files being edited · exact error texts · uncommitted-work state. A pre-compaction snapshot of this session lives in `docs/compact-snapshots/` (gitignored) — grep it selectively, never read it whole.
```

  (≈45 lines. The map's `docs/system` + qa-assistant paths are the ф5-true homes; ф8/ф9 repoint
  them when specs/user-behavior migrate — the citation guard will force it.)
- [ ] **Step 4: Delete the NOTE** in `.claude/rules/agent-models.md` (lines 3–4, "NOTE: …drops it
  (design block C). While both exist, THIS file is the one that gets edited.").
- [ ] **Step 5: Append the last anchors** to `_DEAD_CLAUDE_ANCHORS`:
  `"CLAUDE.md «Agent model tiers»"`, `"until the ф5 rewrite"`, `"During development"`.
  Run the two guard tests → expect PASS only AFTER Steps 3–4 (before them: FAIL — offenders
  CLAUDE.md heading + agent-models NOTE).
- [ ] **Step 6: Full suite.** `pytest tests/` → green (invisible-unicode guard re-scans the new
  CLAUDE.md automatically).
- [ ] **Step 7: OWNER CHECKPOINT.** Paste the ENTIRE new CLAUDE.md into chat + the one-screen
  "what went where" list (the Map, one line per row). Wait for «ok». No commit before it.
- [ ] **Step 8: Commit** (`feat(selfheal f5): rewrite CLAUDE.md — principles + map + compact
  instructions (owner-approved)`). The extended rules-gate fires (CLAUDE.md staged, MANDATORY
  added) — the staged guard-test file satisfies it BY DESIGN; state that in the commit message.

**DoD:** `wc -l CLAUDE.md` ≤ 60; both guard tests green; owner's «ok» quoted in the ledger;
`grep -c "Agent model tiers" CLAUDE.md` = 0.
**Risk/rollback:** single revert restores the old brain; guard tests revert with it (same commit).

### Task 5: Open the door — selfheal.md row + spec check
**Files:**
- Modify: `.claude/rules/selfheal.md:32`, `tests/test_selfheal_guards.py` (1 anchor)
- Verify (no expected diff): `docs/system/tooling/selfheal.md`
**Interfaces:**
- Consumes: T3's live gate + T4's shape guard (the door's mechanical guard pair).
- Produces: the doors table truth other sessions act on.

- [ ] **Step 1: Anchor first (failing).** Append `"door revisited at the ф5"` — wait: that string
  lives in `.claude/rules/selfheal.md:32` AND the hand-off (exempt). Run the guard test → FAIL
  with the selfheal.md offender.
- [ ] **Step 2: Flip the row.** `.claude/rules/selfheal.md:32` becomes:
  `| Root \`CLAUDE.md\` (dev) | **OPEN — rules-gate live** (ф5: \`rules-gate.sh\` extended to root
  CLAUDE.md; shape guard \`tests/test_selfheal_guards.py::test_claude_md_rewrite_shape\`); a
  promise-adding edit must carry/keep a green guard, journal, own commit — owner veto is post-hoc |`
- [ ] **Step 3: Spec check.** `docs/system/tooling/selfheal.md` §«Doors and the circuit breaker»
  describes only the global `state.doors` switch and cross-links `.claude/rules/selfheal.md` for
  the category table — confirm NO stale sentence about the CLAUDE.md category door exists
  (`grep -n "CLAUDE" docs/system/tooling/selfheal.md`); expected: no edit needed. If a hit
  contradicts the flipped row — sync it in this commit via the harden `spec-template.md`
  self-review gate, and note it in the ledger.
- [ ] **Step 4: Run — expect PASS** (guard test; then full `pytest tests/`).
- [ ] **Step 5: Commit** (`feat(selfheal f5): open the root-CLAUDE.md door via rules-gate (doors
  table + anchor)`) — rules file staged + guard test staged → gate satisfied.

**DoD:** doors table shows OPEN with both guards named; zero live "revisited at the ф5" pointers
outside `docs/development/`.
**Risk/rollback:** revert = door falls back to CLOSED text — safe direction.

### Task 6: Knowledge-sync — harden insert `claude-md.md`
**Files:**
- Modify: `.claude/skills/harden-skill/claude-md.md:76–80` (Guardrails block only — delta, no
  full-file rewrite)
**Interfaces:**
- Consumes: T4's shipped shape, T5's door truth.
- Produces: a repair recipe whose guardrails match the post-ф5 estate.

Doc-template enumeration (the MANDATORY sync-task rule): `spec-template.md` — N/A (the selfheal
spec needed no change, T5 Step 3); `user-template.md` / `brain-template.md` — N/A (no user-facing
feature, no brain). The ONE sync target is the harden insert itself — edited directly per
`harden-skill/self-check.md` (it IS the repair skill; no outer template applies).

- [ ] **Step 1: RED.** `grep -n "owner-governed" .claude/skills/harden-skill/claude-md.md` → the
  Guardrails claim `EDIT only on the owner's explicit go` + a preserve-list naming the
  «owner-governed» blocks / budget notes / markdown style / mirror pattern — all four now
  contradict the shipped estate (door OPEN; block dead; budget in its rule; style in its rule;
  mirror gone). That grep output is the RED evidence.
- [ ] **Step 2: Delta-edit the Guardrails block** (lines 76–80) to:

```markdown
## Guardrails (house)
- Root `CLAUDE.md` + `.claude/rules/*` repair through the OPEN rules-gate door: a promise-adding
  edit must carry/keep a green guard (doors table: `.claude/rules/selfheal.md`). Hooks +
  `settings.json` stay the owner's button.
- Preserve on any rewrite: the Doors principles line, the Claude-budget pointer line (detail:
  `.claude/rules/claude-budget.md`), the «# Compact instructions» section, and the ≤60-line shape
  (guard: `tests/test_selfheal_guards.py::test_claude_md_rewrite_shape`).
```

- [ ] **Step 3: Re-run the RED grep** → 0 hits for the stale claims; run the harden
  `self-check.md` checklist over the edited insert (file <100 lines — owner spec in its header).
- [ ] **Step 4: Full suite** `pytest tests/` → green.
- [ ] **Step 5: Commit** (`feat(selfheal f5): sync harden claude-md insert to the post-f5 estate`).

**DoD:** insert ≤100 lines; no owner-governed/mirror claims; suite green.
**Risk/rollback:** one revert; skill content only.

---

## Spec-coverage map (hand-off SCOPE → tasks)
| Requirement (hand-off / design) | Where |
|---|---|
| Map every CLAUDE.md block to a destination BEFORE tasks | §The Map (this doc) |
| Which block moves where (rules / skill / dies) | §Map + T1, T2, T4 |
| Pure moves ≠ reworded moves, separated at Plan | §Map «How» column; T1/T2 vs T4 |
| D4 blocks + principles (~40-line target) | T4 (≤60 cap guarded) |
| D13 "where to find things" map content | T4 Step 3 draft |
| D28 "# Compact instructions" section text | T4 Step 3 draft (provenance: ledger + repair 132) |
| CLAUDE.md drops the agent-model-tier copy (§C) | T4 Steps 3–5 |
| Zero-broken-links guard over EVERY citation of moved text | T1/T2/T4/T5 anchors; inventory in §Map |
| Guard tests | T1 (citations), T4 (shape) |
| Door mechanics settled with the owner at Plan | Clarify 1–3; T3 + T5 |
| §I remaining repoints (file-accumulator deaths) | already dead (ф4 T10); guard untouched — verified, no ф5 work |
| Knowledge-sync of affected instruction docs | T6 (+ T5 Step 3 spec check) |

Orphan check: every task serves a mapped requirement; no task without a row, no row without a task.

## Out of scope
The TRIAL (owner-gated, after ф5) · ф6–ф9 · reopening `state.doors` (owner-only; the CATEGORY door
in T5 is a different switch — rule text, design D18) · commands-door row (repair 133, owner) ·
prod brains · Telegram delivery · frozen limits · any non-CLAUDE.md estate restructuring (ф7/ф8).

## Suggested skill/rule improvements (surfaced, NOT applied)
- Global `python-testing-strategies` teaches pytest-asyncio strict mode; this repo mandates auto
  mode (`testing.md` §1) — a one-line "project config wins" note would prevent drift (owner word).
- `process.md` «Hard boundaries» still says `.claude/rules/*` are READ-ONLY while the rules door
  is OPEN since ф2 — the sentence conflates cycle-work with estate-repair; candidate rewording via
  the open rules door (journal-worthy if it trips someone).

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every design decision routed: D4→T4, D13→T4, D28→T4 (+ledger), §C→T4,
  D18 door→T3/T5, pure-move door→T1/T2; terminology matches design (doors, anchors, ф5) and code.
- [x] COMPLETENESS: PASS — coverage map has no orphans; all 9 citation sites have tasks; blocks
  1–14 all mapped; clarify log closes with nothing open.
- [x] GRANULARITY: PASS — 6 tasks, each own commit, each independently rejectable (T1 budget move
  rejectable while T2 stands, etc.); no placeholder text (scan below).
- [x] DEPENDENCY: PASS — strict chain T1→T6 declared with reasons; no [P] claims; no migrations.
- [x] TESTABILITY: PASS — every task names exact test + run command + expected FAIL/PASS output;
  T3 uses the battery (bash) as its test with case-level expectations.
- [x] FRESH-EXECUTOR: PASS — full draft texts embedded (rule files, CLAUDE.md, guardrails); exact
  line numbers for every edit; owner-checkpoint protocol spelled out.
- [x] SAFETY: PASS — per-task rollback lines; both irreversible-ish moments are owner checkpoints
  (T3 Step 4, T4 Step 7); T3 rollback includes sha regeneration.
- [x] RELOCATIONS: PASS — no file moves; text-move citation sweep run repo-wide at Plan (only
  `.claude/` hits; table complete); §I accumulator deaths verified already-shipped (ф4).
- [x] OBSERVABILITY: N/A — no runtime code path is created or changed; the only Python is test
  code (logging.md's 100% capture governs behavioural code paths; none exist here). Journal rows
  132/133 recorded for the two Plan-time findings.
- [x] ERROR-SURFACING: N/A — no prod-reachable error path is touched; no user-facing surface.
- [x] GROUND-TRUTH: PASS — external ledger filled (compaction docs fetched 2026-07-23, cited;
  no library surface); internal facts pinned with file:line (rules-gate.sh:25, selfheal.md:32,
  agent-models.md:3, DI:19, process.md:30, logging.md:2, dev-hand-off:74, dev-design:182,
  claude-md.md:76–80, CLAUDE.md headings 1–85); journal CLI proven live (repairs 132/133).
- [x] CROSS-REFS: PASS — final grep over this doc: `Task N` refs (T1–T6) each point at the
  intended task; Map «Task» column matches task bodies; Clarify 8 ↔ T2 Step 1/T4 Step 5 agree.
- [x] RED-FIXTURES: PASS — citation guard proven red by live probe (3 stale-anchor hits counted
  2026-07-23); shape guard proven red (85 lines, `# Compact instructions` absent — `wc -l` +
  `grep -c` run 2026-07-23); battery case 9 red-by-construction against the INSTALLED gate
  (asymmetry step T3 Step 3). No already-green "failing" fixture.
- [x] PATH-PIN: PASS — every cited existing path verified by read/grep this session; created
  paths marked: `claude-budget.md` (T1), `architecture.md`/`markdown-style.md` (T2),
  `others/selfheal-f5-hooks/` (T3, gitignored).
- [x] BLAST-GREP: PASS — no DI/container change, no migration, no hardcoded-count test invalidated
  (checked: seed_estate keys CLAUDE.md by PATH, unchanged; invisible-unicode guard rescans
  content-agnostically; battery numbering is additive); no ban-/scope-list touched except
  `_DEAD_CLAUDE_ANCHORS` which this plan itself specifies — cross-checked against the plan's own
  mandated texts (new CLAUDE.md/rules contain none of the dead anchor strings).
- [x] REUSE-CATALOG: PASS — §Catalog check names the 4 card shards + registry read, the probe
  re-run, nearest components, and the reuse verdict (extend `test_selfheal_guards.py`, reuse
  `/prove-pure-move`, rules-gate + battery-c).
