# Skills repair reference (`.claude/skills/*/SKILL.md` + parts)

Loaded from harden-skill when the TARGET is a skill. MAP, not territory — re-verify every
mechanic against the §0 fetch (`skills.md` on code.claude.com) before relying on it.
Scope: PROJECT skills, both worlds (dev process/knowledge/utility skills here, user-behavior
skills at `ai/surfaces/qa-assistant/<proj>/skills/`). GLOBAL skills (`~/.claude/skills/*`) no
longer exist — selfheal-f7b moved all 27 into this repo (see the «Global skills» section
below). Plugin skills stay READ-ONLY — propose upstream.

## Categories — the D12 gradations table

One engine for the whole family (creation ONLY via `skill-creator` + `writing-skills`;
frontmatter name+description trigger; ≤250 lines/file, part-split when bigger; dry-glossary
naming; one repair spine: RED → fix → GREEN by a fresh agent → journal → own commit). The
categories below are the ONLY per-type content — `artifacts.category` values are exactly
these five names:

| Category | Truth source | GREEN probe | Language | Enforcement | Reader / effect | Rot |
|---|---|---|---|---|---|---|
| Knowledge (python, telegram, webapp, infra) | live official docs (context7/web), never memory | claims checked against docs | EN | none | dev sessions; immediate | FAST (external versions) |
| Process (dev, dry, harden) | real session transcripts | zero-context agent performs the step as written | EN | YES: ledgers + commit gates + write-gate; a repair MUST preserve them | dev sessions; immediate | medium (our process changes) |
| Utility (audit/lint/test parts) | the tools themselves | tool run | EN | none | dev sessions | medium |
| User-behavior (qa-assistant) | user questions + code verbatims | user question → correct answer in RU AND UZ, jargon-free | EN prose + verbatim table RU\|UZ (the only English exception); plain language hard rule | none | PROD bot at runtime; effect only after deploy | per feature release |
| Specs | the code | "spec = code" check | EN | cycle sync-gate (draft@Design → final@Execute) | dev sessions + assistant as reference | per feature release |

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

## Global skills (`~/.claude/skills/*`) — EXTINCT since selfheal-f7b (2026-08-19)

There are no global skills any more, so there is no second recipe to choose between: every
skill this repo can repair is a PROJECT skill and the recipe above is the only one. All 27
moved in — 23 knowledge skills became parts of the four groups under `.claude/skills/`, three
doing-tools became `.claude/commands/`, `test-quality` split across both — so each now has
git, history, revert and the repo's drift-locks, which is exactly what the old no-git recipe
existed to work around. Passports live where they always did, in the `artifacts` registry row.

If a global skill is ever created again, do NOT reconstruct the recipe from memory: read it in
`git log` (this section, before 2026-08-19) and re-check it against the estate of that day.

## Routing reminders
- Repairing harden-skill itself → finish with [self-check.md](self-check.md).
