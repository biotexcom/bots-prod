# CLAUDE.md repair reference — keep under 100 lines (owner spec)

Loaded from harden-skill when the TARGET is a CLAUDE.md / memory file. This section is a MAP —
the docs are the territory: every mechanic below is re-verified against the §0 fetch
(`memory.md` + `best-practices.md` on code.claude.com) before you rely on it; no number here
is a gate by itself.
Scope: ALL CLAUDE.md homes — project root, `~/.claude/CLAUDE.md`, `CLAUDE.local.md`,
subdirectory CLAUDE.md files, and `@import`ed files. MEMORY files
(`~/.claude/projects/*/memory/` + MEMORY.md) repair by the SAME recipe with two deltas: they
live outside the repo (no git — show the full diff as the review artifact, back up first per
skills.md §Global skills) and the write-gate cannot reach them — marker discipline is the
only trail.

## Loading mechanics a repair must respect
- Precedence chain, root to leaf: managed policy → user (`~/.claude/CLAUDE.md`) → project
  (`./CLAUDE.md`) → local (`./CLAUDE.local.md`, gitignored). All load at launch.
- SUBDIRECTORY CLAUDE.md files load LAZILY — only when Claude reads files in that directory.
  A repair that moves content into a subdirectory CLAUDE.md changes WHEN it is seen.
- `@path` imports: expanded at launch; relative paths resolve against the file CONTAINING the
  import; imports recurse (the docs cap the depth — check the current cap in §0). GOTCHA:
  a path in backticks is literal text, NOT an import — a repair that back-ticks an import
  silently unloads it.
- `.claude/rules/*.md` is NATIVE: frontmatter `paths:` globs scope a rule to matching files
  (triggered when Claude READS matching files); a rule without `paths:` loads unconditionally.
- Ground truth for "what actually loaded": `/context`. Browse memory homes: `/memory`.

## Tool map — when each tool runs, who runs it
Claude runs everything; terminal-only commands carry their Claude-executable equivalent.
EVERY repair:
- `claude-md-improver` (installed plugin skill) — BEFORE the edit (baseline rubric score +
  findings) and AFTER it (score not lower — a judgment signal, not a hard gate; findings closed).
- Per-line conciseness test: "would removing this cause Claude to make mistakes? If not, cut."
- Fresh-agent load probe — the GREEN standard in the recipe below.
SITUATIONAL:
- `/doctor` — bloat suspicion (terminal-only; equivalent = the improver's trim rubric).
- `/init` — creating a CLAUDE.md from scratch (Claude-invocable via the Skill tool).
- `/memory` — navigating memory homes (terminal-only; equivalent = list/read the files).
- `InstructionsLoaded` hook — temporary "does not load" debugging; remove after diagnosis.
- `/revise-claude-md` — plugin wrapper of the improver; equivalent = run the improver.

## RED definitions for this type (prove BEFORE editing)
- **Ignored instruction**: the rule exists, the file provably loads, behaviour still violates
  it — official failure mode reads "the file is probably too long and the rule is getting
  lost". Evidence = the observed violation + the loaded-context proof.
- **Stale claim**: the file asserts X, the repo proves Y (grep / file:line).
- **Oversize**: line count exceeds the CURRENT official target from the §0 fetch — oversized
  files measurably reduce adherence.
- **Dead import**: an `@import` path that no longer exists — the content is silently absent.
- **Diverged duplicate**: the same rule stated in two homes with different wording.

## Content routing tree — where a piece of knowledge BELONGS
- True EVERY session → CLAUDE.md.
- Domain/path-bound → `.claude/rules/*.md` with `paths:` frontmatter.
- A workflow → a skill.
- Bulk data / tables → an `@import`ed file.
- Deterministically checkable → a hook or a test, NEVER prose.
- A single-session lesson → memory; promoted into rules only through observation + retro.
A repair that finds a line in the wrong home MOVES it verbatim instead of rewording it.

## Repair recipe
1. §0: marker + live fetch of `memory.md` + `best-practices.md`.
2. Audit through the INSTALLED `claude-md-management` plugin — the improver's rubric
   (commands · architecture · gotchas · conciseness · currency · actionability). Do not
   reinvent or copy its rubric. `/doctor`'s trim proposal is a second opinion.
3. Conciseness test per line — as defined once in the tool map above.
4. Prefer MOVING over deleting — route by the tree above.
5. GREEN: a fresh zero-context agent states which instructions it sees and demonstrates the
   corrected behaviour on the same scenario that proved RED. (`/context` is the terminal-only
   equivalent for the owner.)

## Feedback loop
A Claude mistake caused by a MISSING or WRONG instruction → the SAME day: an observation row
plus an owner proposal, routed by the tree above. Never a silent fix, never left to memory.

## Guardrails (house)
- Root `CLAUDE.md` + `.claude/rules/*` repair through the OPEN rules-gate door: a promise-adding
  edit must carry/keep a green guard (doors table: `.claude/rules/selfheal.md`). Hooks +
  `settings.json` stay the owner's button.
- Preserve on any rewrite: the Doors principles line, the Claude-budget pointer line (detail:
  `.claude/rules/claude-budget.md`), the «# Compact instructions» section, and the ≤60-line shape
  (guard: `tests/test_selfheal_guards.py::test_claude_md_rewrite_shape`).
