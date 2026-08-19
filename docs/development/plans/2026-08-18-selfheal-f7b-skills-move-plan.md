# selfheal-f7b — skills move — implementation plan

Design: `docs/development/plans/2026-08-18-selfheal-f7b-skills-move-design.md`
(READ IN FULL FIRST — §2 owner decisions are settled and must not be reopened).
Hand-off: `docs/development/handoff/selfheal-f7b-skills-move.md`.

This phase moves CONTENT. It authors four index documents, two new guard tests
and one data file (`moves.json`); everything else is existing content relocated
under three enumerated, permitted changes (§Norms N3).

---

## 1. Context briefing

### What exists today (re-derived 2026-08-19, this Plan session)

| Fact | Value | How it was measured |
|---|---|---|
| Home skills | 27 dirs at `/root/.claude/skills` | `ls` |
| Markdown files to move (23 knowledge skills) | **136 files · 37,584 lines** | `python3` walk, this session |
| Files already ≤250 lines (move 1:1, rename only) | **73** | same walk |
| Files over 250 lines (must be CUT) | **63** | same walk |
| Parts produced | **244** | exact: 73 one-to-one + 168 from the 63 CUT rows of §6 + 3 tool-knowledge parts (Q1) |
| Heads over the 250-line cap | **18 of 27** | per-dir `wc -l` |
| Group totals | writing-python 7,679 · building-telegram-bots 8,022 · building-webapps 8,955 · running-infra 12,455 | matches design §3 to the line |
| Workspace dirs (die in B6) | 13 | `ls -d *-workspace/` |
| Broken symlink (dies in B6) | `supabase-postgres-best-practices -> ../../.agents/skills/...` (target absent) | `find -type l` |
| Registry rows for home skills | 27 live, **25 carry a passport** (`docker-patterns` + `docker-networking-images` have none) | `psql -d selfheal` |
| Parts registered anywhere today | **0** (`SELECT count(*) FROM artifacts WHERE parent_id IS NOT NULL`) | `psql` |
| `retired.json` | `{"retired": []}` — EMPTY, f7b fills it | `cat` |

`running-infra` measures 12,456 by `splitlines()` and 12,455 by `wc -l` — one
member file has no trailing newline. Both are correct; nothing binds on it.

### Architecture this phase touches

No application code. The estate surfaces only:

- `.claude/skills/` — four NEW group dirs + the 10 existing skills (untouched).
- `.claude/commands/` — 10 commands today, +1 (`tighten-types`) after B1,
  +2 (`pre-mortem`, `try-except`) after B2 → **13**.
- `tooling/skills/` — `retired.json` survives; everything else dies in B6.
- `tooling/selfheal/` — READ ONLY. `seed_estate.py` and `migrate_passports.py`
  are RUN, never edited (design §7 "Out of scope"; the machine's own engine).
- `tests/` — two new guard tests (T2), three deleted test files (B6).
- `docs/system/tooling/selfheal.md` + `.claude/skills/harden-skill/` — wording
  updates in B6.

### Global constraints (exact values — every one is enforced by a live guard
or a vendor limit verified this session)

| # | Constraint | Enforcement |
|---|---|---|
| C1 | **250 lines** max per file under `.claude/skills/**` AND `.claude/commands/**` | `tests/test_skill_size_drift.py::test_skill_and_command_files_within_house_cap` |
| C2 | A part (any `.md` under `.claude/skills/` that is not `SKILL.md`) carries **no YAML frontmatter** | `…::test_skill_parts_carry_no_frontmatter` |
| C3 | Every relative `.md` link inside a skill resolves — **file AND `#anchor`** | `…::test_skill_relative_md_links_resolve` |
| C4 | Every retired skill's `name` + every one of its `triggers` appears (case-insensitive substring) in its group's `description` | `tests/test_skill_descriptions.py::test_every_retired_skill_is_still_reachable_by_description` |
| C5 | `description` ≤ **1,024 characters** | vendor, verified 2026-08-19 at platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices ("Maximum 1,024 characters") |
| C6 | The skills LISTING truncates each entry's combined text at **1,536 characters** (`skillListingMaxDescChars`) | vendor, verified 2026-08-19 at code.claude.com/docs/en/skills |
| C7 | **Table of contents in every file over 100 lines** | vendor best-practices; guarded by the NEW `test_a_part_over_100_lines_carries_a_contents_list` (T2) |
| C8 | References stay **one level deep** — a part never links to another part | vendor best-practices; guarded by the NEW `test_parts_do_not_link_to_other_parts` (T2) |
| C11 | A path a command names under `.claude/skills/**` resolves — the split tool's two halves cannot drift apart | the NEW `test_every_command_part_pointer_resolves` (T2); the link guard cannot see it, because a command names its part in prose backticks, not as a markdown link |
| C9 | `description:` must be on **ONE physical line** | `tests/test_skill_descriptions.py::_DESCRIPTION` is `^description:\s*(.+)$` — a YAML folded scalar (`description: >`) captures `">"` and makes C4 report every trigger missing. `python-idioms` uses `>` today; the group files must NOT. |
| C10 | `tests/` mypy ceiling **24** (`_TESTS_MYPY_CEILING`) — at the ceiling now | `tests/test_rule_guards_drift.py::test_tests_dir_mypy_errors_do_not_grow` |

### Skill audit trail (§2)

| Skill | Read / skip | One-line reason |
|---|---|---|
| `dry` (`SKILL.md`) | **READ in full** | §3 naming glossary governs the 244 part names; §4 zone-scope carve-out governs the shard read (below) |
| `dry` `cards-*.md` shards | **SKIPPED — licensed** | `dry` §4 zone-scope carve-out: this phase's whole zone is `.claude/skills`, `.claude/commands`, `tooling/skills`, `tests`, `docs/system` — outside the registry's `SCAN_ROOTS = ('apps','libs')`. Probe run as the carve-out demands; its own output: `families in your area: 0 (repo total: 22)` (`uv run python -m tooling.dry.probe.reuse_probe "skills group index part router table of contents description triggers" --area .claude/skills`) |
| `harden-skill` | **READ (`SKILL.md` + `skills.md`)** | B6 edits both; `skills.md` §Global skills is the extinct-class wording |
| `python-idioms` | **SKIPPED** | proof: the phase authors exactly one Python file (`tests/test_skill_parts_shape.py`, T2, 162 lines) — its idioms are covered by mirroring the neighbouring `test_skill_size_drift.py`, which this session read in full |
| `error-handling-patterns` | **SKIPPED** | proof: zero runtime code paths authored; the only Python is two pure-function guards with no I/O and no exception surface |
| `structured-logging` | **SKIPPED** | proof: `logging.md` §4 binds *flows*; this phase adds no flow, no handler, no service. The scripts it RUNS (`seed_estate`, `migrate_passports`) already log (`estate_parts_registered`, `passport_migration_repointed`) and are not edited |
| `python-testing-strategies` | **READ in full** | T2 authors two guards with RED fixtures; the phase's DoD is a green `uv run pytest tests/` |
| `python-layered-architecture` · `python-design-patterns` · `async-python-patterns` · `telegram-features` · `postgres-patterns` · `redis-patterns` · `fastapi-patterns` · `python-performance` · `docker-patterns` · `docker-networking-images` · `mock-telegram-server` · `test-quality` | **SKIPPED** | proof (all): `file-map.md` routes each to a topic this phase does not touch — no module/layer, no abstraction, no async, no bot handler, no SQL/migration, no Redis state, no API route, no hot path, no compose/deploy, no mock-server change, no business logic. These skills are this phase's *cargo*, not its subject matter |
| `superpowers:writing-plans` | **READ** | plan structure + No-Placeholders discipline (dev-plan §5) |

---

## 2. Norms & Safeguards

**N1 — the harden marker is a PRECONDITION of every Execute write.**
`.claude/hooks/require-harden-marker.sh` blocks every `Edit`/`Write` into
`.claude/{skills,commands,rules,hooks}/` unless `others/harden/marker.md`
exists AND contains a `docs-fetch:` line AND a `form:` line. Carve-outs are
`.claude/skills/dry/` and `ai/surfaces/` only — neither applies here. ~230 of
this phase's writes are gated. T1 writes the marker; each group task re-points
its `target:` line.

**N2 — `git mv` then edit; carve MECHANICALLY, never by retyping.** Every moved
file starts as `git mv` (Bash, so history follows the content) and is edited in
place afterwards. A file that is CUT is `git mv`-ed to its first part's name,
then the tail is carved out by a LINE-RANGE extraction (`sed -n 'A,Bp'` /
`head -n`), never by retyping the content through `Write`. Never `Write` a fresh
copy over a source — that loses the rename in `git log --follow`.
**Amended at Execute 2026-08-19** (this norm previously said the tail is carved
"with `Write`"): the `Write` tool re-types the content through the model, which
is precisely the re-wrap / transcription risk N3 and N8 exist to forbid — over
37,584 moved lines it is also the phase's largest error surface. A line-range
extraction is verbatim BY CONSTRUCTION, so `/prove-pure-move` can only ever see
N3.1/N3.2/N3.3/N4 differences. The harden gate is unaffected: it is an
accountability artifact (`others/harden/marker.md`, written in T1 BEFORE any
estate write) and the gate's own header names the Edit/Write-tool scope, so a
shell-side carve after the marker exists circumvents nothing. `Write`/`Edit`
stay the tools for AUTHORED content — the four index `SKILL.md` files,
`retired.json`, the guards — and for surgical repoints.

**N3 — the THREE permitted content changes. Nothing else.**
Anything else noticed while packing is JOURNALLED as a selfheal row against the
new artifact (design §5) — never fixed by hand.

1. **Frontmatter strip.** A head `SKILL.md` becoming a part loses its YAML
   block (C2). Its `description` text is raw material for the group description
   and for `retired.json`; nothing else of it survives.
2. **Path-string rewrite.** Inside moved content, `references/<x>.md` becomes
   `<new-part-name>.md`, and `~/.claude/skills/<skill>/…` becomes the new group
   or part name. These are TEXT mentions in backticks, not markdown links —
   they must NOT become `[…](…)` links (C8). Example, `postgres-patterns/SKILL.md:27`:
   `-> \`references/security.md\`` → `-> \`postgres-security.md\``.
3. **Contents list insertion.** Every part over 100 lines gains, immediately
   after its H1, a `## Contents` list of ITS OWN H2 headings (C7). It is
   GENERATED from the file's own headings, never authored — so it lists no
   other part and cannot drift into routing. A pre-existing `## Table of
   Contents` in a CUT source is REPLACED by the regenerated one: after the cut
   it lists sections that left for another part, which is the same dead end C7
   exists to prevent. Anchor links are safe to generate — the link guard's
   `_MD_LINK` requires a `.md` target, so a same-file `#anchor` is outside it —
   and they are generated with GitHub's slug rule, the one
   `test_skill_size_drift.py::_heading_slugs` implements.
   **Amended at Execute 2026-08-19 — a TAIL part gains an H1 too.** §6 says the
   source's H1 rides the FIRST part, so every LATER part starts mid-document
   with no title, and N3.3 above has no H1 to insert after. Each tail part
   therefore opens with one authored H1 line naming what that part covers. It
   is the only authored line in a moved part; `/prove-pure-move` sees it as a
   `>` line and it is classified as N3.3.

