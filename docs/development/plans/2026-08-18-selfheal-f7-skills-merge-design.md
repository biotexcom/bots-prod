# selfheal-ф7 — Skills merge: what the phase must actually do

**Second edition, 2026-08-18.** The first edition was checked by three
independent agents — one fresh reader given only the document, one fact-checker
given only its claims and told to disprove them, and one designer forbidden from
reading it at all and asked to solve the same problem from scratch. Between them
they found two false numbers, one work estimate that was half the real size, and
one defect that would have made this phase a net LOSS while looking green. This
edition is the result; the first is in git history (`fa35fafa9`).

The parent design (`2026-07-20-selfopt-bootstrap-design.md`, D11) states the
target tree and names two work items. Read this file for the work.

**Reuse verdict: extend** — no new component. Every item widens machinery that
exists and is wired: `seed_estate.enumerate_estate` (widen the glob),
`checker.py` (select by category, not by address), the `artifacts` table
(`owner_pinned`, `invalid_at`, `verified_at` all present), `miner.mine_window`,
`tests/test_skill_size_drift.py`, and the `skill-creator` plugin for authoring.
Ladder rung 1 — extend in place.

## New components/concepts

- **Trigger probe bank** — a data file plus, unavoidably, a runner. Edition 1
  claimed it fed "an existing runner"; the fresh reader proved no runner on this
  estate accepts it. Sixty questions already exist (see A2); the runner does not.
- **`artifacts.parent_id`** — a new column: part → head. Everything else reuses
  existing columns.

Reuse-probe report (`tooling/dry/probe/reuse_probe.py "skills merge registry
parts index trigger probe bank"`), 2026-08-18:

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  `AssistantTool` — a thin tool wrapper: name + description + JSON input
     · libs/llm/mcp/registry.py:202
  `StagingStore` — parks a validated but uncommitted action · registry.py:106
  showing 7 of 126 raw matches
== similar FEATURES ==
  `General board (system reference)` · docs/system/apps/lab/general-board.md
  showing 7 of 22 raw matches
== duplicate families in your area ==
  repo-wide duplicate families: 22 (all in apps/potential render + flows)
