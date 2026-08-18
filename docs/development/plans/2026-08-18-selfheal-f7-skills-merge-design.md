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
the 250 cap, only its scope changes), and the `skill-creator` plugin for
authoring (`writing-skills` is optional — rule 0.4). The one genuinely new artifact is the trigger probe bank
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
- **Folder names take the vendor's gerund form** (owner, 2026-08-18). D11's
  `python` / `webapp` / `infra` fall in the guide's own "avoid" list — "overly
  generic: `documents`, `data`, `files`" — and the name feeds selection, which
  is the entire point of the phase. Target: `writing-python`,
  `building-webapps`, `running-infra`, `building-telegram-bots`,
  `running-the-dev-cycle` (exact wording set at authoring time via
  `skill-creator`, which owns naming and description together).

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

# 0. Rules from the platform vendor — non-negotiable

Anthropic's own skill-authoring guide (fetched 2026-08-18) settles four things
this brief previously left to taste. Where it and D11 disagree, it wins.

**0.1 One level of references, always.** "Claude may partially read files when
they're referenced from other referenced files… might use `head -100` to preview
content rather than reading entire files, resulting in incomplete information."
So: head → part, and nothing deeper. A part must never link to another part.
This is what makes ~50 flat parts under `infra` correct rather than reckless.

**0.2 A table of contents in every file over 100 lines.** "This ensures Claude
can see the full scope of available information even when previewing with
partial reads." Our parts are capped at 250, so effectively every part carries
one.

**0.3 The 250-line cap is OURS, and it is stricter than theirs.** The vendor says
"keep SKILL.md body under 500 lines for optimal performance". The owner keeps
250 (2026-08-18). Record it as a house rule so no later session "corrects" it to
500 thinking it found a violation.

**0.4 `skill-creator` is required; `writing-skills` is not.** The vendor is
explicit: "Claude models understand the Skill format and structure natively. You
don't need special system prompts or a 'writing skills' skill." `skill-creator`
still earns its place — it owns structure and the `description` field. The
superpowers `writing-skills` guide is a house style preference, optional, and
must never be run in a way that can contradict `skill-creator`.

