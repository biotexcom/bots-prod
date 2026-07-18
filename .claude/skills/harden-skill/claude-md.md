# CLAUDE.md repair reference

Loaded from harden-skill when the TARGET is a CLAUDE.md / memory file. This section is a MAP —
the docs are the territory: every mechanic below is re-verified against the §0 fetch
(`memory.md` + `best-practices.md` on code.claude.com) before you rely on it; no number here
is a gate by itself.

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

## RED definitions for this type (prove BEFORE editing)
- **Ignored instruction**: the rule exists, `/context` shows the file loaded, behavior still
  violates it — official failure mode reads "the file is probably too long and the rule is
  getting lost". Evidence = the observed violation + the loaded-context proof.
- **Stale claim**: the file asserts X, the repo proves Y (grep / file:line).
- **Oversize**: line count exceeds the CURRENT official target from the §0 fetch — oversized
  files measurably reduce adherence ("bloated CLAUDE.md files cause Claude to ignore your
  actual instructions").
- **Dead import**: an `@import` path that no longer exists — the content is silently absent;
  `/context` proves it.
- **Diverged duplicate**: the same rule stated in two homes with different wording.

## Repair recipe
1. §0: marker + live fetch of `memory.md` + `best-practices.md`.
2. Audit through the INSTALLED `claude-md-management` plugin — invoke its `claude-md-improver`
   skill (quality rubric: commands · architecture · gotchas · conciseness · currency ·
   actionability; plus templates + update guidelines). Do not reinvent its rubric. The
   built-in `/doctor` trim proposal is a second opinion.
3. Conciseness test per line (official): "Would removing this cause Claude to make mistakes?
   If not, cut."
4. Prefer MOVING over deleting: derivable-from-code → delete; path-specific → a
   `.claude/rules/*.md` with `paths:` frontmatter (loads only when relevant); bulk data /
   tables → an `@import`ed file.
5. GREEN: the SAME observed violation no longer reproduces (zero-context probe: the edited
   instruction + a tempting task) AND `/context` confirms the file/import still loads.

## Guardrails (house)
- `CLAUDE.md` and `.claude/rules/*` are owner-governed: diagnose autonomously, EDIT only on
  the owner's explicit go for that specific change.
- Preserve on any rewrite: the «owner-governed» blocks, the budget notes, the markdown style
  rules (no blank lines between bullets), and the mirror pattern (short mirror in CLAUDE.md,
  canonical text in its rule file — repairing one side means re-syncing the other).