```

The MCP tool registry is a different registry — runtime tools, no overlap in
storage, lifecycle or readers. No extraction moment is triggered.

---

# 1. The prize, stated correctly

**Not the description list.** Edition 1 claimed 77 entries today → ~50 after.
Measured by running a real session: **82 in a bare directory** (27 home + 43-44
plugin + 12 built-ins that were never counted) and **~101 inside this repo**.
After the merge, ~83. The list shrinks by about a fifth, not by a third.

**The prize is what a loaded skill costs, and it is larger than edition 1 knew.**
A skill's body "enters the conversation as a single message and stays there for
the rest of the session — every line is a recurring token cost". Opening
`postgres-patterns` is not 2,756 lines once; it is 2,756 lines on every turn
after, for the whole session. A 250-line part is 250.

**And there is a correctness argument, not only a cost one.** After compaction
Claude Code re-attaches "the first 5,000 tokens of each" invoked skill, 25,000
shared. A 250-line part (~2,500 tokens) survives whole. A 2,756-line skill is
roughly ten times the per-skill budget: after the first compaction only its
opening returns, and the session keeps working from a fragment with no signal
that the rest is gone. Our sessions compact routinely. **Eighteen of our
twenty-seven skill heads are already over the 250-line cap** — this is happening
today, silently.

# 2. Owner decisions — settled

1. **250-line cap stays.** Stricter than the vendor's 500 on purpose; recorded
   so no later session "fixes" it upward.
2. **Everything moves into this repo.** `~/.claude/skills` empties. Other
   projects lose them; the owner works only here and accepts it.
3. **Folder names take the gerund form** — `writing-python`, `running-infra`,
   `building-webapps`, `building-telegram-bots`. D11's `python`/`infra` sit in
   the vendor's own "overly generic" avoid-list, and the name feeds selection.
4. **The `dev/` group is CUT from this phase.** It rewires `process.md`'s stage
   table and every commit gate for ~4 description slots, while those five skills
   are already in the repo, already under every guard and already under the cap.
   Highest breakage, lowest gain.
5. **Doing-skills become COMMANDS, telling-skills become parts.** A skill that
   takes a target and edits code is a tool; a skill that answers a question is
   text. Mechanically detectable: three of the four declare `argument-hint`.
6. **Plugins are measured and reported, never switched.** Confirmed by test:
   `skillOverrides` does not reach plugin skills at all.
7. **Invocation count is a witness, not a judge**; `owner_pinned` is the second
   witness and it must BLOCK, not merely tip a balance.
8. **Two phases, not three** (§4).

# 3. The estate as measured, 2026-08-18

Every number below came from a command and was re-verified by an adversarial
checker. Numbers edition 1 got wrong are marked.

| | |
|---|---|
| Real home skills | 27 |
| `*-workspace` dirs | 13 — **NOT empty** (edition 1 said empty): 429 files, 4 nested `SKILL.md` snapshots, and **three `trigger-eval.json` banks of 20 questions each** |
| Broken symlink | `supabase-postgres-best-practices` → nonexistent target. Owner: delete |
| Repo skills / commands | 10 / 10 |
| Part files under `~/.claude/skills` | 191 (0 registered) |
| Heads over the 250 cap | **18** (edition 1 said 9) |
| Lines — telling skills | writing-python 7,679 · telegram 8,022 · webapps 8,955 · infra 12,455 |
| Lines — doing skills | pre-mortem 293 · test-quality 472 · try-except 349 · tighten-types 245 |
| Home skills carrying a passport | **25 of 27** — the ф6 investment this phase must not discard |
| `artifacts` | 382 rows, 0 pinned, 5 already invalid, 1 live ghost |
| Restore point | `~/.claude` commit `2101ccd` (580 files, 92,023 lines) |

**Duplicate `test-quality`.** `.claude/commands/test-quality.md` (66 lines) and
`~/.claude/skills/test-quality/SKILL.md` (220 lines) both exist. Personal beats
project, so the blocking post-work step has been running the home copy while the
committed one is dead weight. Merge into one during this phase.

---

# 4. The two phases

Edition 1 proposed the machine execute the merges. The independent designer
refused that, and is right: one-artifact-per-row, minimal-delta, two attempts
and twelve rows per run are the wrong instrument for a 41-directory restructure
carrying cross-cutting naming judgment. **The machine's correct role is
inheriting the maintenance, not performing the restructure.**

That removes edition 1's cycle→machine→cycle boundary. The real boundary is
between code and content:

| phase | contents | verified by |
|---|---|---|
| **ф7а — tooling** | custody transfer, per-part registry, probe bank + runner, three guards | tests, touching no skill |
| **ф7б — the move** | 4 commands, 4 group merges, cleanup — six commits | the next two Saturday runs |

ф7а is independently valuable: it makes the machine able to watch the new shape.
If it proves harder than it looks, we learn that before touching 27 skills.

**Both are dev-cycle phases.** Neither is machine-executed.

---

# ф7а — TOOLING

## A1. Custody transfer — first, and the reason the phase exists

**The defect that would have made this phase a loss.** Verified in code:

```
checker.py:270   a passport is queued ONLY  if is_home_skill(...)
checker.py:278   TTL rot is computed ONLY   if verified_at is not None
seed_estate.py   _project_skill_category() returns "utility" for any
                 repo skill that is not a process skill