**0.5 Description rules, enforced per merged skill.** Third person ("Processes
Excel files", never "I can help you"), ≤1,024 characters, and it must state BOTH
what the skill does AND when to use it, with the trigger words a session would
actually use. "The description is critical for skill selection: Claude uses it to
choose the right Skill from potentially 100+ available Skills."

# 0b. How Claude Code actually loads skills — four facts that change the plan

From the Claude Code skills reference, fetched 2026-08-18. Each of these was
either unknown to this brief or contradicted it.

**0b.1 PERSONAL OVERRIDES PROJECT.** "Across levels, enterprise overrides
personal, and personal overrides project… with a `deploy` skill in both
`~/.claude/skills/` and your project's `.claude/skills/`, `/deploy` runs the
personal one."

This is a landmine under F3. Keeping the old home copies "a week as insurance"
would mean the migrated copies are SHADOWED for that week — every session would
still load the old ones, the probe bank would measure the old estate, and the
phase would look inert. The old location must be emptied in the same step that
fills the new one; the restore point (`~/.claude` commit `2101ccd`) is the
insurance, not a live parallel copy.

**0b.2 A skill entry may be a SYMLINK.** "A `<skill-name>` entry in the
enterprise, personal, or project locations can be a symlink to a directory
elsewhere on disk. Claude Code follows the symlink and reads `SKILL.md` from the
target directory, and if the same target is reachable from more than one
location, Claude Code loads the skill once."

This reopens the cost the owner accepted in decision 2 — losing the skills in
other projects — and removes it. `~/.claude/skills/writing-python` →
`/root/clinic-bot/.claude/skills/writing-python` gives one source of truth in
git AND availability everywhere, with no double-loading. Offer it to the owner;
it is strictly better than deletion unless he wants the isolation.

**0b.3 Cloud and routine sessions never read personal skills.** "Cowork sessions
and cloud sessions, including routines, don't read `~/.claude/skills/` on your
machine… you can instead commit the skill to the repository's
`.claude/skills/`." A skill that lives only in the home directory is invisible
to every scheduled or remote run. That is an argument FOR the move that this
brief did not have.

**0b.4 Visibility is per skill, in four states — but NOT for plugin skills.**
TESTED 2026-08-18, not assumed. In a throwaway project with
`.claude/settings.local.json` carrying `skillOverrides`:
- `"pre-mortem": "off"` → invocation refused with the exact error
  `Skill pre-mortem is disabled for model invocation in skillOverrides settings`;
- `"claude-mem:mem-search": "off"` (namespaced) → the skill LAUNCHED;
- `"mem-search": "off"` (bare) → the skill LAUNCHED.

So the earlier correction in this brief was wrong and the original claim stands:
a plugin is all-or-nothing. `skillOverrides` governs personal, project and
bundled skills only. Recorded with the evidence so nobody re-tests it by
accident.
`skillOverrides` in settings takes a skill name and one of `"on"`,
`"name-only"` (name listed, description withheld), `"user-invocable-only"`
(hidden from Claude, still typable by the owner) or `"off"`.

Two consequences. First, it corrects this brief's claim that a plugin can only
be disabled whole — the mechanism is per skill, and its stated use case is
"skills whose SKILL.md you don't want to edit, such as ones checked into a
shared project repo" (whether the key accepts a `plugin:skill` namespaced name
is UNVERIFIED — test before relying on it). Second, `"user-invocable-only"` is a
sharper answer than the pin for one class of "rare but critical": `pre-mortem`
stays typable as `/pre-mortem` while costing zero description budget. The pin
(G2) still governs whether the MACHINE may retire something; these two solve
different halves.

# 0c. What a loaded skill actually costs — the number this phase turns on

Also from the Claude Code reference. This is the strongest argument the brief
has, and it was missing.

**0c.1 A loaded skill is a RECURRING cost, not a one-time read.** "When you or
Claude invoke a skill, the rendered SKILL.md content enters the conversation as
a single message and **stays there for the rest of the session**… every line is
a recurring token cost."

So opening `postgres-patterns` does not cost 2,756 lines once. It costs 2,756
lines on that turn and on every turn after it, for the whole session. The 250-
line part costs 250. The eleven-fold difference this brief opened with is
eleven-fold *per turn*, compounding.

**0c.2 Oversized skills are SILENTLY TRUNCATED after compaction.** "When the
conversation is summarized to free context, Claude Code re-attaches the most
recent invocation of each skill after the summary, **keeping the first 5,000
tokens of each**. Re-attached skills share a combined budget of 25,000 tokens."

A 250-line part is roughly 2,500 tokens and survives whole. A 2,756-line skill
is roughly ten times the per-skill budget: after the first compaction only its
opening survives, and the session keeps working from a fragment without any
signal that the rest is gone. Our long sessions compact routinely. This is not a
performance argument — it is a correctness one.

**0c.3 The file is read ONCE.** "Claude Code does not re-read the skill file on
later turns, so write guidance that should apply throughout a task as standing
instructions rather than one-time steps." Parts must therefore read as standing
rules, not as a numbered procedure the reader is assumed to be walking through.

**0c.4 `context: fork` keeps a skill out of the main context entirely.** A skill
can declare that it runs in its own subagent. Its body never enters the parent
conversation, so it costs nothing after it finishes. This is the natural home
for the heavy process skills in `dev/` — a hand-off checklist has no business
riding along for the rest of the session.

**0c.5 Two in-file switches complement `skillOverrides`.**
`disable-model-invocation: true` keeps a skill typable by the owner while
stopping Claude from choosing it; `user-invocable: false` does the reverse. Both
live in the file, so unlike `skillOverrides` they travel with the repo — which
is what we want for anything the whole estate depends on.

