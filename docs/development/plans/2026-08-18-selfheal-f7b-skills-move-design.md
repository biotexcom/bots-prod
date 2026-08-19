# selfheal-f7b — skills move

**Phase 2 of 2.** This phase moves CONTENT and writes no engine code. Its
precondition is DONE: selfheal-f7a's custody tooling closed at Post-work
2026-08-19 (26 Execute commits from `876952b52` to `c2de69208`, post-work
fixes through `a190c9749`; the f7a design/plan are deleted per lifecycle —
`git log` is the archive). Without f7a's tooling the move would silently drop
every skill out of the freshness regime while looking perfectly green.

Six commits, each independently revertable — matching the owner's veto channel
(`git revert`) and the machine's own one-at-a-time landing law.

**Not machine-executed.** The machine inherits the maintenance afterwards; the
restructure itself carries cross-cutting naming judgment its laws cannot serve.

**Reuse verdict: extend** — this phase authors no code. It moves existing files
and writes four index documents, using `skill-creator` (installed) for structure
and descriptions. The tooling it relies on is built in f7a. Ladder rung 1.

## New components/concepts

- **Four group index skills** — `writing-python`, `building-telegram-bots`,
  `building-webapps`, `running-infra`. Each is a router, not prose: the only
  genuinely new writing in this phase.
- Nothing else is new. Every part file is an existing file's content, moved
  verbatim apart from the pointer conversion of decision 6, and proven by
  `/prove-pure-move` on the remainder.

Reuse-probe report — the same run as the sibling design
(`tooling/dry/probe/reuse_probe.py "skills registry parts passport probe bank
runner"`, 2026-08-18):

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar FEATURES ==
  `General board (system reference)` · docs/system/apps/lab/general-board.md
  showing 7 of 22 raw matches
== duplicate families in your area ==
  repo-wide duplicate families: 22 (all in apps/potential render + flows)
```

Nothing in the probe is an index-of-instruction-files component. No extraction
moment is triggered. Re-run 2026-08-19 in this design session
(`--area .claude/skills`): 0 duplicate families in the area, no index-shaped
neighbour — verdict unchanged.

---

# 1. The prize, stated correctly

**Not the description list.** An earlier draft claimed 77 entries today → ~50
after. Measured by running a real session: **82 in a bare directory** (27 home +
43-44 plugin + 12 built-ins that were never counted), **~101 inside this repo**,
~83 after. The list shrinks by about a fifth, not a third.

**The prize is what a loaded skill costs.** A skill's body "enters the
conversation as a single message and stays there for the rest of the session —
every line is a recurring token cost". Opening `postgres-patterns` is not 2,756
lines once; it is 2,756 lines on every turn after, all session. A part is 250.

**And it is a correctness argument, not only a cost one.** After compaction
Claude Code re-attaches "the first 5,000 tokens of each" invoked skill, 25,000
shared. A 250-line part (~2,500 tokens) survives whole. A 2,756-line skill is
about ten times the per-skill budget: after the first compaction only its
opening returns, and the session keeps working from a fragment with no signal.
**Eighteen of our twenty-seven heads are already over the cap** — this is
happening today, silently.

# 2. Owner decisions — settled, do not reopen

1. **250-line cap stays.** Stricter than the vendor's 500 on purpose.
2. **Everything moves into this repo.** `~/.claude/skills` empties; other
   projects lose them and the owner accepts that.
3. **Gerund folder names** — `writing-python`, `running-infra`,
   `building-webapps`, `building-telegram-bots`. D11's `python`/`infra` are the
   class the vendor's "overly generic" avoid-list names (`documents` · `data` ·
   `files`), and the name feeds selection.
4. **The `dev/` group is CUT.** It rewires `process.md`'s stage table and every
   commit gate for ~4 description slots, while those five skills are already in
   the repo, already guarded and already under the cap.
5. **Doing-skills become COMMANDS, telling-skills become parts.** A skill that
   takes a target and edits code is a tool; one that answers a question is text.
   Mechanically detectable — `pre-mortem`, `tighten-types` and `try-except` all
   declare `argument-hint`, and a part can neither be invoked nor take a target.
   `test-quality` is the fourth doing-skill but needs no move: its command
   already exists and only its knowledge half travels (§4).
6. **Verbatim moves, with exactly ONE permitted change: pointer conversion**
   (§5). A version number or vendor default becomes a pointer to its live
   source, because that REMOVES future audit load rather than adding opinion.
   Everything else noticed while packing is journalled as a repair row, never
   fixed by hand.

# 3. The target tree

```
.claude/commands/          TOOLS — do something, take a target, called explicitly
  audit · commit · db-audit · e2e · lint · mock-sync · perf ·
  process-retro · prove-pure-move · test-quality        (10 today)
  + pre-mortem · tighten-types · try-except             (moved here)
                                                         = 13