```

Move the files naively and every migrated skill arrives with `verified_at=NULL`,
in the wrong category, so it is never TTL-checked and never audit-queued again.
**The 25 passports earned in ф6 are discarded on move day**, and everything
looks green: files present, tests passing, links intact.

So, before any file moves:

- **A1.1 Select by TRUTH, not by address.** Replace the audit branch's
  `is_home_skill(...)` selection with `kind='skill' AND category='knowledge'`.
- **A1.2 Give repo skills a knowledge category.** `_project_skill_category`
  needs a knowledge branch; today anything not a process skill is `utility`.
- **A1.3 Run the fact-sheet audit for repo knowledge skills** in the Saturday
  works, with the conductor stamping passports exactly as the home lane does.
  This is structural, not cosmetic: a git-lane fixer has no DB rights (the C2
  split), so a repo-skill TTL row is un-completable without the
  conductor-stamps-the-passport mechanic the audit branch owns.
- **A1.4 Migrate passports explicitly**, by script, not by sweep: map each
  absolute-path row to its target part(s), carry `verified_version`,
  `verified_at`, `rot_speed`, set `invalid_at` on the old rows **at move time**.
  Waiting two mark-and-sweep Saturdays leaves a fortnight during which TTL
  clocks fire audits against deleted directories. At least one live row needs
  re-pointing: repair 1202, `skill_content_stale` on `postgres-patterns`.
  Where a merge is many-to-one, the part inherits its dominant source's stamp
  and the group head gets none.

*Failure mode:* the audit cadence was sized for 27 directories at 4 per run.
Per-part grain raises the population; either raise the cap (an owner number) or
accept a longer round — the plan must say which.

## A2. The probe bank — harvest, do not invent

**Sixty probes already exist** and edition 1 was about to delete them. Three
`trigger-eval.json` files, 20 questions each, in exactly the shape needed
(question + should_trigger), inside the `*-workspace` directories D11 slates for
deletion. Copy them out FIRST.

- **A2.1 Harvest** the three banks; keep the `iteration-*` drafts only if cheap.
- **A2.2 Extend** to cover all four groups and every retired skill name.
- **A2.3 Build the runner.** There is none. The selfheal probe runner executes
  `cmd:`/`text:` strings per repair row; skill-creator's `run_eval.py` tests one
  description in isolation, not "which skill does a session actually open among
  ~83". Something must be built or bent — say which in the plan.
- **A2.4 Make the majority MECHANICAL.** Group description contains the retired
  skill's trigger phrases · the index lists the part · the part exists · ≤250
  lines. Keep only a thin model-routing slice, run once per phase, not per
  commit — model routing evals are flaky and cost tokens.
- **A2.5 Baseline it** against today's 27, per model (Haiku/Sonnet/Opus), and
  record the result. Without the baseline, "no worse than before" is undefined.

## A3. Registry grain and the parent link

- **A3.1 Register every file**, not just `SKILL.md`. The checker reads only a
  directory's `SKILL.md`, so 191 part files are invisible to rot and symbol
  drift; after the split there will be more.
- **A3.2 `parent_id`, part → head.** Without it nothing can answer "what state
  is this skill in as a whole" and retiring a head orphans its parts.
  Precedence: **the part row wins**; the head row covers only `SKILL.md`.
- **A3.3 A clock per part.** `running-infra/docker.md` rots when Docker ships,
  `postgres.md` when Postgres does. One date for a group is a lie about both.
- **A3.4 Prefer content that cannot rot.** Before clocking anything, convert
  version numbers and vendor defaults into pointers to their live source — our
  own ruler's rule, and the vendor's ("avoid time-sensitive information").

## A4. The three guards

- **A4.1 Size cap scope.** `tests/test_skill_size_drift.py` covers the repo only
  and says so. It switches on over ~37,000 unchecked lines the moment they land,
  and 18 heads are already over. Splitting is therefore forced, not optional —
  sequence it before the move.
- **A4.2 Link guard with ANCHORS.** Not merely "the file exists". MkDocs'
  validation tree is the checklist: `not_found`, **`anchors`**,
  `absolute_links`, `unrecognized_links`, with strict mode halting the build.
  Anchors matter most: splitting a 2,756-line file renames headings wholesale,
  and a link to a section that no longer exists is exactly what this catches.
- **A4.3 Description-union guard — the one nothing existing covers.** Every
  retired skill name and its key trigger phrases must appear in some group's
  description. Silent trigger loss is the failure mode with no other detector.

## A5. Two collisions in the existing estate to settle here

- **A5.1 `disable-model-invocation` is FORBIDDEN by a live guard.**
  `test_skill_size_drift.py::test_no_model_invocation_flags` has an **empty**
  allowlist and refuses the flag anywhere under `.claude/skills`, with the note
  "a deliberate user-only skill gets an entry WITH an owner note". Edition 1 told
  the machine to set this flag freely; that would have gone red on the first
  merge. Decision 5 sidesteps it — the four doing-skills become commands — but
  the plan must state that explicitly rather than leave the collision standing.
- **A5.2 `skill-eval.sh` echoes ~20,241 characters into EVERY user prompt** —
  measured. Over a 40-turn session that exceeds every SKILL.md combined. It dies
  naturally when `~/.claude/skills` empties (its glob matches nothing), but edit
  it cleanly in-phase (door_hook, battery green). Its `settings.json`
  registration is the owner's button — propose removal, never touch.

---

# ф7б — THE MOVE

Six commits. Every one independently revertable, matching the owner's veto
channel and the machine's own one-at-a-time landing law.

## B1. Commit 1 — the four commands

`pre-mortem`, `try-except`, `tighten-types`, `test-quality` move to
`.claude/commands/`, joining the ten already there. All four are single-file
(test-quality has two). `test-quality` merges the home 220-line version with the
committed 66-line one, home content winning as the live behaviour.

Why commands and not parts: **a part cannot be invoked and cannot take a
target.** Three of the four declare `argument-hint` — `/try-except
apps/lab/services` means "apply this procedure to that directory". Turning them
into text would delete the tool and force every caller to re-implement it.

Repoint the callers in `dev-execute`, `dev-post-work`, `dev-design` in the same
commit.

## B2-B5. One commit per group

`writing-python` · `building-telegram-bots` · `building-webapps` ·
`running-infra`. Each commit contains:

- a freshly authored index `SKILL.md` — **the real deliverable**. With many parts
  under `running-infra`, the model picks one from a long list; each link carries
  a one-line "open this when…" plus a grep hint, per the vendor's
  domain-organization pattern. A list of bare filenames returns the reading cost
  the split just bought;
- the parts, cut by TYPE as well as topic (Diátaxis: a recipe, a reference table
  and a walkthrough in one file serve no reader), each ≤250 lines with a table
  of contents, **flat** — rule 5.1 forbids part→part links, and a part that
  needs another part's content is a signal the cut fell in the wrong place;
- **verbatim moves, proven by `/prove-pure-move`.** Zero content improvement
  in-phase. Everything noticed while packing is JOURNALLED as a selfheal row
  against the new artifact — the phase hands the machine a queue of in-remit
  work instead of hand-polishing, keeps its own diff provable, and exercises the
  lane the move just strengthened;
- deletion of the home originals **in the same commit** (rule 6.1: personal
  overrides project, so leaving them is a week of the old copies silently
  winning);
- that group's registry migration (A1.4).

## B6. Commit 6 — cleanup

Delete the 13 `*-workspace` directories **after** A2.1 harvested their banks ·
delete the `supabase-postgres-best-practices` broken symlink · empty
`~/.claude/skills` · correct D11 where this file contradicts it · update
`docs/system/tooling/selfheal.md`, which still documents decoys and the judge
canary as live although both were retired 2026-08-17.

**The home lane engine code is NOT deleted here.** It becomes a DEAD candidate
only once two Saturdays prove its queue empty — journal it as a repair row.

---

# 5. Vendor rules — non-negotiable

**5.1 One level of references.** "Claude may partially read files when they're
referenced from other referenced files… might use `head -100`… resulting in
incomplete information." Head → part, never deeper.

**5.2 A table of contents in every file over 100 lines.** "Ensures Claude can
see the full scope even when previewing with partial reads."

**5.3 Descriptions:** third person, ≤1,024 characters, stating what the skill
does AND when to use it, with the trigger words a session would really use.
"Claude uses it to choose the right Skill from potentially 100+ available."

**5.4 `skill-creator` is required; `writing-skills` is optional.** "Claude
models understand the Skill format natively. You don't need… a 'writing skills'
skill." `skill-creator` still owns structure and the description.

**5.5 Evaluations before documentation.** "Create evaluations BEFORE writing
extensive documentation" — at least three per skill, tested on every model in
use.

# 6. How Claude Code loads skills — four facts

**6.1 Personal overrides project.** "Enterprise overrides personal, and personal
overrides project… `/deploy` runs the personal one." This is why B2-B5 delete
the home original in the same commit.

**6.2 A skill entry may be a symlink**, loaded once even if reachable from
several locations. Not used — decision 2 — but recorded: it would keep the
skills available in other projects at no cost if that ever matters.

**6.3 Cloud and routine sessions never read `~/.claude/skills/`.** Irrelevant
to our machine, which runs locally with `HOME=/root` and reads it fine.
Recorded so nobody re-derives it as an argument for the move.

**6.4 `skillOverrides` has four states per skill — and does NOT reach plugin
skills.** Tested 2026-08-18 in a throwaway project: `"pre-mortem": "off"`
refused invocation with `Skill pre-mortem is disabled for model invocation in
skillOverrides settings`; `"claude-mem:mem-search": "off"` and the bare
`"mem-search": "off"` both left the plugin skill launching normally. A plugin is
all-or-nothing.

# 7. What the machine may and may not decide

*MAY* — in-file frontmatter switches while authoring a skill, subject to A5.1.
`context: fork` for anything whose body should not ride along for the session.

*MAY NOT* — `skillOverrides` (settings are the owner's button), and retiring a
skill for disuse. Three independent reasons: no RED behind "nobody uses this";
the usage counter is provably wrong (§8); and it does not work on plugins
anyway. The machine counts and reports; the owner switches, from `/skills`.

# 8. Adjacent work — the counter, and what it must become

`artifacts.invocations` is the number a retirement decision would rest on, and
it is wrong twice over.

**It counts invocations, not reads.** A knowledge skill is never invoked — the
session-start listing tells the model to read `SKILL.md`, and it reads the file.
Measured, counter vs real `Read` calls: postgres-patterns 0 vs 32 ·
docker-patterns 0 vs 28 · python-idioms 0 vs 22 · async-python-patterns 1 vs 16
· telegram-features 0 vs 15. A retirement pass on today's numbers would delete
the most-read skills first.

**Plugin names never resolve**: all 12 `package:*` rows read 0 while the
transcripts hold superpowers 75, claude-mem 6, pr-review-toolkit 3.

**This phase makes the fixed counter sharper**, which is why they belong
together: today the number is per skill and says nothing about which of 2,756
lines earned it; after A3.1 it is per part — `running-infra/postgres.md` 30,
`redis.md` 2. That is the first time the estate can ask whether a part pays for
itself.

Also here: `owner_pinned` (0 of 382 rows) must become a hard block, the shape
Kubernetes finalizers use — "objects are not deleted until all necessary
clean-up tasks are completed". A pin that merely tips a balance eventually
loses. And `repeated_lookup` — the knowledge-hole signal, threshold 3 distinct
sessions — has **never recorded a single row**; diagnose before building on it.

# 9. Out of scope

**Creating skills from nothing.** Every repair starts from a RED; an unwritten
skill has none. Note what this phase nonetheless changes: once the four group
directories are the registered artifacts, "add a missing part on topic X inside
`writing-python`" becomes an in-lease birth the machine CAN perform. The
ceiling moves without being removed.

**The `dev/` group** (decision 4). **The home lane deletion** (B6).

# 10. Sources

All fetched 2026-08-18. Re-read rather than trust: these are living documents.

| Used for | Source |
|---|---|
| §5, A2, B2-B5 — authoring, 500-line guidance, one-level references, tables of contents, descriptions, evaluations-first, the router pattern | https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices |
| §1, §6, §7, A5.2 — load locations and precedence, symlinks, `skillOverrides`, recurring cost, compaction truncation, `context: fork`, frontmatter | https://code.claude.com/docs/en/skills |
| §4, B1-B6 — why an atomic large change shrinks with scale, sharding, forwarding shims, the cleanup phase | https://abseil.io/resources/swe-book/html/ch22.html |
| A3.2, §8 — owner references, cascading deletion, orphan option, finalizers | https://kubernetes.io/docs/concepts/architecture/garbage-collection/ |
| A3.1 — an attestation names its subject | https://slsa.dev/spec/v1.0/provenance |
| B2-B5 — why identifiers break | https://www.w3.org/Provider/Style/URI |
| A4.2 — what a link guard must cover | https://www.mkdocs.org/user-guide/configuration/ |
| B2-B5 — organise by type, not only topic | https://diataxis.fr/ |
| §8 — a signal never used is a candidate for removal | https://sre.google/sre-book/monitoring-distributed-systems/ |

Measured on this estate by command, not read anywhere: every number in §3, the
counter-vs-reads pairs in §8, the `skillOverrides` plugin test in §6.4, the
20,241-character hook echo in A5.2, and the three code sites in A1.

# 11. Definition of done

**ф7а**
1. A repo knowledge skill gets a passport and a TTL clock — provable by a test
   that seeds one and watches the checker queue its audit.
2. Every part file is registered, with `parent_id` to its head and its own
   clock; part rows take precedence over the head row.
3. The probe bank exists, has a runner, and its baseline is recorded per model.
4. The three guards are green and cover: size (repo-wide), links (including
   anchors), description-union.
5. A5.1 is settled — the guard and the plan agree.

**ф7б**
6. Four group folders, every file ≤250 lines, flat, each with a table of
   contents; four commands moved; `test-quality` single.
7. `/prove-pure-move` green per group; `uv run pytest tests/` green.
8. The probe bank scores no worse than its ф7а baseline, on all three models.
9. `~/.claude/skills` empty; the workspace banks harvested before deletion; the
   broken symlink gone.
10. **The next two Saturday runs are the real verifier**: old rows invalid, new
    rows passported, the knowledge audit queueing repo parts on cadence, zero
    move-caused skips in run meta, the home lane's queue empty. If the machine
    hums over the new estate with no human nudge, this phase moved it toward
    autonomy. If runs start skipping rows, it failed however clean the diff was.
