# Skills repair reference (`.claude/skills/*/SKILL.md` + parts)

Loaded from harden-skill when the TARGET is a skill. MAP, not territory — re-verify every
mechanic against the §0 fetch (`skills.md` on code.claude.com) before relying on it.
Scope: PROJECT skills. A GLOBAL skill (`~/.claude/skills/*`) → open
[skills-global.md](skills-global.md) ON TOP of this file (passport standard, no-git
owner-gated recipe, staleness clock). Plugin skills stay READ-ONLY — propose upstream.

## Triggering mechanics — how a skill actually fires
- Claude auto-invokes by SEMANTIC MATCH between the moment's context and the `description`
  (`when_to_use` is appended; the combined listing text truncates at the current official
  limit — take the number from §0). The description is the shop window: it is ALL Claude
  sees when deciding — the body loads only after the match.
- Frontmatter field map (semantics re-checked in §0):
  invocation — `disable-model-invocation: true` = human-only (FORBIDDEN here, owner policy,
  guarded by `test_no_model_invocation_flags`) · `user-invocable: false` = Claude-only ·
  default = both. execution — `context: fork` (+`agent`) · `model` · `effort` ·
  `allowed-tools` / `disallowed-tools` · `hooks` (live only while the skill is active) ·
  `paths` (auto-activation scoping). args — `argument-hint` · `arguments`/`$ARGUMENTS`.
- Description recipe: verb first, then the EXACT situations it serves, in the words those
  situations actually contain; CONDITIONS only, never a workflow paraphrase. Too generic →
  fires on foreign tasks; too narrow → stays cold.

## RED definitions for this type (prove BEFORE editing)
- **Cold skill**: its situation occurred, the skill did not fire — the description misses
  the situation's words, or an invocation flag blocks the model (live precedent: a
  `disable-model-invocation` flag silently made three webapp skills human-only — they never
  ran). Proof: the situation text vs the description, plus the invocation absence.
  STUBBORN cold (a repaired description still fails the triggering probe) → run it through
  `skill-creator`'s trigger-eval machinery (the `--deep` path in SKILL.md's Appendix) —
  measured triggering beats hand-tuning.
- **Trigger-happy skill**: fires on foreign tasks — description too generic.
- **Failed executability**: a zero-context probe on the CURRENT body stumbles (ambiguous
  step, missing order, undefined term).
- **Stale content**: in-repo claims vs grep; library APIs the skill teaches vs `context7`.
- **Unenforced workflow**: a skill that ends in a commit but carries no ledger (§3) /
  choke-point gate (§4) — its steps can be skipped silently.
- Size / part hygiene / flags — already mechanical: `tests/test_skill_size_drift.py`.

## Repair recipe — in THIS order
1. §0 marker + live fetch.
2. INVOCATION HEALTH FIRST: flags (policy: none) → description vs the real trigger
   situations. Fix the shop window before the body — a perfect body that never loads is
   dead code (the commands orphan law, skills edition).
3. Body: intake steps + claims → reality audit → zero-context probe of the CURRENT wording
   proves the RED.
4. Edit. Growing past the ceiling → parts per the split recipe (SKILL.md §6: one level,
   parent-prefix names, no frontmatter on parts, house cap per part).
5. GREEN by a SEPARATE fresh agent (the fixer never grades itself): probe passes; workflow
   skills — ledger + choke-point intact; size tests green.
6. Pathspec commit (stage and commit in SEPARATE Bash calls); journal the repair.

## Birth pipeline — a NEW skill, in THIS order
1. Live sources, same bar as a repair: official skills docs (§0 fetch) + a community sweep
   ("how do others do it"), each community find re-verified at a primary source.
   A KNOWLEDGE skill (teaches a library/domain — an aiogram or Postgres skill) adds the
   SUBJECT's own sources: `context7` pinned to the version installed HERE, the library's
   official docs/changelog, domain community practice — format docs alone are not enough.
2. `skill-creator`, ALWAYS: structure + description-triggering optimization + trigger evals.
   A hand-rolled new skill is a defect.
3. Read `superpowers:writing-skills` BEFORE writing the prose (plugin — read-only).
4. The birth itself passes the write-gate (mechanical, already live): writing into
   `.claude/skills/**` demands the §0 marker with its `docs-fetch:` line.
5. Post-birth check by a SEPARATE fresh agent: executability probe + triggering check (the
   description names its situations) — the author never accepts their own newborn.
6. Process-invoked skill → its trigger home (the rule/stage that names it) ships in the
   SAME change — the commands orphan law applies to skills wired by process.
7. The guards cover the newborn automatically (size, flags, part hygiene); pathspec commit,
   journal.

## Routing reminders
- Repairing harden-skill itself → finish with [self-check.md](self-check.md).