# 0d. Who executes what — the phase is HYBRID, and it cannot be otherwise

The backlog marks ф7 AUTONOMOUS, meaning the Saturday machine performs it rather
than a human cycle. That is the goal and it holds for the merges themselves —
but not for the whole phase, for one unavoidable reason: **the machine cannot
use tooling that does not exist yet**, and building tooling is cycle work.

| # | Who | What |
|---|---|---|
| 1 | cycle session | the probe bank (A4): 15 questions written, baseline measured on Haiku/Sonnet/Opus |
| 2 | cycle session | the tooling: register parts (B1), parent link (B3), link guard with anchors (C3), size-guard scope (A1) |
| 3 | cycle session | five queue rows, one per folder, each with a probe the verifier can actually pass |
| 4 | **the machine** | the five merges: split, write the index, repoint links, register, face the verifier, commit |
| 5 | cycle session | cleanup: empty the home location (F3), delete the home lane (F4) |

Steps 1-3 are a normal Design → Plan → Execute phase. Step 4 is the autonomous
part. Step 5 is Post-work.

Why step 3 matters more than it looks: a row whose probe cannot mechanically
answer "done or not" burns both attempts and is salvaged into descendants that
inherit the same impossibility — runs 89-92 lost ten attempts and four rows to
exactly that. Each row's probe must check the done-condition directly: every
file ≤250 lines, one index line per part, registry rows present, guards green.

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

**A4. Build the trigger probe bank FIRST — before any merging, splitting or
writing.** This is not preparation, it is the phase's first task. The vendor is
unambiguous: "Create evaluations BEFORE writing extensive documentation. This
ensures your Skill solves real problems rather than documenting imagined ones."
Their five-step loop is exactly what this phase needs — identify gaps, create
scenarios, **establish a baseline**, write minimal content, iterate.

Concretely:
- **at least three probes per merged skill** (vendor checklist), so 15+ total,
  not "ten to twenty" spread thin;
- each probe is a real question plus the expected behaviour, in their shape:
  `{"skills": [...], "query": "...", "expected_behavior": ["..."]}`;
- **run the whole bank against today's estate and keep the result.** Without
  that number the phase cannot prove it did not make knowledge harder to find,
  which is its single largest risk;
- **run it on Haiku, Sonnet and Opus.** "What works perfectly for Opus might
  need more detail for Haiku." Our surfaces use all three.

# B. Registry: it currently sees only the heads

**B1. Register every file, not just `SKILL.md`.**
`seed_estate.py` globs `.claude/skills/*/SKILL.md` and `skills/*/SKILL.md`. The
191 part files on disk today are invisible: no passport, no rot check, no report
line. After the split there will be 400+.

**B2. A passport per part — and the passport must NAME what it covers.**
Today one passport sits on the head and implicitly claims the whole tree
underneath it, which is a claim it cannot back: nobody verified 2,700 lines in
one sitting. Supply-chain attestation solved this shape already — SLSA
provenance carries an explicit `subject` field naming the artifact(s) the
attestation is about, and one attestation may describe "one or more artifacts"
so long as it says which. Same rule here: either one passport per part, or one
passport that lists its subjects by name. An unnamed scope is an unverifiable
claim.

**B3. A parent link, part → head — with cascade and an orphan escape.**
The registry is flat, so nothing can answer "what state is this skill in as a
whole", and retiring a head leaves its parts behind. Kubernetes' owner
references are the settled shape: dependents carry a reference to their owner,
and deleting the owner performs "cascading deletion" of the dependents — with an
explicit option to ORPHAN them instead when that is what you want. Both halves
are needed: a head retired because it was superseded should take its parts with
it; a head split into a new home should be able to leave them.