**N4 — pointer conversion is the ONE further change, and its test is narrow.**
Convert a claim that asserts **what is current/latest/default TODAY**
("PostgreSQL 18 is the current stable major (18.4)") into a pointer to its live
source. Do NOT touch a **version GATE** ("Message Effects (Bot API 7.7+)") —
a gate is historical and never rots; converting gates would gut the content.
Detection grep (run per group, list every hit and its verdict in the commit
message):
`grep -rniE '(current(ly)? (stable|version|release)|latest (stable|version)|as of (20|July|August)|^\*\*Baseline)' <group-dir>`
Measured across the whole home estate this session: **8 hits, of which 2 are
already pointers and 2 are Lua/prose false positives** — the real conversion
set is small and enumerable, not systematic.

**N5 — clocks are set deliberately (design B2-B5, grill finding 5).**
A part INHERITS its source head's `rot_speed` + `verified_version` +
`verified_at`, carried by `migrate_passports.py`. A part registers CLOCKLESS
(= is simply omitted from that move's `new_paths`) ONLY if N4 converted every
volatile fact in it. `docker-patterns` and `docker-networking-images` have no
passport to carry — their parts inherit `rot_speed` only, which the same
`_CARRY` statement writes (the other two columns are NULL at the source).

**N6 — naming (dry §3 "Naming is the search key"; design §8 W3C source).**
`<group>/<slug>-<subject>.md`. NO ordinals (`-1`, `-part2`), NO status words
(`-new`, `-advanced`, `-continued`), NO format markers. The slug table is §6.
A head that fits the cap keeps the bare slug (`postgres.md`); a head that is
cut keeps the bare slug for its FIRST part.

**N7 — commit discipline.** Six commits, each independently revertable, each
green on `uv run pytest tests/` before it lands. A group commit that leaves one
dangling reference is incomplete (design §5). Commit message body enumerates:
the parts created, every N3.2 path rewrite class, every N3.3 Contents insertion
count, every N4 conversion with its verdict, and the `/prove-pure-move` result.

**N8 — `/prove-pure-move` reading.** Run per group as
`/prove-pure-move <baseline-sha> md`. It will NOT print `IDENTICAL`: the
frontmatter strip shows as `<` lines, the Contents lists as `>` lines, the path
rewrites as paired `<`/`>`. EYEBALL every entry and confirm each belongs to
N3.1/N3.2/N3.3/N4 — anything else is a real violation, STOP.

**N9 — the eval writes into the live repo.** `run_eval.py` creates
`.claude/commands/<name>-skill-<uuid8>.md` for each query and unlinks it in a
`finally`. Probed this session: no orphan remained, `git status` clean. Still:
after every eval run, `ls .claude/commands/` and `git status --short` before
committing. Never run an eval concurrently with `pytest`.

**N12 — a repoint follows what the CALLER wants, not where the file went.**
The three tools each end up as TWO artifacts (a command + a knowledge part), so
every existing reference must be re-aimed at the half it actually needs. Two
directions, never mixed:
- **Caller wants the WORK done → point at the COMMAND** (`/tighten-types`,
  `/try-except`, `/pre-mortem`). Sites: `dev-execute:17,117`,
  `dev-post-work:78-79`, `dev-design:141`, `dev-plan:44`.
- **Caller wants the CHECKLIST to apply inline → point at the PART.**
  `.claude/commands/audit.md` says "Read skill … and apply its **checklist**"
  — the checklist is precisely the half that becomes a part. So:
  `audit.md:51` → `.claude/commands/tighten-types.md` (not split, its checklist
  stays in the command); `audit.md:61` →
  `.claude/skills/writing-python/try-except-checklist.md`; `audit.md:70` →
  `.claude/skills/writing-python/pre-mortem-fragility-catalogue.md`.
- **The COMMAND points at its own part**, one line, one level — the shape
  `.claude/commands/test-quality.md:12,15` already ships today.
- **Nothing points the other way.** A part never links to a command, never
  links to another part (C8); its only permitted upward link is its group's
  `SKILL.md`. Parts are terminal.

**N11 — headroom: the Contents list COSTS lines.** N3.3 adds one line per H2
plus a heading and a blank line — 6-14 lines on a typical part. Every CUT part
must therefore measure **≤230 lines BEFORE insertion**. §6's ranges are already
set to that budget; if an insertion still crosses 250, move the part's LAST
section into the following part and record the adjustment in the commit
message.
**Amended at Execute 2026-08-19 — the budget binds 1:1 ROWS TOO.** N11 was
written for CUT rows, but a 1:1 source over ~235 lines breaks the cap the same
way the moment its Contents list is inserted, and §6 derives 1:1 rows by NAME
only, so nothing sized them. Measured in B3: `mock-telegram-server/SKILL.md`
(250) landed at 256 and `commands-bot-info.md` (246) at 260. Rule: a 1:1 source
that would cross 250 after insertion becomes a CUT row like any other, split at
its nearest section boundary, and the split is recorded in the commit message.
The carve tool flags every over-cap part by name, so this is caught mechanically
per group rather than at the suite. Verify per group with
`find .claude/skills/<group> -name '*.md' | xargs wc -l | sort -n | tail -3`.

**N10 — inherited RED.** Baseline for this phase = the commit before T1.
`uv run pytest tests/` and `uv run mypy tests/` are captured there (T1) so any
red is provably pre-existing (`selfheal.md` §Inherited RED).

---

## 3. Clarify log — every ambiguity found at Plan, and its resolution

Nothing is left open. Items 1, 2 and 3 are design GAPS closed here under the
design's own precedents; each is reported to the owner as a 🟡 row so a veto is
possible before Execute.

**Q1 — `pre-mortem` (293 lines) and `try-except` (349) do not fit
`.claude/commands/`.** Design B1 says the three tools "are all single-file" and
moves them; but the house cap (C1) covers `.claude/commands/**` as well as
`.claude/skills/**`, and DoD 1 says "every file ≤250 lines". A straight move
lands B1 RED.
**Resolution:** apply §4's own precedent (the `test-quality` split) to both.
The PROCEDURE stays the command; the KNOWLEDGE becomes parts of
`writing-python`; and — exactly as §4 argues for `test-quality` — both ride
**B2**, because a part needs the group directory B2 creates and no intermediate
commit may leave a dangling path. B1 therefore moves `tighten-types` (245
lines) alone. Splits:
- `try-except` → command keeps intro + Scope + Workflow + Presenting Changes +
  Critical Rules; `writing-python/try-except-checklist.md` takes "Analysis
  Checklist" (lines 54-208, 155) and `writing-python/try-except-patterns.md`
  takes "Common Patterns to Flag" (210-309, 100).
- `pre-mortem` → command keeps intro + Scope + Workflow + Post-Mortem Format +
  Calibration + Output File Structure + Critical Rules (≈185 lines);
  `writing-python/pre-mortem-fragility-catalogue.md` takes "Fragility
  Catalogue" (55-162, 108).
Both commands then read their part by name, exactly as
`.claude/commands/test-quality.md` reads its two.

**Q2 — `retired.json` has no authoring task in the design.** The f7a guard
(C4) is "load-bearing the moment f7b files its first retirement", the file says
"f7b fills `retired`", and the design never tasks it.
**Resolution:** each group task fills its own rows (T4/T6/T8/T10), so the guard
goes green inside the same commit that retires the names. 23 rows — the three
tools and `test-quality` KEEP their names as commands, but `test-quality`'s
knowledge does move, so it gets a row too (24 rows total; its `group` is
`writing-python`). Triggers are chosen from phrases that already appear in the
group description, so C4 cannot red on a phrase nobody wrote.

**Q3 — B6 deletes the README that documents `retired.json`'s row shape.**
**Resolution:** before deleting `tooling/skills/trigger_bank/README.md`, B6
rewrites `retired.json`'s own `comment` field to carry the row shape and name
its single reader. The file then documents itself.

**Q4 — design §6 says "the listing cap is tighter than the field cap".** It is
not: 1,536 > 1,024. Verified live this session at both vendor pages.
**Resolution:** the binding number for a `description` field is **1,024**
(C5); 1,536 is the listing budget for the entry's combined text (C6). The plan
uses 1,024 and the executor measures with `wc -c`. Harmless in the design's
direction (it was already planning against the stricter behaviour).

**Q5 — DoD 3 says `building-telegram-bots` and `building-webapps` have NO
harvested question material.** They do: 11 home skills carry
`evals/evals.json` (skill-creator's *quality* eval format —
`{skill_name, evals:[{id, eval_name, prompt, assertions}]}`), 3 prompts each,
including `telegram-features`, `telegram-webapp`, `ios-telegram-style`,
`mobile-form-ux`, `vanilla-js-modern`, `webapp-styles`.
**Resolution:** those `prompt` strings are harvested as POSITIVE queries
(`{"query": <prompt>, "should_trigger": true}`) — 6 for telegram-bots, 12 for
webapps. Only the NEGATIVES are authored new, and they are borrowed from the
other groups' positives (a webapp question must not fire `running-infra`).
"Authored NEW" in DoD 3 shrinks to "negatives authored"; the requirement is met
more cheaply and with better grounding.

**Q6 — B1's registry handling is unspecified.** The design assigns "that
group's registry migration" to B2-B5 only, so the three tools' passports (all
`rot_speed=slow`, `verified_at=2026-08-04`) would be lost: `sweep_vanished`
retires the old rows after two misses and the new `command` rows arrive bare.
**Resolution:** every commit that moves a source runs the seeder + a
`moves.json` of its own, B1 included. Carrying a passport onto a `command` row
is inert today (`checker.wants_passport_audit` requires
`kind='skill' AND category='knowledge'`) but it is what DoD 5 asks for and it
costs nothing.

**Q7 — the design's B1 caller list misses `dev-plan`.** Fresh grep: the three
tools are referenced by NAME in `.claude/skills/dev-plan/SKILL.md:44` as well
as in `dev-design:141`, `dev-execute:17,117`, `dev-post-work:78-79` and by PATH
in `.claude/commands/audit.md:51,61,70`. The design named four files; there are
five. (`.claude/commands/perf.md:23` "try-except in loop" is English prose, not
a reference — do not touch it.)

**Q8 — how big may the DoD-3 eval be?** The owner cut the comparison re-run
partly for its "~240 more sessions" cost, so the forward check must not
reintroduce it.
**Resolution:** **8 queries per group (5 positive + 3 negative) ×
`--runs-per-query 3` = 24 `claude -p` sessions per group, 96 total**, run
INSIDE that group's own task so the load is spread across four commits, with
`--model sonnet --num-workers 4`. Vendor asks "at least three evaluations"; 8 is
2.6×.
**Amended at Execute 2026-08-19 — the model is `sonnet`, not `haiku`.** haiku
was chosen because its pre-move baseline was the complete one (80/80), but the
instrument cannot see anything on it: `run_eval.py` counts a run as triggered
only if the session actually CALLS `Skill`/`Read` (and returns False the moment
any other tool comes first, `run_eval.py:140-141`), and a one-shot
`claude -p --model haiku` in this repo makes ZERO tool calls — it just answers.
Measured: the whole writing-python set scored `trigger_rate=0.00` on every
query, positives and negatives alike, with an empty stderr (so not the Q8
transient-failure mode); a bare probe of one positive confirmed 0 tool calls.
The SAME query on `--model sonnet` calls `Skill(writing-python)` FIRST and then
reads `testing-pytest-async.md` — the description and the index both work. The
Plan-time probe's "1/2 passed" was this failure already: the positive failing
and the negative passing vacuously. A 0.00 across an entire set is therefore
read as INSTRUMENT, never as description — the description is only revised when
positives and negatives separate.
**Side effect to contain:** an eval subprocess inherits the user's global
`CLAUDE.md`, and one probe session edited `~/.claude/english-vocab.md`. The
owner's memory files are `door_memory` = CLOSED, so the file is backed up to
`others/f7b/english-vocab.backup.md` before the eval runs and restored after. Instrument caveat, from `run_eval.py:221-225`: a subprocess
exception is counted as a NON-trigger, so a transient failure looks like a
failed positive — **re-run any failing positive query on its own before
treating it as a real miss** (the baseline measured 20 % transient failure at
haiku under shared-limit load, `claude-budget.md`).

**Q9 — where do the eval sets and results live?** B6 deletes the bank material
"after its last use", so committing derived copies would contradict it.
**Resolution:** eval sets and JSON results are scratch —
`others/f7b/evals/<group>.json` and `<group>-result.json` (gitignored,
`CLAUDE.md`). The pass/fail SUMMARY goes in the group's commit message and in
the hand-off, which is the evidence channel.

**Q10 — flatness vs. the heads' own routing lines.** Every head carries
`-> \`references/x.md\`` pointers and a "Detailed References" list. Deleting
them would be a fourth content change; making them links would break C8.
**Resolution:** they are plain backticked TEXT in the source and stay plain
backticked text (N3.2). They are mentions, not links: C8's guard matches
`](…​.md)` and never sees them. The group index carries the real links.

**Q11 — two properties DoD 1 demands have no guard** ("flat", "table of
contents"): a naked promise over 244 files (`selfheal.md` ruler §3).
**Resolution:** T2 adds both guards, with RED fixtures, in B1 — so they are
live BEFORE the parts land in B2-B5. New file
`tests/test_skill_parts_shape.py` (not appended to `test_skill_size_drift.py`,
which is 209 lines and would cross its own 250 cap — the same reasoning that
created `test_skill_descriptions.py`).
**Scope, learned by running them at Plan:** repo-wide, both guards go RED on
work this phase did not do — five existing parts over 100 lines carry no
Contents list (`dev-plan/self-verify-items.md`,
`harden-skill/{brain-template,rules,self-check,skills}.md`) and `harden-skill` +
`dry` hold ~20 part→part links. That is inherited RED (`selfheal.md` §Inherited
RED): proven pre-existing here, journalled in T12, not absorbed. The live
assertions are therefore scoped to the four NEW group directories — which is
precisely what DoD 1 promises — and the fixtures carry the proof that the
predicates fire.

**Q12 — `seed_estate.py` keeps dead home-skill names** (`_ROT`,
`_FAST_ROT_SKILLS`, `_MEDIUM_ROT_SKILLS`, `_UTILITY_GLOBAL_SKILLS`,
`_PASSPORT_VERSION`, and the whole `home.glob("skills/*/SKILL.md")` loop) once
`~/.claude/skills` is empty.
**Resolution:** do NOT edit — design §5 B6 keeps the home lane alive until two
Saturdays prove its queue empty, and this is that lane's seeding half. Journal
it as a selfheal row in B6, together with the home-lane DEAD-candidate row the
design already asks for.

---

## 4. External-API verification ledger (§3)

Everything named is verified against a CURRENT source, this session.

| Dep / surface | Verified | Source |
|---|---|---|
| `skill-creator` `run_eval.py` — CLI | `--eval-set` (JSON file) · `--skill-path` (dir needing `SKILL.md`) · `--description` · `--num-workers` (10) · `--timeout` (30) · `--runs-per-query` (3) · `--trigger-threshold` (0.5) · `--model` · `--verbose` | read at `/root/.claude/plugins/marketplaces/claude-plugins-official/plugins/skill-creator/skills/skill-creator/scripts/run_eval.py` (marketplace copy refreshed 2026-08-19 13:30) |
| …eval-set schema | a bare JSON **list** of `{"query": str, "should_trigger": bool}` — NOT the `{skill_name, evals:[…]}` shape of the per-skill `evals/evals.json` | `main()` does `json.loads(...)`, `run_eval()` reads `item["query"]` / `item["should_trigger"]` |
| …output | `{skill_name, description, results:[{query, should_trigger, trigger_rate, triggers, runs, pass}], summary:{total, passed, failed}}` on stdout | same file |
| …failure semantics | a worker exception prints `Warning: query failed` to stderr and records `False` → indistinguishable from a non-trigger (Q8's re-run rule) | `run_eval.py:221-225` |
| …**runnable probe, consumer shape** | RAN from `/root/clinic-bot` with `PYTHONPATH=<skill-creator-dir>` and a 2-query set: exited 0, printed the JSON above, `1/2 passed`. Left NO file behind (`ls .claude/commands/` + `git status --short` clean). Confirms (a) the `scripts.utils` import needs `PYTHONPATH`, (b) `find_project_root()` resolves to `/root/clinic-bot` only when cwd is the repo — running from the plugin dir resolves to `/root` and would evaluate the wrong estate | this session |
| `migrate_passports.py` | `--mapping <file>` (required) · `--apply` (dry-run is the default). `moves.json` = list of `{old_path, new_paths:[…], dominant?}`. `_resolve` raises `UnknownArtifact` unless **both** the old path and EVERY new path are LIVE rows — so the seeder must run BEFORE the migration. Empty `new_paths` → `ValueError` at load. A target claimed by 2+ moves without exactly one `dominant` → `ConflictingClaim` | read this session; behaviour pinned by its green tests |
| `seed_estate.py` | `_part_seeds` registers every non-`SKILL.md` `.md` under a head, `parent_path=<head>`, category inherited, **clockless**. Repo group dirs get `category="knowledge"` (they are not in `_UTILITY_REPO_SKILLS`) → head `rot_speed=slow`. `.claude/commands/*.md` is globbed TOP-LEVEL only (another reason no command may gain a subdirectory) | read this session |
| `checker.wants_passport_audit` | `verified_at IS NULL AND kind='skill' AND category='knowledge' AND ttl_days IS NOT NULL` — clockless parts file no audit rows | read this session |
| Vendor: description ≤1,024 chars; third person; what + when | verbatim | platform.claude.com/…/best-practices, fetched 2026-08-19 |
| Vendor: TOC for reference files >100 lines; references one level deep; "at least three evaluations"; gerund naming; avoid `documents`/`data`/`files` | verbatim | same page, same fetch |
| Vendor: listing cap 1,536 chars (`skillListingMaxDescChars`); compaction keeps first 5,000 tokens per skill, 25,000 shared; **"if a skill and a command share the same name, the skill takes precedence"**; personal overrides project | verbatim | code.claude.com/docs/en/skills, fetched 2026-08-19 |

The precedence line is the §4 collision's root cause and its cure: with no
`test-quality` SKILL anywhere, `/test-quality` resolves to the command.

---

## 5. Task graph

Dependency order. `[P]` marks the only genuinely parallel work.

```
T1 marker + baseline
      │
T2 two new guards (RED fixtures)  ──┐
      │                             │  both land in commit B1
T3 tighten-types → command  ────────┘
      │
T4 writing-python parts   ─ T5 writing-python index+registry+eval   → B2
      │
T6 building-telegram-bots ─ T7  …index+registry+eval                → B3
      │
T8 building-webapps       ─ T9  …index+registry+eval                → B4
      │
T10 running-infra         ─ T11 …index+registry+eval                → B5
      │
T12 cleanup + knowledge-sync + journal                              → B6
```

B2→B5 are ordered but not coupled: any one may be reverted alone.

---

### T1 — marker, baseline, scratch (no commit of its own; lands with B1)

**Files:** `others/harden/marker.md` (create) · `others/f7b/` (create).

**Steps**
1. `git rev-parse HEAD` → record as `<BASELINE>` in `others/f7b/baseline.txt`.
   Every `/prove-pure-move` run uses it.
2. Capture the inherited-RED evidence (N10):
   `uv run pytest tests/ 2>&1 | tail -3 > others/f7b/baseline-pytest.txt` and
   `uv run mypy tests/ 2>&1 | grep -c '^tests/.*: error:' > others/f7b/baseline-mypy.txt`.
   Expected: pytest green; mypy count **24** (at the C10 ceiling — any later
   growth is this phase's and must be fixed, not absorbed).
3. Dump the pre-move registry (DoD 5's comparison basis):
   `psql -d selfheal -At -F'|' -c "SELECT path, kind, category, rot_speed, verified_version, verified_at FROM artifacts WHERE path LIKE '/root/.claude/skills/%' AND invalid_at IS NULL ORDER BY path" > others/f7b/registry-pre-move.txt`
   Expected: 27 rows, 25 with a non-empty `verified_at`.
4. Confirm the restore point still exists:
   `git -C /root/.claude log --oneline -1 2101ccd` → prints the snapshot commit.
5. Write `others/harden/marker.md`:
   ```
   target: .claude/skills/{writing-python,building-telegram-bots,building-webapps,running-infra} + .claude/commands/{tighten-types,try-except,pre-mortem}.md
   date: <today>
   docs-fetch: https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices + https://code.claude.com/docs/en/skills (re-fetched at Plan 2026-08-19)
   form: test | prose — the mechanical halves (≤250 lines, no frontmatter, links resolve, Contents present, parts stay flat, retired names reachable) are TESTS (C1-C4, C7, C8); only the four group descriptions and the index routing lines are prose.
   ```

**DoD:** `others/harden/marker.md` contains both `docs-fetch:` and `form:`;
a trial `Write` into `.claude/skills/` is no longer blocked.
**Risk/rollback:** none — `others/` is gitignored.

---

### T2 — the two missing guards `[P with T3]`

**Files:** `tests/test_skill_parts_shape.py` (new).

**TDD steps**
1. Write the failing tests FIRST, each with a `tmp_path` RED fixture (the live
   assertions are near-vacuous today — 27 repo parts, all compliant — so the
   fixtures are what prove the guards can fail; same pattern as
   `test_skill_descriptions.py`).

```python
"""Drift-lock: part hygiene f7b's 244 parts depend on (design DoD 1).

Two properties the design promises and nothing enforced: a part over 100
lines carries a Contents list (vendor: partial reads must still see the
full scope), and a part never links to another part (vendor: references
stay one level deep from SKILL.md). Both are naked promises until here.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files

if TYPE_CHECKING:
    import pathlib

#: A markdown link to a sibling .md — the shape C8 forbids between parts.
_MD_LINK = re.compile(r"\]\(([^)#`\s]+\.md)(?:#[^)`\s]+)?\)")
_CONTENTS = re.compile(
    r"^#+\s+(?:Table of )?Contents\s*$", re.IGNORECASE | re.MULTILINE
)
_TOC_FLOOR_LINES = 100


#: SCOPED to f7b's four groups, not repo-wide. Measured 2026-08-19, BEFORE the
#: move: `harden-skill` and `dry` already carry ~20 part->part links and five
#: parts over 100 lines have no Contents list (`dev-plan/self-verify-items.md`,
#: `harden-skill/{brain-template,rules,self-check,skills}.md`). Those are
#: inherited RED — this phase did not arm them and does not absorb them; they
#: are journalled as a selfheal row in B6. DoD 1 promises these two properties
#: of the NEW groups, and that is exactly what is enforced here.
_GROUPS = (
    "writing-python",
    "building-telegram-bots",
    "building-webapps",
    "running-infra",
)


def _parts(under: str) -> tuple[pathlib.Path, ...]:
    return tuple(
        p for p in iter_repo_files(suffix=".md", under=under) if p.name != "SKILL.md"
    )


def _group_parts() -> tuple[pathlib.Path, ...]:
    return tuple(
        part for group in _GROUPS for part in _parts(f".claude/skills/{group}")
    )


def _missing_contents(parts: tuple[pathlib.Path, ...]) -> list[str]:
    missing = []
    for part in parts:
        text = part.read_text(encoding="utf-8")
        if len(text.splitlines()) > _TOC_FLOOR_LINES and not _CONTENTS.search(text):
            missing.append(str(part))
    return missing


#: A repo-relative part path named inside a command. The lookbehind skips
#: `~/.claude/skills/...` — a HOME path is outside this repo and unresolvable
#: here by construction, which is also why this guard is vacuous until f7b
#: repoints the eight existing pointers.
_PART_REF = re.compile(r"(?<![~\w/])\.claude/skills/[A-Za-z0-9._/-]+\.md")


def _dangling_part_refs(
    root: pathlib.Path, commands: tuple[pathlib.Path, ...]
) -> list[str]:
    """Command→part pointers that no longer resolve.

    The command half of a split tool reads its knowledge half by PATH, in
    prose backticks — not as a markdown link — so the link guard in
    `test_skill_size_drift.py` cannot see it. Renaming a part would leave the
    command reading nothing, silently. f7b creates three such pointers on top
    of the two `test-quality.md` already ships.
    """
    dangling: list[str] = []
    for command in sorted(commands):
        for ref in _PART_REF.findall(command.read_text(encoding="utf-8")):
            if not (root / ref).is_file():
                dangling.append(f"{command.name}: {ref}")
    return dangling


def _cross_links(parts: tuple[pathlib.Path, ...]) -> list[str]:
    offenders = []
    for part in parts:
        for target in _MD_LINK.findall(part.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "/")):
                continue
            if (part.parent / target).name != "SKILL.md":
                offenders.append(f"{part}: {target}")
    return offenders


def test_a_long_part_without_contents_is_caught(tmp_path: pathlib.Path) -> None:
    """RED FIXTURE — the live tree is compliant, so this is the proof."""
    (tmp_path / "long.md").write_text("# T\n" + "x\n" * 120, encoding="utf-8")

    assert _missing_contents((tmp_path / "long.md",)) == [str(tmp_path / "long.md")]


def test_a_short_part_needs_no_contents(tmp_path: pathlib.Path) -> None:
    (tmp_path / "short.md").write_text("# T\n" + "x\n" * 20, encoding="utf-8")

    assert _missing_contents((tmp_path / "short.md",)) == []


def test_a_part_linking_another_part_is_caught(tmp_path: pathlib.Path) -> None:
    """RED FIXTURE — zero part→part links exist today (measured 2026-08-19)."""
    (tmp_path / "a.md").write_text("[x](b.md)\n[up](SKILL.md)\n", encoding="utf-8")

    assert _cross_links((tmp_path / "a.md",)) == [f"{tmp_path / 'a.md'}: b.md"]


def test_a_command_pointing_at_a_missing_part_is_caught(tmp_path: pathlib.Path) -> None:
    """RED FIXTURE — zero REPO-relative command→part pointers exist today
    (measured 2026-08-19: all eight are still `~/`-prefixed home paths, which
    the lookbehind skips by construction)."""
    (tmp_path / "c.md").write_text(
        "read `.claude/skills/writing-python/gone.md` "
        "and `~/.claude/skills/x/SKILL.md`\n",
        encoding="utf-8",
    )

    assert _dangling_part_refs(tmp_path, (tmp_path / "c.md",)) == [
        "c.md: .claude/skills/writing-python/gone.md"
    ]


def test_every_long_group_part_carries_a_contents_list() -> None:
    missing = _missing_contents(_group_parts())

    assert missing == [], (
        "part over 100 lines with no '## Contents' list — a partial read cannot "
        "see its scope (vendor best-practices):\n" + "\n".join(missing)
    )


def test_group_parts_do_not_link_to_other_parts() -> None:
    offenders = _cross_links(_group_parts())

    assert offenders == [], (
        "part links to another part — references stay ONE level deep from "
        "SKILL.md (vendor best-practices; design B2-B5 'flat'):\n"
        + "\n".join(offenders)
    )


def test_every_command_part_pointer_resolves() -> None:
    dangling = _dangling_part_refs(
        _REPO_ROOT, iter_repo_files(suffix=".md", under=".claude/commands")
    )

    assert dangling == [], (
        "command points at a part that is not there — the split tool's two "
        "halves drifted apart (plan N12):\n" + "\n".join(dangling)
    )
```

2. Run `uv run pytest tests/test_skill_parts_shape.py -q` → expect **7 passed**
   (VERIFIED at Plan by extracting this exact block and running it: 7 passed,
   `ruff check --select F,E,W,I,UP,B,C4,SIM,RET,PTH,TC,ANN` clean, `mypy`
   clean, 162 lines, max column 88). All three live assertions are vacuous
   until B2 creates the first group — the four fixtures are what prove the
   predicates fire, exactly as `test_skill_descriptions.py` documents for its
   own empty-`retired` case.
3. Prove the fixtures are not vacuous: temporarily invert one assertion, see it
   red, revert. Record the observation in the commit message.
4. `uv run mypy tests/test_skill_parts_shape.py` → 0 new errors (C10).

**DoD:** 7 tests pass; `uv run mypy tests/ | grep -c '^tests/.*: error:'` is
still **24**; `uv run pytest tests/` fully green.
**Risk:** `_cross_links` allows links to `SKILL.md` (the index) — that is the
one legal upward link. Rollback: `git revert` the B1 commit; nothing else
depends on these guards until B2.

---

### T3 — `tighten-types` becomes a command (B1) `[P with T2]`

**Files**
- `git mv /root/.claude/skills/tighten-types/SKILL.md .claude/commands/tighten-types.md`
  (cross-repo — use `cp` + `rm` and `git add`, since `/root/.claude` is a
  DIFFERENT git repo; record the source sha `2101ccd` in the commit message as
  the provenance).
- Strip the YAML frontmatter (N3.1); the file's first line becomes the
  one-line description, matching every existing command (`audit.md:1` etc.).
  Keep `$ARGUMENTS` under `## Scope` — it is already there.
  Result: 245 − 5 = **240 lines** ≤ 250. ✓
- Delete `/root/.claude/skills/tighten-types/` entirely.

**Repoints (all five sites of Q7 that mention `tighten-types`)**
| File | Line | From | To |
|---|---|---|---|
| `.claude/commands/audit.md` | 51 | ``Read skill `~/.claude/skills/tighten-types/SKILL.md` `` | ``Read `.claude/commands/tighten-types.md` `` |
| `.claude/skills/dev-execute/SKILL.md` | 17, 117 | `` `tighten-types` `` (as a skill to invoke) | `/tighten-types` |
| `.claude/skills/dev-post-work/SKILL.md` | 78 | same | `/tighten-types` |
| `.claude/skills/dev-plan/SKILL.md` | 44 | "`tighten-types` and `try-except` are EXECUTE-time audit skills" | "…are EXECUTE-time audit COMMANDS" |

`dev-execute`/`dev-post-work`/`dev-plan` also name `try-except` and
`pre-mortem`, which do not move until B2 — edit ONLY the `tighten-types` half
here, so no line points at a file that does not exist yet.

**Registry (Q6)**
1. `uv run python -m tooling.selfheal.seed_estate` → the new command row exists.
   Verify: `psql -d selfheal -At -c "SELECT path FROM artifacts WHERE path='.claude/commands/tighten-types.md' AND invalid_at IS NULL"`.
2. `others/f7b/moves-b1.json`:
   ```json
   [{"old_path": "/root/.claude/skills/tighten-types",
     "new_paths": [".claude/commands/tighten-types.md"]}]
   ```
3. Dry run, read the numbers, then apply:
   `uv run python -m tooling.selfheal.migrate_passports --mapping others/f7b/moves-b1.json`
   → expect `DRY RUN … stamped=1 invalidated=1`.
   Then the same with `--apply` → `APPLIED: stamped=1 invalidated=1 repairs_repointed=0 repairs_needing_text_review=()`.

**DoD**
- `wc -l .claude/commands/tighten-types.md` ≤ 250.
- `/root/.claude/skills/tighten-types` gone; `grep -rn 'skills/tighten-types' .` → only historical docs.
- `uv run pytest tests/` green (C1-C4, C7, C8 included).
- `psql`: the command row carries `rot_speed='slow'`, `verified_at='2026-08-04'`.
**Commit B1:** `feat(selfheal-f7b): tighten-types becomes a command; part-shape guards`
**Risk/rollback:** single `git revert`; the home original is recoverable from
`~/.claude` commit `2101ccd`.

---

### T4 — `writing-python` parts (B2)

**Sources:** the 9 skills of §6's `writing-python` table, plus the `try-except`
and `pre-mortem` knowledge halves (Q1). **42 source files → 58 parts, plus 3
tool-knowledge parts = 61.**

**Steps (repeat per source file, in the §6 table's order)**
1. `git mv`/copy the file to its target name (§6 table; CUT rows carry their
   exact section ranges).
2. Strip frontmatter if it was a `SKILL.md` (N3.1).
3. For a CUT row: keep the named sections in the first part, `Write` the
   remaining sections into the next part(s) VERBATIM, in source order — never
   reorder, never re-wrap (`/prove-pure-move` compares a multiset, but a
   re-wrap changes lines and is a real violation here).
4. Rewrite path strings (N3.2).
5. Insert `## Contents` if the part is >100 lines (N3.3).
6. Run N4's grep; convert only "current/latest/default today" claims; note each
   in the commit message. Known hits in this group:
   `python-performance/SKILL.md:234` ("current stable release" for PEP 779) —
   convert to a pointer at python.org's release page.
7. Delete the home original directory.

**Also in this task (Q1):** author `.claude/commands/try-except.md` and
`.claude/commands/pre-mortem.md` from their split halves, give each ONE line
reading its own part (the `test-quality.md:12,15` shape), repoint every caller
per **N12** — `audit.md:61,70` at the PARTS, `dev-execute:17,117`,
`dev-post-work:78-79`, `dev-design:141`, `dev-plan:44` at the COMMANDS — and
delete both home dirs.

**DoD**
- `find .claude/skills/writing-python -name '*.md' | xargs wc -l | sort -n | tail -1` ≤ 250.
- No file in the group starts with `---`, except `SKILL.md` (T5).
- `uv run pytest tests/test_skill_parts_shape.py tests/test_skill_size_drift.py -q` green.
- `/prove-pure-move <BASELINE> md` → every `<`/`>` line classified as N3.1/N3.2/N3.3/N4.

---

### T5 — `writing-python` index, registry, eval (B2, same commit as T4)

**1. `.claude/skills/writing-python/SKILL.md`.** Shape:

```markdown
---
name: writing-python
description: <ONE physical line, ≤1024 chars — §7 draft>
---

# Writing Python

<2-3 lines: what this group covers and how to use it>

Find a topic fast: `grep -il "<concept>" .claude/skills/writing-python/*.md`

## Parts

- [async.md](async.md) — open when writing asyncio: TaskGroup, as_completed, timeouts, cancellation, blocking calls
- [async-task-lifecycle.md](async-task-lifecycle.md) — open when a task must be supervised, cancelled cleanly or shut down gracefully
… one line per part, ROUTING ONLY (grill finding 6: no substance here)
```

Rules: ONE line per part (link + "open when…" on the same line) keeps the index
≤250 lines even for `running-infra`'s 80 parts (80 routing lines + ~20 of
header and grep hint ≈ 100). The "open when" text is
derived from the part's own H2 headings — it names triggers, never answers.
`description:` on ONE physical line (C9).

**2. `retired.json`** — append the 9 rows for this group (Q2). Example:
```json
{"name": "python-layered-architecture", "group": "writing-python",
 "triggers": ["layers", "Hexagonal", "DDD", "repositories"]}
```
Every trigger MUST already be a substring of the description written in step 1.

**3. Registry.**
- `uv run python -m tooling.selfheal.seed_estate` — registers the group head
  (category `knowledge`, `rot_speed=slow`) and all ~57 parts (clockless).
  Verify: `psql -d selfheal -At -c "SELECT count(*) FROM artifacts WHERE path LIKE '.claude/skills/writing-python/%' AND invalid_at IS NULL"` → the part count.
- `others/f7b/moves-b2.json` — one object per SOURCE head, `new_paths` listing
  every part that inherits its clock (N5). Every source head maps to disjoint
  targets, so no `dominant` flag is needed anywhere in this phase; if a later
  edit makes two heads feed one part, `ConflictingClaim` will say so.
- Dry run → read `stamped`/`invalidated` → `--apply`.
  Expect `invalidated=9` (one per source head; `try-except`/`pre-mortem` are
  B1/B2 commands and belong to `moves-b1.json`/this file's command rows).

**4. Eval (DoD 3, Q8).**
- Build `others/f7b/evals/writing-python.json`: 5 positives + 3 negatives.
  Positives: sample 5 from `tooling/skills/trigger_bank/banks/python-layered-architecture.json`
  (`should_trigger: true` rows). Negatives: 3 `should_trigger: false` rows from
  the same bank, or a positive from `banks/docker-patterns.json` re-labelled
  `false`.
- Run:
  ```bash
  PYTHONPATH=/root/.claude/plugins/marketplaces/claude-plugins-official/plugins/skill-creator/skills/skill-creator \
  python3 $PYTHONPATH/scripts/run_eval.py \
    --eval-set others/f7b/evals/writing-python.json \
    --skill-path .claude/skills/writing-python \
    --runs-per-query 3 --num-workers 4 --timeout 90 --model haiku --verbose \
    > others/f7b/evals/writing-python-result.json
  ```
  (run from `/root/clinic-bot` — `find_project_root()` depends on it.)
- Re-run any FAILING POSITIVE on its own before believing it (Q8).
- Target: `summary.passed >= 7/8`. Below that, revise the description (add the
  missing trigger vocabulary, key use case first) and re-run — at most **two**
  revisions, then record the residual in the commit message and the hand-off
  and move on (design §6a leaves this risk explicitly ACCEPTED).
- `ls .claude/commands/` + `git status --short` (N9) before committing.

**DoD**
- `wc -c` of the description ≤ 1,024; `grep -c '^description:' SKILL.md` = 1 and the value is on one line.
- `uv run pytest tests/` fully green — including C4, now non-vacuous.
- Eval result file exists; `summary` recorded in the commit message.
**Commit B2:** `feat(selfheal-f7b): writing-python group — 9 skills + 2 tool knowledge halves become parts`

---

### T6 / T7 — `building-telegram-bots` (B3)
### T8 / T9 — `building-webapps` (B4)
### T10 / T11 — `running-infra` (B5)

Identical shape to T4/T5, with these per-group specifics:

| | B3 telegram-bots | B4 webapps | B5 running-infra |
|---|---|---|---|
| Sources → parts | 30 → 48 | 30 → 55 | 34 → 80 |
| Repoints in the same commit | — | `webapp/.claude/rules/webapp.md` (8 lines) · `webapp/.claude/rules/webapp-dev-plan.md` (9) · `.claude/skills/webapp-audit/SKILL.md:15` | `.claude/commands/db-audit.md:17` |
| `retired.json` rows | 3 | 7 | 5 |
| Eval positives | harvested from `telegram-features/evals/evals.json` + `telegram-webapp/evals/evals.json` `prompt` fields (6 available, take 5) — Q5 | harvested from the 4 webapp `evals/evals.json` files (12 available, take 5) — Q5 | sample 5 from `banks/docker-patterns.json` + `banks/redis-patterns.json` |
| Eval negatives | 3, borrowed from the other groups' positives | 3, same | 3, same |
| Known N4 conversions | none found by the grep | none | `postgres-patterns/SKILL.md:10` "Baseline (July 2026): PostgreSQL 18 is the current stable major (18.4)" → pointer to postgresql.org/support/versioning; `container-images.md:1689,1749` are ALREADY pointers — leave them |

**B4's webapp rules are `.claude/rules/`-class files** (`webapp/.claude/rules/`)
— the harden gate covers them (N1, already satisfied) and `rules-gate.sh` fires
on the commit. They carry no new promise (a path repoint only), so no new guard
is owed; the MANDATORY zero-context wording reader
(`process.md` §Hard boundaries; `selfheal.md` doors table) DOES apply to them —
dispatch it as the last step before the B4 commit, fix what it finds yourself,
then commit. Description ends with `[sonnet]` (`agent-models.md`).

**Commits:** B3 `feat(selfheal-f7b): building-telegram-bots group` ·
B4 `feat(selfheal-f7b): building-webapps group` ·
B5 `feat(selfheal-f7b): running-infra group`.

---

### T12 — cleanup, knowledge-sync, journal (B6)

**Order matters — the evals (T5/T7/T9/T11) are the bank material's LAST USE and
have all run by now (design B6, owner 2026-08-19).**

1. **Delete** the 13 `*-workspace/` dirs under `/root/.claude/skills` and
   `others/dry-skill-workspace/`; the broken `supabase-postgres-best-practices`
   symlink; then confirm `ls /root/.claude/skills` is EMPTY.
2. **Delete the trigger-bank material:** `tooling/skills/trigger_bank/banks/` ·
   `runner.py` · `baseline/` (README + both JSONL) · `tooling/skills/trigger_bank/README.md` ·
   the `__init__.py` shims · `tests/tooling/skills/test_trigger_runner.py` ·
   `test_trigger_runner_ask.py` · `test_trigger_bank_data.py`.
   **KEEP** `tooling/skills/trigger_bank/retired.json` in place — C4 reads it
   there. Before deleting the README, rewrite `retired.json`'s `comment` field
   to carry the row shape and name its reader (Q3).
   Verify no other importer breaks:
   `grep -rn 'trigger_bank' --include='*.py' .` → only `tests/test_skill_descriptions.py`.
3. **Wording updates** (design §5a):
   - `.claude/skills/harden-skill/skills.md:6,88,110` + `SKILL.md:38` — the
     global-skills routing class is extinct.
   - `docs/system/tooling/selfheal.md` — the home-lane opening ("The 27 global
     skills under `~/.claude/skills`…") becomes historical wording; ALSO
     correct the section that still documents the planted decoy and the judge
     canary as live (both retired 2026-08-17, `selfheal.md` §Circuit breaker).
   - Correct D11 where this design supersedes it.
   These are the phase's **knowledge-sync gate** deliverable
   (`process.md` §Knowledge-sync): the artifact is a technical system spec, so
   the template is `harden-skill`'s `spec-template.md` — Read it in full and
   run its self-review gate before editing `docs/system/tooling/selfheal.md`.
4. **Journal (selfheal rows, not edits):**
   - the home-lane engine (`home_estate.py` · `repair_queue.py` · `worktrees.py` ·
     `home_files.py` · `migrate_passports.py`) is a DEAD candidate once two
     Saturdays prove its queue empty (design B6);
   - `seed_estate.py`'s dead home-skill name lists (Q12);
   - `artifacts.has_probe_bank` still has no writer (repair 1213) and the four
     banks it would have described are now deleted;
   - the PRE-EXISTING part-shape violations the T2 guards found on 2026-08-19,
     before any move: `dev-plan/self-verify-items.md` and
     `harden-skill/{brain-template,rules,self-check,skills}.md` are over 100
     lines with no Contents list, and `harden-skill` + `dry` carry ~20
     part→part links. Inherited RED — proven pre-existing at Plan, journalled
     here, NOT fixed by this phase (the guards are scoped to the four new
     groups for exactly this reason);
   - anything noticed while packing (N3), one row per finding.
5. **Sweep:** `uv run python -m tooling.selfheal.seed_estate` twice across the
   phase's end so `sweep_vanished`'s two-strike rule retires what really left.

**DoD**
- `ls /root/.claude/skills` prints nothing.
- `uv run pytest tests/` green; `uv run mypy tests/ | grep -c '^tests/.*: error:'` ≤ 24.
- `grep -rn '~/\.claude/skills\|/root/\.claude/skills' --exclude-dir=.git --exclude-dir=others .`
  returns ONLY: `.claude/settings.local.json:12-13` (owner's button, untouched
  by design), the home-lane engine + its tests (synthetic rows), and historical
  design/hand-off docs.
**Commit B6:** `chore(selfheal-f7b): empty the home estate, retire the trigger bank, sync the spec`

---

## 6. The move map — every source file, every target part

Slugs: `writing-python` — async · errors · patterns · idioms · layers · perf ·
testing · logging · test-quality · try-except · pre-mortem.
`building-telegram-bots` — bot (telegram-features) · miniapp (telegram-webapp) ·
mock-server. `building-webapps` — ios · js-perf · forms · js
(vanilla-js-modern) · architecture · styles · webapp-testing.
`running-infra` — docker-net · docker · postgres · redis · fastapi.

**1:1 rows (73 files) are derived, not listed:** target =
`<slug>-<source stem with any word already in the slug removed>.md`; a
`SKILL.md` targets the bare `<slug>.md`. Worked examples:
`postgres-patterns/references/queries.md` → `postgres-queries.md` ·
`error-handling-patterns/references/async-errors.md` → `errors-async.md` ·
`python-testing-strategies/references/testing-pyramid.md` → `testing-pyramid.md` ·
`webapp-testing/references/testing-checklist.md` → `webapp-testing-checklist.md`.
Regenerate the full list with the script in `others/f7b/mapping.py` (T1 copies
it from this plan's §6 rule) and paste it into the commit message.

**CUT rows (63 files) — enumerated below.** Line ranges are 1-indexed against
the CURRENT source file; every part takes CONSECUTIVE H2 sections, in source
order. "hdr" = the file's H1 + intro lines above its first H2, which always
ride the FIRST part.

### writing-python

| Source (lines) | Part | Sections it takes (line range) |
|---|---|---|
| `async-python-patterns/SKILL.md` (395) | `async.md` | hdr + Overview…Never Block the Event Loop (1-180) |
| | `async-task-lifecycle.md` | Task Lifecycle…References (181-395) |
| `error-handling-patterns/references/async-errors.md` (285) | `errors-async.md` | hdr + TOC + ExceptionGroup + TaskGroup Error Handling (1-123) |
| | `errors-async-tasks.md` | CancelledError…Background Task Error Handling (124-285) |
| `…/exception-hierarchy.md` (251) | `errors-exception-hierarchy.md` | hdr + TOC + Design Principles + Base Hierarchy Template (1-118) |
| | `errors-domain-and-messages.md` | Domain Error Examples + Handler Error Matrix + Error Messages (119-251) |
| `…/retry-and-resilience.md` (255) | `errors-retry.md` | hdr + TOC + stamina Retry Patterns + Choosing What to Retry (1-127) |
| | `errors-resilience.md` | Circuit Breaker + Graceful Degradation + Testing Retry Logic (128-255) |
| `python-design-patterns/SKILL.md` (469) | `patterns.md` | hdr + Overview + typing features + GoF 1-5 (1-222) |
| | `patterns-composition.md` | GoF 6 Chain + Facade + Builder + Adapter + Singleton (223-399) |
| | `patterns-modern-python.md` | Actor Model + t-strings + Decision Framework + Unnecessary GoF + Detailed References (400-469) |
| `python-idioms/SKILL.md` (342) | `idioms.md` | hdr + §1 Truthiness…§7 Default values (1-219) |
| | `idioms-strings-loops-context.md` | §8 String idioms…References (220-342) |
| `…/modern-python.md` (279) | `idioms-python-313.md` | hdr + Python 3.13 (1-103) |
| | `idioms-python-314.md` | Python 3.14 + Quick reference table (104-279) |
| `python-layered-architecture/SKILL.md` (310) | `layers.md` | hdr + Architecture Selection + Layered + Clean + Hexagonal (1-205) |
| | `layers-ddd-and-boundaries.md` | DDD + Protocols as Architecture Boundaries + Where Validation Lives + Detailed References (206-310) |
| `…/ddd-patterns.md` (276) | `layers-ddd-patterns.md` | hdr + Strategic vs Tactical…Aggregates (1-148) |
| | `layers-ddd-events-and-cqrs.md` | Domain Events…Common Pitfalls (149-276) |
| `python-performance/SKILL.md` (255) | `perf.md` | hdr + Overview…Top Anti-Patterns (1-160) |
| | `perf-reference-tables.md` | Record Type Comparison…Detailed References (161-255) |
| `python-testing-strategies/SKILL.md` (357) | `testing.md` | hdr + Overview…Async Fixtures (1-198) |
| | `testing-stack-and-conventions.md` | Mocking Async Code…Common Mistakes (199-357) |
| `…/testing-pyramid.md` (440) | `testing-pyramid.md` | hdr + 1 Unit: Services + 2 Unit: Workers (1-149) |
| | `testing-integration.md` | 3 Integration: Handlers + 4 Integration: Repositories (150-320) |
| | `testing-e2e.md` | 5 E2E: Scenarios + MockTelegramBot Architecture (321-440) |
| `structured-logging/SKILL.md` (260) | `logging.md` | hdr + Quick Setup…Custom Processors (1-180) |
| | `logging-stdlib-and-testing.md` | stdlib Bridge…Common Mistakes (181-260) |
| `test-quality/references/examples.md` (252) | `test-quality-examples.md` | hdr + §1 Strategies file…§4 Mutmut Configuration (1-144) |
| | `test-quality-survived-mutants.md` | §5 Analyzing a Survived Mutant (145-252) |
| `try-except/SKILL.md` (349) → command | `try-except-checklist.md` | Analysis Checklist (54-208) |
| | `try-except-patterns.md` | Common Patterns to Flag (210-309) |
| `pre-mortem/SKILL.md` (293) → command | `pre-mortem-fragility-catalogue.md` | Fragility Catalogue (55-162) |

### building-telegram-bots

| Source (lines) | Part | Sections (line range) |
|---|---|---|
| `telegram-features/SKILL.md` (480) | `bot.md` | hdr + When this skill applies + How the skill is organized + Quick decision trees + middleware vs filter hierarchy (1-166) |
| | `bot-error-matrix-and-limits.md` | The error handling matrix + Rate limits (quick reference) (167-250) |
| | `bot-core-patterns.md` | Core code patterns (251-454) |
| | `bot-donts.md` | Do NOT + Installed aiogram version + Further reading order (455-480) |
| `…/aiogram-architecture.md` (432) | `bot-aiogram-architecture.md` | hdr + Installed version check…Exact execution order (1-151) |
| | `bot-aiogram-integrations.md` | Raw API call…Long polling (152-322) |
| | `bot-aiogram-application-patterns.md` | Common application patterns + Source file references (323-432) |
| `…/error-handling.md` (322) | `bot-error-handling.md` | hdr + exception tree…429 TelegramRetryAfter (1-176) |
| | `bot-retry-and-recovery.md` | 5xx…Common gotchas cross-reference (177-322) |
| `…/filters-fsm.md` (383) | `bot-filters.md` | hdr + Filter imports…ExceptionTypeFilter (1-156) |
| | `bot-fsm.md` | FSM: states…Common gotchas (157-383) |
| `…/messages.md` (293) | `bot-messages.md` | hdr + Edit…Message Effects (1-208) |
| | `bot-message-formatting.md` | Media Groups…Length limits (209-293) |
| `…/mini-apps.md` (275) | `bot-mini-apps.md` | hdr + Two entry points…initData HMAC validation (1-176) |
| | `bot-mini-app-links.md` | Direct-link Mini Apps…Version requirements (177-275) |
| `…/stars-payments.md` (253) | `bot-stars-payments.md` | hdr + sendInvoice…Star transactions history (1-157) |
| | `bot-stars-gifts-and-broadcast.md` | Gift Premium…Version requirements (158-253) |
| `…/throttling.md` (253) | `bot-throttling.md` | hdr + §1 Duplicate-click dedup + §2 Broadcast rate limiting (1-111) |
| | `bot-retry-middleware.md` | §3 Centralized retry…Summary (112-253) |
| `…/webhooks.md` (275) | `bot-webhooks.md` | hdr + setWebhook + FastAPI + aiohttp (1-148) |
| | `bot-webhook-operations.md` | Timeout behavior…Common errors (149-275) |
| `telegram-webapp/SKILL.md` (346) | `miniapp.md` | hdr + Lifecycle…Popups (1-211) |
| | `miniapp-theme-and-viewport.md` | Theme integration…Detailed references (212-346) |
| `…/api-reference.md` (530) | `miniapp-api-reference.md` | hdr + TOC + WebApp Properties + WebApp Methods (1-154) |
| | `miniapp-api-components.md` | BottomButton…LocationManager (155-368) |
| | `miniapp-api-events-and-types.md` | Events + Data Types (369-530) |
| `…/auth-validation.md` (281) | `miniapp-auth-validation.md` | hdr + TOC + HMAC + Ed25519 + auth_date + Python Implementation (1-195) |
| | `miniapp-auth-fastapi.md` | FastAPI Integration (196-281) |
| `…/platform-gotchas.md` (512) | `miniapp-platform-gotchas.md` | hdr + TOC + iOS + Android + Desktop (1-165) |
| | `miniapp-sdk-pitfalls.md` | SDK Lifecycle Mistakes + MainButton Pitfalls + sendData Limitations (166-288) |
| | `miniapp-storage-and-events.md` | CloudStorage vs localStorage…Debugging Setup (289-397) |
| | `miniapp-version-history.md` | Version History (398-512) |

### building-webapps

| Source (lines) | Part | Sections (line range) |
|---|---|---|
| `ios-telegram-style/references/components.md` (891) | `ios-components-tables.md` | hdr + TOC + §1 Grouped Table (1-62) |
| | `ios-components-cell-row.md` | §2 Cell Row (63-238) |
| | `ios-components-inputs.md` | §3 Text Input Row + §4 Toggle Switch (239-385) |
| | `ios-components-buttons-and-headers.md` | §5 Action Buttons + §6 Section Header & Footer + §7 Toast (386-546) |
| | `ios-components-search.md` | §8 Search Bar (547-662) |
| | `ios-components-states.md` | §9 Loading Skeleton + §10 Empty State + §11 Validation Error + §12 Badge (663-891) |
| `…/css-tokens.md` (297) | `ios-css-tokens.md` | hdr + Base Setup + Typography Classes (1-184) |
| | `ios-css-page-and-dark-mode.md` | Base Page Setup + Dark Mode Tweaks + Desktop Adaptation (185-297) |
| `…/gestures.md` (498) | `ios-bottom-sheet.md` | hdr + Bottom Sheet (1-219) |
| | `ios-swipe-and-press.md` | Swipe-to-Delete + Active/Pressed States (220-374) |
| | `ios-pull-to-refresh.md` | Pull-to-Refresh + Haptic Feedback Quick Reference + Scroll Behavior (375-498) |
| `…/navigation.md` (526) | `ios-navigation.md` | hdr + Screen Stack Concept + CSS for Push/Pop Animation (1-104) |
| | `ios-screen-stack.md` | Screen Stack JS (105-251) |
| | `ios-drill-down-picker.md` | Drill-Down Picker (252-347) |
| | `ios-navigation-bar-and-back.md` | Navigation Bar + Edge Swipe Back + Integration with Telegram BackButton (348-526) |
| `js-performance/SKILL.md` (280) | `js-perf.md` | hdr + Layout thrashing…Animate only composite properties (1-173) |
| | `js-perf-scheduling.md` | Passive scroll listeners…Detailed references (174-280) |
| `…/list-optimization.md` (307) | `js-perf-list-optimization.md` | hdr + TOC + When Needed + Virtual Scroll + CSS Containment (1-137) |
| | `js-perf-scroll-and-images.md` | content-visibility + Scroll Handlers + Image Optimization (138-307) |
| `mobile-form-ux/SKILL.md` (303) | `forms.md` | hdr + right keyboard…Native `<select>` (1-142) |
| | `forms-validation-and-submit.md` | Validation…Detailed references (143-303) |
| `…/keyboard-scroll.md` (301) | `forms-keyboard.md` | hdr + TOC + iOS Keyboard Covering Inputs + Keyboard Detection (1-147) |
| | `forms-focus-and-scroll.md` | Focus Management + Scroll Behavior + Preventing Body Scroll (148-301) |
| `…/validation-patterns.md` (296) | `forms-validation-api.md` | hdr + TOC + Constraint Validation API + CSS Pseudo-Classes (1-130) |
| | `forms-validation-display.md` | Validation Timing + Error Display Patterns + Custom Business Rules (131-296) |
| `vanilla-js-modern/SKILL.md` (401) | `js.md` | hdr + Platform Baseline + CRITICAL (1-139) |
| | `js-high.md` → **rename** `js-core-apis.md` | HIGH (140-293) |
| | `js-optional-apis.md` | MEDIUM + Anti-Patterns Table + Decision Framework (294-401) |
| `…/async-and-fetch.md` (334) | `js-async-and-fetch.md` | hdr + TOC + Fetch with Timeout + AbortController (1-140) |
| | `js-retry-and-polling.md` | Retry + Promise Patterns + Async Form Submission + Polling Pattern (141-334) |
| `…/memory-management.md` (267) | `js-memory-management.md` | hdr + The Five Leak Categories (1-103) |
| | `js-cleanup-pattern.md` | Complete Cleanup Pattern + WeakRef + Detection in Telegram WebView (104-267) |
| `…/telegram-webview-constraints.md` (359) | `js-telegram-webview-constraints.md` | hdr + Initialization + CSS Theme Variables + Viewport and Scroll Issues (1-160) |
| | `js-telegram-webview-apis.md` | Data Transmission…Version Checking (161-359) |
| `webapp-architecture/references/component-pattern.md` (266) | `architecture-component-pattern.md` | hdr + The Contract + Basic component (1-104) |
| | `architecture-screen-components.md` | Screen component + Key principles + Select component example (105-266) |
| `webapp-styles/SKILL.md` (257) | `styles.md` | hdr + Design token architecture…iOS keyboard (1-186) |
| | `styles-typography-and-effects.md` | Font stack…Anti-patterns (187-257) |
| `…/component-patterns.md` (583) | `styles-component-patterns.md` | hdr + TOC + App skeleton + Card/Section + Form input (1-213) |
| | `styles-buttons-and-bars.md` | Button + Bottom bar + Bottom sheet/Modal (214-395) |
| | `styles-lists-and-tokens.md` | List/Cell…Spacing and sizing tokens (396-583) |
| `…/webview-gotchas.md` (354) | `styles-webview-gotchas.md` | hdr + TOC + iOS keyboard + Scroll-to-close + position: fixed (1-163) |
| | `styles-webview-viewport.md` | env(safe-area-inset-*)…requestFullscreen blocked (164-354) |

**Anchor warning for `styles-component-patterns.md` and
`styles-webview-gotchas.md`:** their headings carry explicit `{#anchor}` ids and
other files may link to them. After the cut, run
`grep -rn '#app-skeleton\|#ios-keyboard\|#bottom-sheet' .claude/ webapp/` and
repoint every hit; C3 checks anchors and will red on a stale one.

### running-infra

| Source (lines) | Part | Sections (line range) |
|---|---|---|
| `docker-networking-images/references/container-images.md` (1749) | `docker-net-images-postgres-redis-mysql.md` | hdr + Databases → PostgreSQL, Redis, MySQL (1-162) |
| | `docker-net-images-mongodb-clickhouse.md` | MongoDB, ClickHouse (163-269) |
| | `docker-net-images-brokers.md` | Message Brokers (270-431) |
| | `docker-net-images-nginx-caddy.md` | Reverse Proxies → Nginx, Caddy (432-556) |
| | `docker-net-images-traefik-haproxy.md` | Traefik, HAProxy (557-687) |
| | `docker-net-images-prometheus-grafana.md` | Monitoring → Prometheus, Grafana, Alertmanager (688-856) |
| | `docker-net-images-exporters.md` | Node Exporter, cAdvisor, Complete Monitoring Stack (857-1003) |
| | `docker-net-images-loki-fluentbit.md` | Logging → Loki, Fluent Bit (1004-1152) |
| | `docker-net-images-fluentd-elastic.md` | Fluentd, Elasticsearch + Kibana (1153-1263) |
| | `docker-net-images-caches-and-cicd.md` | Caches + CI/CD Tools (1264-1542) → **still 279, split at CI/CD (1386)**: `docker-net-images-caches.md` (1264-1385) + `docker-net-images-cicd.md` (1386-1542) |
| | `docker-net-images-storage-mail-utilities.md` | S3-Compatible Storage + Development Email + Utility Images + Image Selection Cheat Sheet (1543-1749) |
| `…/networking.md` (495) | `docker-net-networking.md` | hdr + Network Drivers Overview + Bridge Networks + Network Isolation (1-167) |
| | `docker-net-ports-and-host.md` | Port Mapping + Host Networking + Macvlan & IPvlan (168-348) |
| | `docker-net-troubleshooting.md` | Network Troubleshooting + Compose Network Configuration Reference (349-495) |
| `docker-patterns/SKILL.md` (259) | `docker.md` | hdr + CRITICAL + HIGH (1-165) |
| | `docker-medium.md` → **rename** `docker-operations.md` | MEDIUM + Detailed References (166-259) |
| `…/compose.md` (704) | `docker-compose.md` | hdr + §1 File Naming + §2 Service Definitions + §3 depends_on + §4 Healthchecks (1-169) |
| | `docker-compose-environment.md` | §5 Environment Variables + §6 Resource Limits + §7 Logging Configuration (170-334) |
| | `docker-compose-composition.md` | §8 Profiles + §9 Extensions + §10 Secrets + §11 Override Files (335-517) |
| | `docker-compose-operations.md` | §12 Watch Mode…§15 Quick Reference Commands (518-704) |
| `…/dockerfile.md` (605) | `docker-dockerfile.md` | hdr + §1 Multi-stage + §2 Base image + §3 Layer caching (1-139) |
| | `docker-buildkit.md` | §4 BuildKit + §5 Reducing image size + §6 Non-root user (140-282) |
| | `docker-entrypoint-and-copy.md` | §7 ENTRYPOINT vs CMD + §8 HEALTHCHECK + §9 COPY + §10 Labels (283-433) |
| | `docker-dockerignore-and-scanning.md` | §11 .dockerignore + §12 Security scanning + §13 Complete production Dockerfile (434-605) |
| `…/lifecycle.md` (501) | `docker-lifecycle.md` | hdr + §1 Restart Policies + §2 Graceful Shutdown + §3 PID 1 + §4 States and Exit Codes (1-143) |
| | `docker-updates-and-limits.md` | §5 Update Strategies + §6 OOM + §7 Security Hardening + §8 Resource Constraints (144-317) |
| | `docker-systemd-and-cleanup.md` | §9 systemd + §10 Cleanup + §11 Compose Up/Down + Quick Reference (318-501) |
| `…/logging.md` (415) | `docker-logging.md` | hdr + §1 Logging Drivers + §2 Log Rotation + §3 docker logs + §4 12-Factor (1-115) |
| | `docker-log-stacks.md` | §5 Centralized Logging Stacks + §6 Container Health Monitoring + §7 Resource Monitoring (116-270) |
| | `docker-debugging-and-alerts.md` | §8 Debugging + §9 Daemon Logging + §10 Alert Patterns (271-415) |
| `…/python.md` (409) | `docker-python.md` | hdr + §1 Package Managers…§6 Multi-Stage Build (1-126) |
| | `docker-python-serving.md` | §7 Dev vs Prod…§11 Testing in Docker (127-234) |
| | `docker-python-advanced.md` | §12 C Extensions…§17 Security (235-409) |
| `…/volumes.md` (422) | `docker-volumes.md` | hdr + §1 Container Filesystem…§5 Read-Only Volumes (1-123) |
| | `docker-volume-permissions-and-persistence.md` | §6 Permissions + §7 Data Persistence (124-266) |
| | `docker-volume-backup-and-dev.md` | §8 Backup Strategies + §9 Cross-Platform + §10 Development Patterns (267-422) |
| `postgres-patterns/references/asyncpg-api.md` (390) | `postgres-asyncpg-api.md` | hdr + Pool Creation + CRUD Operations (1-163) |
| | `postgres-transactions-and-types.md` | Transactions + Bulk Operations + Type Mapping (164-262) |
| | `postgres-asyncpg-errors-and-di.md` | Error Handling + Dishka DI + Prepared Statements + Pool Anti-Patterns (263-390) |
| `…/queries.md` (299) | `postgres-queries.md` | hdr + N+1 + Keyset Pagination + UPSERT + Batch Inserts (1-161) |
| | `postgres-query-composition.md` | Batch UPDATE + CTEs + Window Functions + SKIP LOCKED (162-299) |
| `…/reliability.md` (251) | `postgres-reliability.md` | hdr + Backups + Monitoring Queries (1-161) |
| | `postgres-vacuum-migrations-replication.md` | Vacuum Tuning + Migrations + Replication Basics (162-251) |
| `redis-patterns/SKILL.md` (367) | `redis.md` | hdr + CRITICAL + HIGH (1-233) |
| | `redis-operations.md` | MEDIUM + Common Gotchas + Reference Files (234-367) |
| `…/docker.md` (261) | `redis-docker.md` | hdr + Production Compose + Configuration Explained + Application Connection (1-135) |
| | `redis-docker-operations.md` | Backup Strategy + Monitoring + Security + Troubleshooting (136-261) |
| `…/error-handling.md` (272) | `redis-error-handling.md` | hdr + Exception Hierarchy + Retryable vs Non-Retryable + Retry Patterns (1-113) |
| | `redis-degradation.md` | Pipeline Error Handling + Graceful Degradation + Circuit Breaker + Pool Exhaustion (114-272) |
| `…/lua-scripting.md` (886) | `redis-lua-scripting.md` | hdr + When to Use…§1 Atomic Read-Modify-Write (1-124) |
| | `redis-lua-rate-limiting.md` | §2 Rate Limiting (125-299) |
| | `redis-lua-operations.md` | §3 Conditional Operations + §4 Bulk Operations (300-463) |
| | `redis-lua-python-integration.md` | §5 redis-py Integration + §6 Performance Characteristics (464-617) |
| | `redis-lua-debugging.md` | §7 Debugging (618-740) |
| | `redis-lua-mistakes.md` | §8 Common Mistakes + Available Lua Libraries + Quick Reference (741-886) |
| `…/performance.md` (765) | `redis-performance.md` | hdr + §1 Lua Scripting Performance (1-135) |
| | `redis-batch-and-pooling.md` | §2 MGET/MSET + §3 Connection Pool Sizing (136-304) |
| | `redis-slowlog-and-memory.md` | §4 SLOWLOG + §5 Memory Fragmentation (305-506) |
| | `redis-pipelining-and-hot-keys.md` | §6 Pipeline Optimization + §7 Hot Key Detection (507-695) |
| | `redis-serialization.md` | §8 Serialization Performance (696-765) |
| `…/testing.md` (255) | `redis-testing.md` | hdr + fakeredis + Testing TTL + Testing Pipelines + Testing Pub/Sub (1-153) |
| | `redis-testing-di-and-limits.md` | Dishka DI Test Override…Test Anti-Patterns (154-255) |
| `fastapi-patterns/SKILL.md` (254) | `fastapi.md` | hdr + Pattern 1…Pattern 5 (1-164) |
| | `fastapi-webhooks-and-factory.md` | Pattern 6 + Pattern 7 + Decision Framework + Detailed References (165-254) |

Two rows above carry an explicit rename instruction (`js-high.md` →
`js-core-apis.md`, `docker-medium.md` → `docker-operations.md`): the source
sections are named CRITICAL/HIGH/MEDIUM, which are exactly the status words N6
forbids in a filename.

---

## 7. The four group descriptions (drafts — measure, then commit)

Each is ONE physical line (C9), ≤1,024 chars (C5), third person, key use case
first, and contains every retired name of its group (C4). Measure with
`python3 -c "import re,sys;print(len(re.search(r'^description: (.+)$',open(sys.argv[1]).read(),re.M).group(1)))" <file>`.

**writing-python** — "Python backend craft for this monorepo, split into
parts. Use when writing or reviewing Python: asyncio TaskGroup, cancellation,
timeouts and blocking calls (async-python-patterns); exception hierarchies,
raise-from, stamina retry, ExceptionGroup and except* (error-handling-patterns);
Strategy, State, Observer, Factory, Protocol and SOLID (python-design-patterns);
truthiness, walrus, EAFP, comprehensions and anti-patterns (python-idioms);
layers, Clean, Hexagonal, DDD, repositories and where business logic goes
(python-layered-architecture); data-structure choice, hot paths, caching and
orjson (python-performance); pytest-asyncio, fixtures, mocking async and the
testing pyramid (python-testing-strategies); structlog processors, context
propagation and testing logs (structured-logging); Hypothesis property tests and
mutmut mutation testing (test-quality)."

**building-telegram-bots** — "Telegram bot development: Bot API and aiogram 3,
the Mini App SDK, and this repo's mock Telegram server, split into parts. Use
when writing handlers, middleware, filters, FSM, keyboards, forum topics,
webhooks, callback queries, deep links, Stars payments, paid media, reactions,
business mode, text streaming or rate limiting (telegram-features); when writing
Mini App front-end code against window.Telegram.WebApp — MainButton, BackButton,
CloudStorage, HapticFeedback, viewport and initData HMAC validation
(telegram-webapp); and when writing handler tests with MockTelegramBot,
FakeTelegramServer, UpdateBuilder or ChatState (mock-telegram-server). Also for
debugging 'message is not modified', TelegramRetryAfter 429 flood limits,
TelegramConflictError double polling and callback_data 64-byte limits."

**building-webapps** — "Vanilla-JS Telegram Mini App front-end, split into
parts. Use when writing or reviewing webapp/ code: native iOS Settings look —
grouped tables, cells, drill-down pickers, bottom sheets, toggles and toasts
(ios-telegram-style); layout thrashing, event delegation, DocumentFragment,
virtual scroll and WebView memory leaks (js-performance); inputmode keyboards,
touch targets, the Constraint Validation API and the iOS keyboard covering
inputs (mobile-form-ux); modern ESM, fetch, AbortController, WeakRef and WebView
constraints (vanilla-js-modern); folder structure, state store, API layer,
component lifecycle and hash routing (webapp-architecture); design tokens,
safe-area insets, 100vh, theme variables and WebView CSS gotchas
(webapp-styles); and DevTools setup plus the manual test checklist
(webapp-testing)."

**running-infra** — "Running backend services in this monorepo: Docker,
Postgres, Redis and FastAPI, split into parts. Use when writing Dockerfiles,
compose.yaml, container lifecycle, volumes, log rotation and resource limits
(docker-patterns); choosing a network driver or a ready-made image for postgres,
redis, nginx, caddy, traefik, prometheus, grafana, loki or minio
(docker-networking-images); writing repositories, SQL, migrations, indexes,
JSONB, transactions, asyncpg pools or database tests (postgres-patterns); Redis
data structures, caching, TTL, streams, pub/sub, Lua scripting, fakeredis tests
and redis-py error handling (redis-patterns); and FastAPI routes, Dishka DI,
response_model, request validation and webhook endpoints (fastapi-patterns)."

Each `retired.json` trigger must be a substring of its group's line above —
pick triggers FROM these words, never invent a phrase and hope.

---

## 8. Spec-coverage map

| Design requirement | Task(s) |
|---|---|
| §2.1 250-line cap | C1 + every task's DoD |
| §2.2 everything moves into the repo, `~/.claude/skills` empties | T3, T4, T6, T8, T10, T12 |
| §2.3 gerund group names | T5, T7, T9, T11 (the four `SKILL.md` files) |
| §2.4 the `dev/` group is CUT | not built — no task, by design |
| §2.5 doing-skills → commands, telling-skills → parts | T3 (`tighten-types`), T4 (`try-except`, `pre-mortem` — Q1), T4/T5 (`test-quality`) |
| §2.6 verbatim + pointer conversion | N3, N4, N8; enforced per commit by `/prove-pure-move` |
| §3 target tree + membership | §6 move map |
| §4 `test-quality` split, both files, riding B2 | T4 (parts) + T4 repoint of `.claude/commands/test-quality.md:12,15` |
| §5 B1 tools move + callers | T3 (+ Q7's fifth site) |
| §5 B2-B5 index / parts / pointer conversion / verbatim / delete original / repoints / registry | T4-T11 |
| §5 B6 cleanup | T12 |
| §5a relocation map, every site | T3 (audit.md, dev-*), T4 (e2e.md, perf.md, test-quality.md), T8 (webapp rules, webapp-audit), T10 (db-audit.md), T12 (harden-skill, selfheal.md) |
| §6 vendor rules (one level, TOC, descriptions, listing cap, skill-creator) | C5-C8, T2 guards, §7 descriptions, T5/T7/T9/T11 evals |
| §5 B1-B2 repoints keep the split tools' halves reachable | N12 + C11's guard |
| §6a grill mitigations 1-8 | 1→Q8 evals; 2→N7 same-commit repoints; 3→T3+Q7; 4→T4 (`test-quality-examples` split); 5→N5 clocks; 6→T5 index rule (routing only); 7→N8 enumerated conversions; 8→already fixed in the design |
| §9 DoD 1 | §6 map + C1/C2/C7/C8 |
| §9 DoD 2 | every task's DoD + N8 |
| §9 DoD 3 (forward evals; no re-run) | T5/T7/T9/T11 + Q5 + Q8 |
| §9 DoD 4 | T12 |
| §9 DoD 5 | Q6 + N5 + T1 step 3 (the pre-move dump to spot-check against) |
| §9 DoD 6 (two Saturdays) | out of this phase's hands — recorded in the hand-off as the real verifier |

No orphan requirement; no orphan task.

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — the six commits, §6's move map, §8's coverage map and the design's §5/§5a name the same files; every CUT row's ranges are contiguous and cover its source end-to-end.
- [x] COMPLETENESS: PASS — all 136 source files are accounted for (73 by the 1:1 rule, 63 by the CUT tables); all 27 home skills have a fate (23 grouped + 3 commands + test-quality split).
- [x] ZERO-CONTEXT: PASS — every task names exact paths, exact commands, exact expected output; the two ambiguities an executor would hit (over-cap commands, empty `retired.json`) are closed in §3.
- [x] NO-PLACEHOLDERS: PASS — no "TBD"/"etc."; the only derived-not-listed set is the 73 1:1 names, and §6 gives the rule plus four worked examples.
- [x] TDD: PASS — T2 writes both guards with RED fixtures before any part lands, and the block was EXTRACTED FROM THIS PLAN AND RUN at Plan (7 passed, ruff clean, mypy clean); every group task re-runs the full suite before its commit.
- [x] TYPING: PASS — the one new Python file uses `pathlib.Path`, `tuple[...]`, `list[str]`, no `Any`, no bare generics; helpers are module-private pure functions.
- [x] OBSERVABILITY: PASS — the scripts this phase runs already emit `estate_parts_registered` and `passport_migration_repointed`; each task's DoD reads a `psql` count as its own observation. No new runtime path exists to instrument.
- [x] ERROR-SURFACING: PASS — `migrate_passports` fails LOUDLY (`UnknownArtifact`, `ConflictingClaim`, `ValueError` on empty `new_paths`) and the plan orders seeder-before-migration so the loud failure cannot be provoked by ordering; `run_eval`'s silent-false failure mode is named in Q8 with its re-run rule.
- [x] GROUND-TRUTH: PASS — §4's ledger; every vendor number re-fetched 2026-08-19 (1,024 · 1,536 · 5,000/25,000 · TOC>100 · one level · ≥3 evals · skill-beats-command precedence); `run_eval.py` PROBED in the consumer's shape from `/root/clinic-bot`; every estate measurement re-derived this session, not copied from the design.
- [x] CROSS-REFS: PASS — every rule/guard cited by file and symbol (`test_skill_size_drift.py::test_skill_and_command_files_within_house_cap`, `test_skill_descriptions.py::_DESCRIPTION`, `checker.wants_passport_audit`, `seed_estate._part_seeds`, `migrate_passports._claims`); each was opened and read this session.
- [x] RED-FIXTURES: PASS — T2's four `tmp_path` fixtures exist precisely because all three live assertions are VACUOUS until B2 creates the first group, and step 3 requires proving one goes red by inversion. Running the guards UNSCOPED at Plan turned them red on 5 existing parts with no Contents list and ~20 pre-existing part→part links in `harden-skill`/`dry` — inherited RED, which is why the live assertions are scoped to the four new groups and the pre-existing violations are journalled in T12.
- [x] PATH-PIN: PASS — `docs/development/plans/2026-08-18-selfheal-f7b-skills-move-plan.md`, the slug the hand-off's NEXT names; the design and hand-off share the `selfheal-f7b-skills-move` slug.
- [x] BLAST-GREP: PASS — the relocation grep was RE-RUN this session (77 lines / 33 files vs the design's 74/32; the delta is the design doc and hand-off themselves). Every hit has a fate in §5/§8, and Q7 adds the one site the design missed (`dev-plan/SKILL.md:44`).
- [x] REUSE-CATALOG: PASS — catalog checked: `dry/SKILL.md` read in full; `cards-*.md` shards SKIPPED under §4's zone-scope carve-out (zone is `.claude/**` + `tooling/skills` + `tests`, outside `SCAN_ROOTS = ('apps','libs')`); probe output recorded verbatim: `families in your area: 0 (repo total: 22)`. Symbol shards not grepped — this phase authors no runtime symbol; the only new symbols are two test functions and three module-private helpers.
- [x] LINT-FORECAST: PASS — MEASURED, not forecast: 162 lines, max column 88, `ruff check --select F,E,W,I,UP,B,C4,SIM,RET,PTH,TC,ANN` returns "All checks passed!" and `mypy` returns Success. Three findings were fixed at Plan rather than left for Execute: an unused `_REPO_ROOT` import (F401), an 89-column regex line (E501) and an annotation-only `pathlib` import outside `TYPE_CHECKING` (TC003).
- [x] MIGRATIONS: N/A — no schema change; `ls tooling/selfheal/db/migrations/` shows 009 as the last file and this phase adds none, so `_MIGRATION_FILES` needs no bump.
- [x] SECURITY: N/A — no input handling, no SQL built from strings (every `psql` call in the plan is a fixed literal), no secret touched.
- [x] PERFORMANCE: N/A — no runtime path. The only cost budget is the eval's 96 `claude -p` sessions, sized and justified in Q8 against the shared rate limit.
- [x] ROLLBACK: PASS — six independently revertable commits (N7); the home originals survive at `~/.claude` commit `2101ccd` (verified reachable this session) until B6, and B6 itself is the last commit.
