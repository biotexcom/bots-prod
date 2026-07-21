# Rules repair reference (`.claude/rules/*.md`)

Loaded from harden-skill when the TARGET is a rule file. MAP, not territory — re-verify every
mechanic against the §0 fetch (the OFFICIAL docs page `code.claude.com/docs/en/memory`, rules
sections — NOT the repo's own MEMORY.md) before relying on it.
Scope: PROJECT rules and user-level `~/.claude/rules/` alike — same pipeline, same governance
(caveat for user-level: `~/.claude` has no git — no revert, no history; extra care, always
owner-gated).

## Loading mechanics a repair must respect
- Rules are NATIVE: project `.claude/rules/*.md` + user-level `~/.claude/rules/`. User rules
  load BEFORE project rules — project wins on conflict.
- Discovery is RECURSIVE (subdirectories fine); symlinked rule files/dirs are supported
  (shared cross-project rules), circular symlinks handled.
- The only documented frontmatter field: `paths:` (glob list). No `paths:` → loads at launch
  with CLAUDE.md priority. With `paths:` → triggers when Claude READS a matching file, not on
  every tool use. A repair that moves code can silently UNSCOPE a rule (globs stop matching).
- Debug ground truth: the `InstructionsLoaded` hook logs exactly which instruction files
  loaded, when and why — use it to prove a path-scoped rule actually fires.
- UNDOCUMENTED (never assume): rule-vs-rule precedence inside one project; `@`-imports inside
  rule files; glob negation. A contradiction between two rules is a DEFECT to fix, not a
  precedence question to argue — the docs say conflicting instructions may be picked
  arbitrarily.

## Tool map & proof kit — when each runs
Two rule types, name them in every diagnosis: UNCONDITIONAL (no `paths:` — loads at launch,
always in context) and LAZY (`paths:` — loads when Claude reads a matching file).
EVERY repair:
- grep every claim to file:line; verify every `paths:` glob against the CURRENT tree.
- Load proof: read a matching file (lazy) / fresh-agent probe (unconditional).
SITUATIONAL:
- `InstructionsLoaded` hook — temporary "does not load" debugging; remove after diagnosis.
- Symlinks — sharing one rule set across projects (circulars handled).
- `claudeMdExcludes` setting — silencing irrelevant ancestor files in a monorepo.
Gotchas: `paths:` globs must be QUOTED (`"**/*.py"` — unquoted patterns break silently);
brace expansion `{a,b}` is supported; a critical creation-time rule stays WITHOUT `paths:`
ON PURPOSE — absence of scope is a decision, not an oversight.
NOT this file: hookify's `writing-rules` governs `.claude/hookify.*.local.md` pattern files —
creating a behavioural watcher routes to [hooks.md](hooks.md), not here.

## House cap & split law (owner spec)
Every rule file ≤100 lines — enforced by `tests/test_skill_size_drift.py`. Over the cap →
split by DOMAIN, children inherit the parent prefix (the live `handlers-*` precedent:
`handlers.md` keeps the always-true core + a pointer row; domain children gain `paths:`).
Never split mechanically by line count.
RENUMBERING IS A BREAKING CHANGE: rule sections are cited by number across the repo
(«DI §15», «testing.md #16», «§Integrity»). A repair preserves existing section numbers —
or runs a citation sweep (`grep -rn "<file> §" / "#N"` over docs/, .claude/, memory) and
repoints every hit in the SAME change. New content takes the next free number or its own
lettered slot, never a mid-file insert that shifts the rest.

## Rule lifecycle — born and retired, not only repaired
- BORN: through the content routing tree (domain knowledge → a `paths:` rule) or through
  observation + retro — never ad-hoc mid-task.
- RETIRED: the domain is deleted → the rule dies WITH a citation sweep (the orphan law);
  the promise is fully mechanized (a test/hook guards 100% of it) → the prose shrinks to a
  pointer at the guard.

## RED definitions for this type (prove BEFORE editing)
- **Unenforced absolute promise**: the rule guarantees ("always", "never", "MUST") and grep
  finds no drift-lock test / hook enforcing it — a promise without a deterministic guard is
  documentation, not behaviour.
- **Contradiction**: two rules (or a rule and CLAUDE.md) prescribe different things — Claude
  picks arbitrarily; the contradiction itself is the defect. Detection is honest: semantic
  conflicts are not grep-able — they surface through USE; the moment two rules collide in
  practice, that observation row IS the RED evidence.
- **Stale registry row**: a "keep this file in sync" table describes code that moved/renamed —
  grep the write-sites it cites.
- **Dead scope**: `paths:` globs no longer match the code they were written for — the rule
  silently stopped loading; prove via `InstructionsLoaded` (or a read of a matching file).
- **Loaded-but-ignored**: same failure mode as CLAUDE.md — usually an oversized always-on
  rule; the fix is path-scoping, not louder wording.

## Repair recipe
1. §0: marker + live fetch of the rules sections of `memory.md`.
2. Reality-audit every claim in the rule (grep file:line); check `paths:` globs against the
   CURRENT tree.
3. Prove the RED (all five above are grep/hook-provable — cheap and deterministic).
4. Fix by shape: promise → add the deterministic guard (drift-lock test or hook) or reword
   into guidance · oversized always-on rule → `paths:`-scope it or split by domain ·
   duplicated text → one canonical home + a pointer (house single-source discipline) ·
   contradiction → the owner decides which side survives.
5. GREEN: the exact grep/probe that proved RED now passes; a read of a matching file (or
   `InstructionsLoaded`) shows the rule loading where intended.

## Guardrails (house)
- **The rules door is OPEN, behind the rules-gate** (D18): an autonomous rule repair no longer
  waits for a per-case owner go — it MUST instead (a) run through this pipeline (§0 marker,
  same as any target); (b) stage or cite a deterministic guard for any added absolute promise
  in the SAME commit — the `rules-gate.sh` hook physically blocks a commit that adds
  MUST/NEVER/ALWAYS/FORBIDDEN/MANDATORY with no staged `tests/**` guard and no cited existing
  one; (c) journal the repair + own commit, same as any door-open kind. Owner veto is POST-HOC
  (Saturday review of the diff), not a precondition.
- **Honest ceiling — state it, never oversell:** the rules-gate checks guard PRESENCE (a test
  or hook is staged/cited alongside the promise), never guard GREEN-ness — whether that guard
  actually passes is the independent verifier's job (the repair cycle's step 8), not something
  a 5-second commit hook can check. "The gate let it through" means "a guard exists to check
  it", not "the promise is proven true".
- Standing sync-exceptions CLAUDE.md itself grants (registry rows, repointed citations, applied
  in the same change and surfaced for review) still apply — the rules-gate does not replace
  them, it replaces the blanket "ask every time" default for promise-carrying edits.
- Registry rules (e.g. the timezone table) carry «keep in sync» clauses — a repair touching
  the registered domain updates the registry row in the SAME change.
- Rule text follows house language conventions (cycle docs English-only).
