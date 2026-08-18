# selfheal-ф7 — Skills merge: what the phase must actually do

Written 2026-08-18 from a working session with the owner. The parent design
(`2026-07-20-selfopt-bootstrap-design.md`, D11) states the TARGET; it names two
work items — the move and "zero broken links". Executing it revealed 26 more.
This file is the executable brief. Read it instead of D11 for the work; read
D11 for why the target tree looks the way it does.

Everything here was measured on the live estate on 2026-08-18. Where a number
appears, it came from a command, not an estimate.

**Reuse verdict: extend** — nothing here is a new component. Every work item
below is a widening of machinery that already exists and is already wired:
`seed_estate.enumerate_estate` (widen the glob past `*/SKILL.md`), the
`artifacts` table (its `owner_pinned` and `invalid_at` columns are present and
unused/newly used), `miner.mine_window` (already parses skill invocations, just
drops plugin-prefixed names), `tests/test_skill_size_drift.py` (already holds
the 250 cap, only its scope changes), and the `skill-creator` / `writing-skills`
plugins for authoring. The one genuinely new artifact is the trigger probe bank
(A4), and it is a data file for an existing runner, not a component. Ladder rung
1 — extend in place.

## The prize, stated correctly

The win is NOT the session-start description list. That list carries 77 entries
today (27 home skills + 10 repo skills + 40 from plugins) and will carry ~50
after the merge — plugins are not ours and do not shrink. D11's "~40 → ~10"
counted only our own and must be corrected.

The win is READING COST. A question about Postgres today opens
`postgres-patterns` whole: 2,756 lines. After the split it opens
`infra/postgres.md`: 250 lines. Eleven times less, on every use, forever.

Everything below serves that number.

## Owner decisions — settled, do not reopen

- **250-line cap stays.** Parts multiply instead: `infra` becomes ~50 parts,
  not the 5 D11 implies. The cap is what buys the reading-cost win.
- **All skills move into this repo** (`.claude/skills`). `~/.claude/skills`
  empties. Other projects lose them; the owner works only here and accepts it.
- **`dev/` merges LAST**, on its own. Its names are what `process.md` and the
  commit gates call by name while the machine is executing this very phase.
- **Plugins: measure and report, never touch.** Disabling one is the owner's
  button — a plugin brings hooks, commands and MCP servers, not just skills.
- **Invocation count is a witness, not a judge.** The second witness is the
  owner's pin (below).

## The estate as it stands, 2026-08-18

| | |
|---|---|
| Home skills (`~/.claude/skills`) | 27 real + 13 empty `*-workspace` dirs to delete |
| Repo skills (`.claude/skills`) | 10 |
| Part files already on disk | 191, none registered |
| Lines to be merged | python 8,745 · telegram 8,022 · webapp 8,519 · infra 12,455 |
| Heads already over the 250 cap | telegram-features 480 · python-design-patterns 469 · vanilla-js-modern 401 · async-python-patterns 395 · redis-patterns 367 · python-testing-strategies 357 · telegram-webapp 346 · python-layered-architecture 310 · mobile-form-ux 303 |
| Restore point | `~/.claude` commit `2101ccd` (580 files force-added 2026-08-18) |

---

## New components/concepts

One new artifact and one new field-use. Everything else in this brief widens
code that already exists (see the reuse verdict above).

- **Trigger probe bank** (A4) — a data file: ~15 real questions paired with the
  skill that should answer each. Not a component; it feeds the existing probe
  runner and is the only way to prove a merge did not make knowledge
  undiscoverable.
- **`meta.missing_since` / part→head parent link** (B1–B3) — new *fields* on the
  existing `artifacts` table, alongside `invalid_at` and `owner_pinned`, which
  are already there.

Reuse-probe report (`tooling/dry/probe/reuse_probe.py "skills merge registry
parts index trigger probe bank"`), run 2026-08-18:

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  `AssistantTool` — a thin tool wrapper: name + description + JSON input
     · libs/llm/mcp/registry.py:202
  `StagingStore` — parks a validated but uncommitted action · registry.py:106
  showing 7 of 126 raw matches