.claude/skills/            KNOWLEDGE — answer questions, split into parts
  writing-python/          8 skills, 7,679 lines
  building-telegram-bots/  3 skills, 8,022 lines
  building-webapps/        7 skills, 8,955 lines
  running-infra/           5 skills, 12,455 lines
  dry · harden-skill · dev-* · webapp-audit/lint/test   (untouched)

~/.claude/skills/          EMPTY
```

Each group: one index `SKILL.md` plus flat parts of ≤250 lines, every part
carrying a table of contents.

**Membership — explicit, so Plan never reconstructs it from line totals**
(dir totals re-measured 2026-08-19; re-derive before cutting parts):

| Group | Members (head dir · total md lines) |
|---|---|
| `writing-python` (7,679) | async-python-patterns 838 · error-handling-patterns 1,008 · python-design-patterns 793 · python-idioms 769 · python-layered-architecture 1,565 · python-performance 982 · python-testing-strategies 1,057 · structured-logging 667 — plus the `test-quality` knowledge (§4, uncounted here) |
| `building-telegram-bots` (8,022) | telegram-features 5,912 · telegram-webapp 1,669 · mock-telegram-server 441 |
| `building-webapps` (8,955) | ios-telegram-style 2,577 · js-performance 1,072 · mobile-form-ux 1,125 · vanilla-js-modern 1,515 · webapp-architecture 894 · webapp-styles 1,336 · webapp-testing 436 |
| `running-infra` (12,455) | docker-networking-images 2,351 · docker-patterns 3,314 · postgres-patterns 2,756 · redis-patterns 3,465 · fastapi-patterns 569 |

23 grouped + 3 tools (B1) + `test-quality` (§4) = all 27 accounted for.
`fastapi-patterns` sits in `running-infra` deliberately: the group's frame is
«running backend services» (Docker · Postgres · Redis · FastAPI apps), and
`writing-python`'s description already carries eight members' triggers — adding
FastAPI's would crowd the caps in §6. Considered for `writing-python`, kept here.

# 4. The `test-quality` collision — split, do not merge

Two files share the name and they are **different things**:

```
.claude/commands/test-quality.md          66 lines — Scope · Steps · Report
~/.claude/skills/test-quality/SKILL.md    220 lines — Overview · Strategies · …
```

The command is the procedure and it already reads the skill for its knowledge
(`Read skill ~/.claude/skills/test-quality/SKILL.md`). The pairing is correct;
the NAME is the bug. Personal overrides project, so typing `/test-quality` runs
the 220-line reference document instead of the procedure, and the committed
command has been dead weight.

So: the procedure stays the command; the knowledge — BOTH files, `SKILL.md`
(220) and `references/examples.md` (252, read by the command's step 1), 472
lines total — becomes TWO parts, `writing-python/testing.md` +
`writing-python/testing-examples.md` (final names are Plan's `moves.json`
work); the command's two read lines (`test-quality.md:12` and `:15`) are
repointed at the new parts. All of it rides B2, not B1: a part needs the group
directory B2 creates, and until B2 the command keeps reading the still-present
home original — no intermediate commit leaves a dangling path. Decision 5
applied to its hardest case.

# 5. The six commits

## B1 — the tools move

`pre-mortem`, `tighten-types`, `try-except` move to `.claude/commands/`. All are
single-file. `test-quality` moves NOTHING here — its split rides B2 (§4).
Callers repointed in the same commit — the full set from the §5a map:
`.claude/commands/audit.md` (reads all three) · `dev-execute` (tighten-types +
try-except) · `dev-post-work` (all three) · `dev-design` (pre-mortem).

## B2-B5 — one commit per group

`writing-python` · `building-telegram-bots` · `building-webapps` ·
`running-infra`. Each commit contains:

- **the index `SKILL.md` — the real deliverable.** With many parts under a
  group the model must pick one from a long list, so each link carries a
  one-line "open this when…" and the head carries a grep hint, per the vendor's
  domain-organization pattern. A list of bare filenames gives back the reading
  cost the split just bought;
- **the parts**, cut by TYPE as well as topic — a recipe, a reference table and
  a walkthrough in one file serve no reader (Diátaxis) — each ≤250 lines, with a
  table of contents, and **flat**: a part never links to another part, and one
  that needs another's content is a signal the cut fell in the wrong place;
- **pointer conversion** — every version number and vendor default becomes a
  pointer to its live source (f7a A3.4 made the registry able to record such a
  part as clockless). This is the ONE content change the phase permits, because
  it removes future audit load rather than adding opinion; `/prove-pure-move`
  is run on the remainder;
- **verbatim content otherwise, proven by `/prove-pure-move`.** Anything noticed while
  packing is JOURNALLED as a selfheal row against the new artifact rather than
  fixed by hand — the phase hands the machine a queue of in-remit work, keeps
  its own diff provable, and exercises the lane the move just strengthened;
- **deletion of the home original in the SAME commit.** Personal overrides
  project, so leaving it is a week of the old copy silently winning, with the
  probe bank measuring the old estate and the phase looking inert;
- **every repo reference to the skills THIS commit moves is repointed in the
  same commit** — the per-commit lists live in §5a; a group commit that leaves
  one dangling path is incomplete (B2 also carries the §4 `test-quality` split
  and its command repoint);
- **that group's registry migration**, using f7a's script — with each part's
  clock set DELIBERATELY, never left to the clockless default: a part inherits
  its source head's rot class from the pre-move registry dump; only a
  pointer-converted volatile-fact part may register clockless (f7a A3.4).
  Per-part values are Plan's `moves.json` work.

## B6 — cleanup

Delete the 13 `*-workspace` directories — **only after f7a harvested their
probe banks** — and `others/dry-skill-workspace/` with them (the banks' last
verifier dies with the banks) · delete the broken
`supabase-postgres-best-practices` symlink · empty `~/.claude/skills` · correct
D11 where this file supersedes it · update `docs/system/tooling/selfheal.md`,
which still documents decoys and the judge canary as live although both were
retired 2026-08-17 — and whose home-lane opening («The 27 global skills under
`~/.claude/skills`…») becomes historical wording in the same touch · update
`harden-skill`'s global-skills routing (`skills.md` §Global skills +
`SKILL.md`'s global line) — that class is extinct after B5 (§5a).

**Delete the trigger-bank material too — owner 2026-08-19 («удалил лишнее и
оставил» retired.json), ONLY AFTER the group-description evals (DoD 3's
forward check) have run — that is the material's last use.** Goes:
`tooling/skills/trigger_bank/banks/` · `runner.py` · `baseline/` (README +
both JSONL) · the folder's `README.md` · the `__init__.py` shims · the three
runner/bank test files (`tests/tooling/skills/test_trigger_runner.py`,
`test_trigger_runner_ask.py`, `test_trigger_bank_data.py`). STAYS:
`tooling/skills/trigger_bank/retired.json` in place — the description-union
guard (`tests/test_skill_descriptions.py`) reads it there and both survive;
the `tooling/skills` registry row stays live with the surviving file (nothing
to retire by hand — `sweep_vanished` handles any path that does vanish).

**The home lane engine code is NOT deleted here.** It becomes a DEAD candidate
only once two Saturdays prove its queue empty — journal it as a repair row.

# 5a. Relocation reference map — measured 2026-08-19, re-grep at Plan

74 lines in 32 files reference `~/.claude/skills` / `/root/.claude/skills`
(`grep -rn`, `.git`/`others`/caches excluded). Every site has a fate:

| Reference sites | Fate |
|---|---|
| `.claude/commands/audit.md:51,61,70` (the three tools) · `dev-execute` (2) · `dev-post-work` (2) · `dev-design` (2) | repoint in B1 |
| `.claude/commands/e2e.md:9` (python-testing-strategies) · `perf.md:11` (python-performance) · `test-quality.md:12,15` (§4) | repoint in B2 |
| `webapp/.claude/rules/webapp.md` (8 lines) · `webapp/.claude/rules/webapp-dev-plan.md` (9 lines) · `.claude/skills/webapp-audit/SKILL.md:15` (generic `[SKILL_NAME]` home path) | repoint in B4 |
| `.claude/commands/db-audit.md:17` (postgres-patterns + its references) | repoint in B5 |
| `harden-skill/skills.md:6,88,110` + `harden-skill/SKILL.md:38` (global-skills routing — the class goes extinct) · `docs/system/tooling/selfheal.md` home-lane opening («The 27 global skills…») | wording update in B6 |
| `tooling/skills/trigger_bank/**` (README · runner · baseline README) · `tests/tooling/skills/test_trigger_bank_data.py` | die in B6 |
| `.claude/settings.local.json:12-13` (one Read allow + one mkdir allowlist entry) | stays UNTOUCHED — settings are the owner's button; both entries go vacuous and harmless over empty paths |
| home-lane engine (`home_estate.py` · `repair_queue.py` · `worktrees.py` · `home_files.py` · `migrate_passports.py`) + its tests (synthetic `/root/.claude/skills/...` rows as test data) | stay — the lane outlives the move (B6 keeps it; DEAD candidacy needs two empty Saturdays) |
| `tests/test_skill_size_drift.py:30` (comment: home is not in this repo — still true) · historical docs (`edit-rights-governance` WIP · `selfopt-bootstrap` design · `owner-console-k1` hand-off) | stay as-is |

Skill-NAME references: the three tools and `test-quality` KEEP their names as
commands, so their name references stay valid. The 23 knowledge names stop
existing as invocable skills — prose like «invoke `postgres-patterns`» goes
stale. Files mentioning each name (repo-wide, fresh count): postgres-patterns
17 · docker-patterns 14 · python-layered-architecture 12 · telegram-features
11 · redis-patterns 9 · async-python-patterns 9 · the rest ≤7 each. Most hits
are the trigger-bank material (dies in B6) and the repoint sites above; Plan
tasks the residue per file (`dev-plan` §3 path-grep).

# 6. Vendor rules that bind this phase

**One level of references.** "Claude may partially read files when they're
referenced from other referenced files… might use `head -100`… resulting in
incomplete information." Head → part, never deeper.

**A table of contents in every file over 100 lines.** "Ensures Claude can see
the full scope even when previewing with partial reads."

**Descriptions:** third person, ≤1,024 characters, saying what the skill does
AND when to use it, with the trigger words a session would really use. "Claude
uses it to choose the right Skill from potentially 100+ available."

**The listing cap is tighter than the field cap.** The skills listing a session
sees truncates each entry's combined description text at 1,536 characters
(`skillListingMaxDescChars`; code.claude.com/docs/skills, read 2026-08-19) — a
hard ceiling on how much trigger vocabulary one GROUP description can carry.
Budget it across the group's members; put the key use case first.

**`skill-creator` is required; `writing-skills` is optional.** "Claude models
understand the Skill format natively. You don't need… a 'writing skills'
skill." `skill-creator` owns structure and the description.

**Personal overrides project** — the rule behind "delete the original in the
same commit".

# 6a. Grill results — 2026-08-19 design session (pre-mortem, design-grill mode)

«Three months later the move failed» — the causes found, each with its fate:
1. **Description compression amplifies the one failure the baseline proved.**
   27 descriptions collapse into 4 of ≤1,024 chars each, listed under a
   1,536-char cap (§6), and every baseline miss was an under-trigger, zero
   false fires. Mitigated by DoD 3 (per-description evals, negatives included)
   + the index grep hints; the residual risk is ACCEPTED and watched by DoD 6's
   two Saturday runs.
2. **A group commit that moves files but not their readers.** webapp rules,
   four commands, webapp-audit, harden-skill — a dangling path fails silently
   inside a live session. Mitigated NOW: the §5a map + the B2-B5 same-commit
   repoint bullet.
3. **B1's caller list was incomplete** — `.claude/commands/audit.md` reads all
   three tools and was unnamed. Fixed NOW in B1.
4. **`test-quality`'s `references/examples.md` (252 lines) had no destination**,
   and the §4 split had no commit home (B1 vs B2 ambiguity). Fixed NOW: two
   parts, riding B2.
5. **Parts born clockless stay clockless forever** (the 139-part precedent) —
   never audited, silently stale. Mitigated NOW: the B2-B5 clock-policy bullet;
   Plan enumerates per-part values.
6. **The index answers instead of routing** — a session reads the one-liners
   and never opens the part, worse than today's whole-body load. Mitigated by
   an authoring rule: index lines carry ROUTING only (open-when + grep hint,
   zero substance). Residual ACCEPTED — vendor Pattern 2 is this exact shape.
7. **Pointer conversion is a hole in the pure-move proof** — the one permitted
   change could smuggle a rewrite. Mitigated: every conversion is enumerated in
   its commit message; `/prove-pure-move` binds the remainder.
8. **A vendor claim was overstated** — §2.3 said `python`/`infra` sit IN the
   avoid-list; the list actually names `documents`/`data`/`files`, ours are the
   same class. Fixed NOW — a LIE-class seed caught before it aged.
Inversion check: the guaranteed-failure moves — leave originals in place
(decision 5's same-commit deletion), author descriptions unevaluated (DoD 3),
leave references dangling (§5a) — are each explicitly fenced. Prerequisites
verified live 2026-08-19: `run_eval.py` present in the skill-creator plugin
cache · `migrate_passports.py` importable with `ConflictingClaim` behind green
tests · the four banks + both baseline JSONL on disk · restore point `2101ccd`
reachable in `~/.claude` git.

# 6b. Self-review — the 2026-08-19 verification pass

This session re-derived every design-time measurement instead of trusting it:
18 of 27 heads over the cap (list re-measured) · all four group totals match
to the line (7,679 · 8,022 · 8,955 · 12,455 — the §3 membership table is their
witness) · 13 workspace dirs · the symlink's target really absent ·
`test-quality` = 220 + 252 · commands = 10 today, 13 after B1 · the §3
untouched-list matches `ls .claude/skills`. Vendor facts re-verified at both
live sources; one overstatement found and fixed (§2.3), one NEW binding fact
added (§6 listing cap). The reuse probe re-run: 0 duplicate families in
`.claude/skills`, verdict unchanged. The B6 deletion list is import-complete:
the only outside importer of `trigger_bank` is `tests/test_skill_descriptions.py`,
which survives with `retired.json` in place. Signature-vs-prose: N/A — the
phase ships no typed code. Contradiction sweep after the deltas: §4 ↔ B1/B2
agree the split rides B2; §5a ↔ B1-B6 lists agree; DoD 3 ↔ the baseline README
agree the banks' last use is the forward evals.

# 7. Out of scope

**Creating skills from nothing** — every repair starts from a RED and an
unwritten skill has none. What this phase does change: once the four group
directories are the registered artifacts, "add a missing part on topic X inside
`writing-python`" becomes an in-lease birth the machine CAN perform. The ceiling
moves without being removed.

**The `dev/` group** (decision 4). **Deleting the home lane** (B6). **Any
content improvement** (decision 6).

# 8. Sources

All fetched 2026-08-18. Re-read rather than trust: these are living documents.
Re-read 2026-08-19 (this design session): both vendor pages confirmed verbatim
on precedence · recurring cost · 5,000/25,000 compaction · one-level refs ·
TOC>100 · third-person ≤1,024 descriptions · gerund naming · evals-first;
§2.3 was corrected from that read and the 1,536-char listing cap added to §6.

| Used for | Source |
|---|---|
| §6, B2-B5 — authoring, one-level references, tables of contents, descriptions, evaluations-first, the router pattern | https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices |
| §1, §4, §6 — load precedence, recurring cost, compaction truncation, `skillOverrides`, frontmatter | https://code.claude.com/docs/en/skills |
| §5 — why an atomic large change shrinks with scale, sharding, forwarding shims, the cleanup phase | https://abseil.io/resources/swe-book/html/ch22.html |
| f7a A3.2 — owner references, cascade, orphan, finalizers | https://kubernetes.io/docs/concepts/architecture/garbage-collection/ |
| f7a A3.1 — an attestation names its subject | https://slsa.dev/spec/v1.0/provenance |
| B2-B5 — why identifiers break: status words, ordinals, format markers | https://www.w3.org/Provider/Style/URI |
| f7a A4.2 — what a link guard must cover | https://www.mkdocs.org/user-guide/configuration/ |
| B2-B5 — organise by type, not only by topic | https://diataxis.fr/ |
| f7a A5 — a signal never used for its purpose is a candidate for removal | https://sre.google/sre-book/monitoring-distributed-systems/ |

Measured on this estate by command, not read anywhere: the session-list counts
in §1, the group line totals and 18 over-cap heads in §1 and §3, the two
`test-quality` files in §4, the `skillOverrides` plugin test, and the code sites
in f7a §A1.

# 9. Definition of done

1. Four group folders exist; every file ≤250 lines, flat, each with a table of
   contents; three tools moved to `commands/`; `test-quality` split per §4.
2. `/prove-pure-move` green per group; `uv run pytest tests/` green including
   f7a's three guards.
3. CUT — owner 2026-08-19, in chat («давай удалим чтобы 7b не делал это
   тоже … я считаю что это бесполезная работа»): the post-move comparison
   re-run is DROPPED from this phase. Grounds: the pre-move baseline ended
   PARTIAL (haiku 80/80 · sonnet a 37-query subset · opus never run —
   `tooling/skills/trigger_bank/baseline/README.md`), so the comparison could
   not bind on the tier live sessions actually use; and the move rewrites the
   descriptions anyway (skill-creator), so the re-run would measure two
   effects at once at the cost of ~240 more sessions against the same
   transient-failure wall. INSTEAD, a FORWARD check: each new group
   description is evaluated at authoring time with skill-creator's own eval,
   fed from the harvested bank questions. The banks and the runner STAY on
   disk as that material — the WORK is cut, not the corpus. Coverage is
   UNEVEN and the evals must say so: harvested questions exist for
   `running-infra` (docker-patterns + redis-patterns banks, 40) and
   `writing-python` (python-layered-architecture bank, 20); the `dry` bank
   (20) targets a skill that does not move. `building-telegram-bots` and
   `building-webapps` have NO harvested bank — their eval questions are
   authored NEW at Plan, patterned on the banks' balanced positive/negative
   shape (vendor: evaluations first, ≥3 scenarios per description).
4. `~/.claude/skills` is empty; the workspace probe banks were harvested before
   deletion; the broken symlink is gone; the trigger-bank material (banks ·
   runner · baseline · their tests) is deleted AFTER the DoD-3 evals ran,
   with `retired.json` + the description-union guard kept alive (owner
   2026-08-19).
5. Every migrated artifact carries its passport and clock — spot-checked against
   the pre-move registry dump.
6. **The next two Saturday runs are the real verifier**: old rows invalid, new
   rows passported, the knowledge audit queueing repo parts on cadence, zero
   move-caused skips in run meta, the home lane's queue empty. If the machine
   hums over the new estate with no human nudge, this phase moved it toward
   autonomy. If runs start skipping rows, it failed however clean the diff was.