**B4. Prefer content that cannot rot; clock only what remains.**
The vendor's rule comes first: "Avoid time-sensitive information — don't include
information that will become outdated", and the recommended shape is a collapsed
"old patterns" section rather than a dated claim. Our own ruler says the same in
`.claude/rules/selfheal.md`: a volatile external fact is written as a POINTER to
its live source, never as restated prose the machine re-fixes at every TTL.

So B4 is two rules, in order:
1. while splitting, convert every version number, vendor default and API
   constant into a pointer to where it lives — that content then never rots;
2. what genuinely must be restated gets its own clock, per part.
   `infra/docker.md` rots when Docker ships; `infra/postgres.md` when Postgres
   does. One date for the whole skill is a lie about both.

# C. Links

**C1. Name a part for what it is ABOUT, and nothing else.**
A part's path becomes an address quoted by rules, hooks and other skills, so it
has to survive the next re-split. W3C's "Cool URIs don't change" is the settled
guidance and it names the traps precisely — every one of which is available to
us right now:
- **no status words**: `draft`, `latest`, `new`, `old`. "Documents change status
  — or there would be no point in producing drafts."
- **no ordinals or format markers**: `part-3`, `postgres-2.md`. The equivalent of
  the `.html`/`.cgi` trap: it encodes today's arrangement, not the subject.
- **leave most information out.** The shortest name that says the subject wins.

