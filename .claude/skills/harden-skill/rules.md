# Rules repair reference (`.claude/rules/*.md`)

Loaded from harden-skill when the TARGET is a rule file. MAP, not territory — re-verify every
mechanic against the §0 fetch (`memory.md` rules sections) before relying on it.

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

## RED definitions for this type (prove BEFORE editing)
- **Unenforced absolute promise**: the rule guarantees ("always", "never", "MUST") and grep
  finds no drift-lock test / hook enforcing it — a promise without a deterministic guard is
  documentation, not behaviour.
- **Contradiction**: two rules (or a rule and CLAUDE.md) prescribe different things — Claude
  picks arbitrarily; the contradiction itself is the defect.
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
- `.claude/rules/*` are owner-governed: diagnose autonomously, EDIT only on the owner's
  explicit go — except the narrow standing sync-exceptions CLAUDE.md itself grants (registry
  rows, repointed citations, applied in the same change and surfaced for review).
- Registry rules (e.g. the timezone table) carry «keep in sync» clauses — a repair touching
  the registered domain updates the registry row in the SAME change.
- Rule text follows house language conventions (cycle docs English-only).