== similar FEATURES ==
  `General board (system reference)` · docs/system/apps/lab/general-board.md
  `Logging Event Registry` · docs/system/apps/lab/logging-events.md
  showing 7 of 22 raw matches
== catalog cards ==
  card `libs.flows.topic_turns` → .claude/skills/dry/cards-libs-flows.md
== duplicate families in your area ==
  repo-wide duplicate families: 22 (all in apps/potential render + flows —
  none in the estate/registry surface this phase touches)
```

Read: nothing in the probe is a registry-of-instruction-files component. The
`AssistantTool` / `StagingStore` hits are the MCP tool registry — a different
registry, for runtime tools, with no overlap in storage, lifecycle or readers.
The duplicate families are all in the bot's render layer. No extraction moment
is triggered by this phase.

# A. Before any file moves

**A1. Cut first, move second.**
`tests/test_skill_size_drift.py` scans `.claude/skills` in the repo and says so
explicitly: "Plugin/global skills are NOT covered — outside the repo, not
ours." The move therefore switches that guard on over 38,000 unchecked lines in
one commit, and nine heads are already over the cap. Split each skill IN PLACE,
then move what already passes.

**A2. Inventory every reference before touching a name.**
Each skill name appears in 5–16 files — `.claude/rules/*`, hooks, tests, other
skills, `process.md`. Measured: `dev-design` 16, `async-python-patterns` 11,
`postgres-patterns` 11, `telegram-features` 9, `webapp-styles` 9. Build the
list first; a zero-broken-links guard that runs after the move only tells you
what you already broke.

**A3. Measure content overlap before merging.**
`try-except`, `error-handling-patterns` and `tighten-types` are one subject seen
three ways. Count the duplicated text mechanically. The answer decides what this
phase produces: real compression, or twelve folders relocated into one.

**A4. Build the trigger probe bank BEFORE, and record its baseline.**
Ten to twenty real questions, each with the skill that should answer it. Run it
now and keep the result. Without a baseline there is nothing to compare against
afterwards, and the phase's biggest risk — making knowledge undiscoverable — is
unmeasurable.

# B. Registry: it currently sees only the heads

**B1. Register every file, not just `SKILL.md`.**
`seed_estate.py` globs `.claude/skills/*/SKILL.md` and `skills/*/SKILL.md`. The
191 part files on disk today are invisible: no passport, no rot check, no report
line. After the split there will be 400+.

**B2. A passport per part** — what was verified, against which source, when.

**B3. A parent link, part → head.**
The registry is flat. Without it nothing can answer "what state is this skill in
as a whole", and retiring a skill leaves its parts orphaned.

**B4. A freshness clock per part.**
`infra/docker.md` rots when Docker ships; `infra/postgres.md` when Postgres
does. One date for the whole skill is a lie about both.

# C. Links

**C1. Meaningful, stable part names** — not ordinals. A rule that cites
`python/errors.md` must survive the next re-split.

**C2. Delete cross-links that become self-links.** `error-handling-patterns`
points at `try-except` and back; inside one merged `python/` those point at
themselves. They are removed, not repaired.

**C3. Repoint everything from A2, then lock it with a zero-broken-links guard.**

# D. Content

**D1. Merge twins, not neighbours.** Moving twelve folders into one folder
shortens the description list and leaves 8,745 lines of Python guidance exactly
as long as before. The merge is only worth doing if duplicates die in it.

**D2. The index is the phase's real deliverable.**
With ~50 parts under `infra`, the model must pick one from fifty names. Each
link in the index carries a one-line "open this when…". A list of bare filenames
returns the reading cost the split just bought — the model opens three parts
instead of one.

# E. Authoring and acceptance

**E1. Every skill through `skill-creator`** (installed at
`/root/.claude/plugins/cache/claude-plugins-official/skill-creator`) — it owns
structure and, more importantly, the `description`: the single line that decides
whether a session opens the skill at all.

**E2. Prose through `writing-skills`** (superpowers plugin) — the text has to
work, not to read well.

**E3. Re-run the A4 probe bank and compare to the baseline.** A merged skill
that no longer fires on its own question is a regression, however tidy it looks.

# F. Execution order and cleanup

**F1. One folder per run, fully repointed inside the same row.**
The machine works one deliverable per row, up to 12 rows a run, and has no
concept of a transaction across rows. A half-migrated estate has both old and
new names live at once.

**F2. `dev/` last** (owner decision above).

**F3. Decide the fate of the emptied home dirs** — delete immediately, or keep
a week as insurance until the moved copies have proven themselves.

**F4. Delete the home lane after — not before.**
`run_home_skill_repairs` and its snapshot/restore path exist only because home
skills are outside git (~300 lines). Once they live in the repo they take the
normal lane: worktree → commit → verifier → master. Remove the old lane only
after the first migrated skills have been repaired successfully through the
normal one; dead code that still runs is worse than dead code that is gone.

# G. Adjacent work agreed in the same session

Not strictly the merge, but the merge is the moment to do it.

**G1. Fix the usage counter — it measures the wrong event, twice over.**

`artifacts.invocations` is the number the machine would use to decide a skill is
dead. It is wrong in two independent ways, and both must be fixed before any
"unused" verdict is trustworthy.

*First: it counts invocations, not reads.* A process skill is invoked by name
(`Skill(dev-hand-off)`) and is counted. A KNOWLEDGE skill is never invoked — the
session-start listing tells the model to read `SKILL.md` if relevant, and it
reads the file. Those reads are invisible to the counter, so every knowledge
skill reads zero. Measured 2026-08-18, counter vs actual `Read` calls in session
records:

| skill | counter | real reads |
|---|---|---|
| `postgres-patterns` | 0 | 32 |
| `docker-patterns` | 0 | 34 |
| `telegram-features` | 0 | 27 |
| `python-idioms` | 0 | 22 |
| `async-python-patterns` | 1 | 16 |

A retirement decision on today's numbers would delete the most-used skills in
the estate. Count file reads (`Read` tool calls whose `file_path` resolves to a
registered artifact) alongside invocations.

*Second: plugin names never resolve.* All ten `package:*` rows read
`invocations = 0` while the session records hold real counts — superpowers 75,
claude-mem 4, pr-review-toolkit 3. The miner maps a name only if it resolves to
a registered artifact, and `superpowers:executing-plans` does not.

**This phase makes the fixed counter much sharper**, which is why the two belong
together. Today the number is per SKILL: "postgres-patterns was read 32 times"
says nothing about which of its 2,756 lines earned it. After B1 registers every
part, the number is per PART: `infra/postgres.md` 30 reads, `infra/redis.md` 2.
That is the first time the estate can answer "does this part pay for itself",
and it is the input every later prune depends on.

**G2. Start using `artifacts.owner_pinned`.**
The column exists and is used 0 times out of 382 rows. It is the answer to
"rarely used but critical": the owner pins `pre-mortem`, `db-audit`, `dry`,
`mock-sync`, `skill-creator`, and the machine never proposes touching them
again. Evidence this is needed: the checkup called `skill-creator` unused one
week before this phase, which depends on it entirely.

**G3. Wire the three signals a skill can raise.**
- *needs to exist* — `repeated_lookup` (miner, threshold 3 distinct sessions):
  code exists, findings all-time **zero**. Diagnose before building anything on
  it.
- *needs changing* — works; it produced the 89 repairs.
- *needs deleting* — `checkup_unused` counts (9 last run) and goes nowhere: no
  row, no report line.

**G4. Correct D11's description-list claim** to 77 → ~50, with the reason.

**G5. Registry version drift on plugins** — it records `claude-mem 13.12.4`
while `13.15.2` is installed.

# Out of scope

**Creating new skills from nothing.** Every repair starts from a RED — a
reproducible failure of something that exists. An unwritten skill has no RED, so
the repair spine cannot reach it. G3's first signal is the groundwork for a
later phase, not part of this one.

# Definition of done

1. Five merged skill folders in `.claude/skills`, every file ≤250 lines.
2. Every file registered with a passport and a parent link; no part invisible.
3. The A4 probe bank scores no worse than its pre-merge baseline.
4. Zero broken references, held by a guard.
5. `~/.claude/skills` empty (or scheduled for deletion per F3).
6. The home lane removed, its tests with it.
7. D11 corrected where this file contradicts it.
