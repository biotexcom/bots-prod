# Commands repair reference (`.claude/commands/*.md`)

Loaded from harden-skill when the TARGET is a command file. MAP, not territory — re-verify
against the §0 fetch (`skills.md`) before relying on it.

## Mechanics a repair must respect
- Commands are OFFICIALLY merged into skills: `.claude/commands/foo.md` and
  `.claude/skills/foo/SKILL.md` both create `/foo` and behave identically on invocation.
  Claude invokes commands itself through the Skill tool — the owner types nothing.
- What a single-file command CANNOT have (skill-only features): supporting part files ·
  auto-invocation by description matching · `context: fork` (run in subagent) ·
  `allowed-tools` pre-approval · directory-scoped naming. Frontmatter, `$ARGUMENTS`/`$0..$n`
  substitution and `` !`command` `` dynamic context work the SAME in both forms.
- House stance on migration: convert a command into a skill WHEN the repair needs a
  skill-only feature (a part file, invocation control, fork) — never as a bulk rewrite; the
  docs keep both forms fully supported.

## RED definitions for this type
- Identical to the skill row in §Artifact types: a zero-context executability probe fails on
  the old wording; plus stale in-repo references (grep) and stale external claims (§0/§2).
- Invocation RED: the command is expected to be Claude-invoked but its content assumes an
  interactive human (asks questions mid-flow, references "you" typing) — probe it headless.

## Repair recipe
Same spine as a skill (ledger §3 + choke-point §4 when it ends in a commit); if the fix
requires a part file or invocation-control frontmatter → migrate to skill form via the
Routing rule (a NEW skill goes through `skill-creator`), keeping the same `/name`.
