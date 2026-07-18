# Skills repair reference (`.claude/skills/*/SKILL.md` + parts)

Loaded from harden-skill when the TARGET is a skill. MAP, not territory — re-verify every
mechanic against the §0 fetch (`skills.md` on code.claude.com) before relying on it.
Scope: PROJECT skills only. Global (`~/.claude/skills`) and plugin skills are READ-ONLY —
propose upstream, never edit (Guardrails).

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

## Routing reminders
- A brand-NEW skill → `skill-creator`, ALWAYS. Prose craft → read `superpowers:writing-skills`
  first (plugin — read-only). Repairing harden-skill itself → finish with
  [self-check.md](self-check.md).