One honest tension, recorded rather than hidden: the same source warns that
SUBJECT CLASSIFICATION itself rots — "binding yourself to some classification"
you may later abandon — and our whole target tree is subject classification
(`python/`, `infra/`). We accept it, because unlike a public URL our addresses
have a bounded, enumerable set of citers (A2's inventory) and a guard (C3) that
goes red the moment one breaks. The mitigation is exactly that inventory and
that guard; without them this tension would be a real objection.

**C2. Delete cross-links that become self-links — and never create new ones.**
`error-handling-patterns` points at `try-except` and back; inside one merged
`python/` those point at themselves. They are removed, not repaired. Going
forward, rule 0.1 forbids part→part links outright: a part that needs another
part's content is a signal the split was cut in the wrong place.

**C3. Repoint everything from A2, then lock it with a zero-broken-links guard.**
MkDocs' validation tree is the checklist of what such a guard must actually
cover, and it is wider than "the file exists": `links.not_found` (target
missing), `links.anchors` (heading anchor missing — a link to a section that was
renamed during the split), `links.absolute_links` (absolute paths that break on
a move) and `links.unrecognized_links` (malformed relative paths). Their strict
mode "halt[s] processing when a warning is raised", which is the behaviour ours
needs in CI: a broken reference fails the run rather than printing a warning
nobody reads. Anchors matter most for us — splitting a 2,756-line file into
parts renames headings wholesale, and a link to `#connection-pooling` that
silently points at nothing is exactly the failure C3 exists to catch.

# D. Content

**D1. Merge twins, not neighbours — and cut by TYPE, not only by topic.**
Moving twelve folders into one shortens the description list and leaves 8,745
lines of Python guidance exactly as long as before. The merge is only worth
doing if duplicates die in it.

Two rules decide what dies:

*The vendor's conciseness test, applied line by line.* "Claude is already very
smart. Only add context Claude doesn't already have… Does this paragraph justify
its token cost?" Their worked example is a 150-token explanation of what a PDF
is, against a 50-token snippet that just does the work. Our 27 skills were
written with that same generosity; this is where most of the 38,000 lines go,
not in cross-skill duplication.

*Diátaxis, for where the cuts fall.* The framework's claim is that documentation
should be organised "around the structures of those needs" — by TYPE (tutorial /
how-to / reference / explanation), not by topic — and that mixing types in one
document serves none of its readers. Our parts are cut by topic today
(`postgres`, `redis`), which is right for the router, but WITHIN a topic the
same page usually mixes a walkthrough, a recipe and an API table. Splitting
those apart is what makes a 250-line part answer one question instead of three
half-questions — and it is the difference between 50 arbitrary slices and 50
parts that each earn a line in the index.

**D2. The index is the phase's real deliverable — and the vendor gives its shape.**
With ~50 parts under `infra`, the model must pick one from fifty names. A list of
bare filenames returns the reading cost the split just bought: the model opens
three parts instead of one.

Anthropic's "domain-specific organization" pattern is exactly our target and
shows the head as a router, not prose:

```markdown
# Infrastructure

**Postgres: indexes, query plans** → reference/postgres-indexes.md
**Postgres: backups and restore** → reference/postgres-backups.md
**Docker: compose files and networks** → reference/docker-compose.md

## Quick search
grep -i "index" reference/postgres-indexes.md
```

Three things to copy verbatim:
- **one line per link saying WHEN to open it**, not just what it is;
- **a grep hint** so a specific term can be found without opening files at all;
- the head stays short — it is navigation, and its own body counts against the
  cap like any other file.

Their stated payoff is the number this phase exists for: the other parts "remain
on the filesystem, consuming zero context tokens until needed".

# E. Authoring and acceptance

**E1. Every skill through `skill-creator`** (installed at
`/root/.claude/plugins/cache/claude-plugins-official/skill-creator`) — it owns
structure and, more importantly, the `description`, which must satisfy rule 0.5.
That single line decides whether a session opens the skill at all.

**E2. `writing-skills` is OPTIONAL** (rule 0.4). The vendor states plainly that
no such skill is needed for Claude to produce a correct skill. Use it if its
house style helps; never let it override `skill-creator`, and never treat it as
a gate.

**E3. Re-run the A4 probe bank and compare to the baseline.** A merged skill
that no longer fires on its own question is a regression, however tidy it looks.
Per rule 0.5 and the vendor's iteration loop, a failure here is diagnosed at the
DESCRIPTION first — that is what selection runs on — before touching the body.

# F. Execution order and cleanup

**F1. One folder per run, fully repointed inside the same row.**
The machine works one deliverable per row, up to 12 rows a run, and has no
concept of a transaction across rows. A half-migrated estate has both old and
new names live at once.

Google's large-scale-change process names the constraint that makes this the
only workable shape: "as a codebase and the number of engineers working in it
grows, the largest atomic change possible counterintuitively DECREASES." Their
answer is sharding — breaking the change into "independently testable,
reviewable pieces". That is the real purpose of A2's reference inventory: it is
not a report, it is the input that decides where the shard boundaries fall.

Their process also opens with an AUTHORIZATION phase — the change is proposed
with an impact estimate before any edit is generated. Ours is this brief, and
the owner's five decisions are that authorization.

**F2. `dev/` last** (owner decision above).

**F2b. A cleanup gate, so the old shape cannot come back.**
Google's large-scale-change process has four phases and the fourth is CLEANUP —
"preventing reintroduction of old patterns". Ours: once a skill has moved, a
guard refuses any new reference to its old name. Without it the estate drifts
back one careless citation at a time, and C3's zero-broken-links check will not
catch it — a reference to a name that still exists somewhere is not "broken".

Their other transferable device is the forwarding shim: "type aliasing and
forwarding functions are invaluable for allowing existing users to continue to
function while we introduce new systems and migrate users to them
non-atomically". Our equivalent is a stub left at the old path pointing at the
new one, which decouples the move from the repointing and removes F1's sharpest
edge. The stubs are deleted in this same cleanup step.

**F3. The home location is emptied in the SAME step that fills the repo.**
Not a decision any more — rule 0b.1 settles it: personal overrides project, so a
"week of insurance" is a week of the old copies silently winning. The insurance
is the restore point, not a live parallel copy.

What replaces it is the owner's choice between two end states (rule 0b.2):
- **empty** — the skills exist only in this repo, other projects lose them
  (decision 2 as originally taken);
- **symlinked** — `~/.claude/skills/<name>` points at the repo copy, so other
  projects keep them with no second source of truth and no double-load.

**F4. Delete the home lane after — not before.** Dead code that still runs is
the ruler's own principle 4 (DEAD: an artifact nothing invokes), and Google's
fourth LSC phase is cleanup for the same reason: what is left behind is
reintroduced by the next person who finds it.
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

A counter like this is a PROXY for value, never value itself, and it must be
labelled as one wherever it is read. Google's SRE guidance on signals cuts the
other way too — a signal collected but never used for its purpose "is a
candidate for removal" — so a usage counter that nobody may act on is also
waste. The resolution is G2: the counter informs, the pin decides.

**This phase makes the fixed counter much sharper**, which is why the two belong
together. Today the number is per SKILL: "postgres-patterns was read 32 times"
says nothing about which of its 2,756 lines earned it. After B1 registers every
part, the number is per PART: `infra/postgres.md` 30 reads, `infra/redis.md` 2.
That is the first time the estate can answer "does this part pay for itself",
and it is the input every later prune depends on.

**G2. Start using `artifacts.owner_pinned` — as a finalizer, not a hint.**
The column exists and is used 0 times out of 382 rows. It is the answer to
"rarely used but critical": the owner pins `pre-mortem`, `db-audit`, `dry`,
`mock-sync`, `skill-creator`, and the machine never proposes touching them
again.

Kubernetes has the exact mechanism and the exact semantics to copy: a finalizer
"ensures that objects are not deleted until all necessary clean-up tasks are
completed" — it BLOCKS the deletion path rather than advising against it. The
pin must work the same way: not a lower score in a ranking, but a hard refusal
that no amount of contrary evidence overrides. A pin that merely tips a balance
is a pin that eventually loses.

Evidence this is needed, from our own estate: the checkup called `skill-creator`
unused one week before the phase that depends on it entirely. Rarity and
importance correlate POSITIVELY here — the everyday tool is called often
because it is cheap, and the lifeboat sits idle until the day it is the only
thing that matters.

**G2b. What the machine may and may not decide about a skill's visibility.**
Three levers exist and they are NOT equivalent:

*MAY — the in-file switches.* `disable-model-invocation`, `user-invocable` and
`context: fork` live in the SKILL.md frontmatter, behind the open `door_skill`.
Setting them is part of authoring a skill correctly: a process skill belongs in
a forked context, a checklist belongs behind the owner's slash command. The
machine decides these while it writes the merged skill.

*MAY NOT — `skillOverrides`.* It lives in settings, and settings are the owner's
button. Three independent reasons, any one sufficient: there is no RED behind
"nobody uses this", so the repair spine cannot reach it; the usage counter is
demonstrably wrong (G1: zero against 34 real reads), so a machine acting on it
would blind itself; and it does not work on plugin skills anyway (0b.4). The
machine COUNTS and REPORTS; the owner switches, from the `/skills` menu.

*MAY NOT — retire a skill for disuse.* Same first reason. Rarity and importance
correlate positively here (G2), so this is the class of decision where the
machine's evidence is weakest and the cost of being wrong is highest.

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

# Appendix: the trigger probe bank (A4), first draft

Fifteen probes, three per merged skill. A probe is a QUESTION plus the skill
that should answer it; what is measured is which skill the session actually
opens, not whether the answer is correct. Three per skill rather than one,
because a single question can accidentally echo the description's own wording
and pass for the wrong reason.

| # | Question a session would really ask | Should open |
|---|---|---|
| 1 | A background task dies silently and nobody sees the error | python |
| 2 | How to catch exceptions correctly around an external call | python |
| 3 | A test leaks state between runs | python |
| 4 | A query over the contacts table has gone slow | infra |
| 5 | One container cannot resolve another by name | infra |
| 6 | Redis is evicting keys earlier than expected | infra |
| 7 | A button fires twice on one press | telegram |
| 8 | How to send a file larger than the cloud API limit | telegram |
| 9 | The mock server does not know a method production calls | telegram |
| 10 | A form jumps when the mobile keyboard opens | webapp |
| 11 | The page renders slowly on a weak device | webapp |
| 12 | The styling does not match the iOS look | webapp |
| 13 | Starting a new phase — where do I begin | dev |
| 14 | The phase is finished — what now | dev |
| 15 | Handing work to the next session | dev |

Run this bank BEFORE any merging and record the score per model (Haiku, Sonnet,
Opus). That number is the phase's baseline; E3 compares against it. A drop is a
regression even if every file is tidy and every guard is green.

# Sources — every external claim in this brief, with its address

All fetched 2026-08-18. A later session that doubts a quote should re-read the
page rather than trust this file: these are living documents and the versions
they describe move.

| Used for | Source |
|---|---|
| §0.1-0.5 · A3 · A4 · D1 · D2 · E1-E3 — skill authoring, 500-line guidance, one-level references, tables of contents, description rules, evaluation-first, the router pattern, "you don't need a writing-skills skill" | Anthropic, *Skill authoring best practices* — https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices |
| §0b.1-0b.4 · 0c.1-0c.5 · F3 — load locations and precedence, symlinks, cloud/routine sessions, `skillOverrides` states, recurring token cost, compaction truncation, `context: fork`, frontmatter switches | Anthropic, *Extend Claude with skills* (Claude Code) — https://code.claude.com/docs/en/skills |
| A1 · F1 · F2b · F4 — why an atomic large change shrinks with scale, sharding into independently testable pieces, forwarding shims, the cleanup phase | Winters/Manshreck/Wright, *Software Engineering at Google*, ch. 22 "Large-Scale Changes" — https://abseil.io/resources/swe-book/html/ch22.html |
| B3 · G2 — owner references, cascading deletion, the orphan option, finalizers as a hard block | Kubernetes, *Garbage Collection* — https://kubernetes.io/docs/concepts/architecture/garbage-collection/ |
| B2 — an attestation names its `subject`; one attestation may cover several artifacts if it says which | SLSA v1.0, *Provenance* — https://slsa.dev/spec/v1.0/provenance |
| C1 — why identifiers break: status words, ordinals, format markers, subject classification | W3C / Berners-Lee, *Cool URIs don't change* — https://www.w3.org/Provider/Style/URI |
| C3 — what a link guard must cover: not_found, anchors, absolute, unrecognized; strict mode halting the build | MkDocs, *Configuration* (validation tree) — https://www.mkdocs.org/user-guide/configuration/ |
| D1 — organise by TYPE, not only by topic; mixing types serves no reader | *Diátaxis* — https://diataxis.fr/ |
| G1 — a signal never used for its purpose is a candidate for removal | Google, *SRE Book*, "Monitoring Distributed Systems" — https://sre.google/sre-book/monitoring-distributed-systems/ |

Measured on this estate rather than read anywhere (commands, not citations):
line counts and head sizes · 191 unregistered part files · reference counts per
skill name (5-16 files) · invocation counter vs real `Read` calls (0 vs 32/34/27
/22) · plugin invocation counts (superpowers 75, claude-mem 4) ·
`skillOverrides` behaviour on a plugin skill (tested, does not apply) ·
`owner_pinned` used 0 of 382 rows · `repeated_lookup` findings all-time zero.

# Definition of done

1. Five merged skill folders in `.claude/skills`, every file ≤250 lines.
2. Every file registered with a passport and a parent link; no part invisible.
3. The A4 probe bank scores no worse than its pre-merge baseline, on all
   three models it was baselined against.
4. Zero broken references, held by a guard — plus the cleanup gate of F2b,
   so an old name cannot be cited again.
4b. Every file obeys rule 0.1 (no part links to another part) and rule 0.2
   (a table of contents in every file over 100 lines).
5. `~/.claude/skills` empty (or scheduled for deletion per F3).
6. The home lane removed, its tests with it.
7. D11 corrected where this file contradicts it.
