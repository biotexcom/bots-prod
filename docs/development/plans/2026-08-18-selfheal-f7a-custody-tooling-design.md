# selfheal-f7a — custody tooling

**Phase 1 of 2.** This phase writes CODE and touches no skill content. Its
sibling `2026-08-18-selfheal-f7b-skills-move-design.md` performs the move and
must not start until this one is done.

Why the split: the machine cannot watch a shape it has no tooling for, and a
move made before the tooling exists silently drops 27 artifacts out of the
freshness regime (§A1). Building the watch first is also cheap insurance — if
it proves harder than it looks, we learn that before touching any skill.

**Neither phase is machine-executed.** One-artifact-per-row, minimal-delta, two
attempts and twelve rows per run are the wrong instrument for a restructure
carrying cross-cutting judgment; the machine's role is to inherit the
maintenance afterwards.

**Reuse verdict: extend** — no new component. Every item widens wired
machinery: `checker.py` (select by category, not by address),
`seed_estate.enumerate_estate` (widen the glob), the `artifacts` table
(`verified_at`, `rot_ttl_days`, `owner_pinned`, `invalid_at` all present),
`miner.mine_window`, `tests/test_skill_size_drift.py`. Ladder rung 1.

## New components/concepts

- **Trigger probe bank + its runner.** Eighty questions already exist (§A2);
  no runner on this estate can execute them, so one must be built or bent.
- **`artifacts.parent_id`** — one new column, part → head.
- **A passport record for commands** — commands carry no `verified_at` and no
  clock today (§A5). This phase adds the RECORD; the check that fills it is
  `selfheal-f10`, because knowledge rots from outside while a tool rots from
  inside and the two need different probes.

Reuse-probe report (`tooling/dry/probe/reuse_probe.py "skills registry parts
passport probe bank runner"`), 2026-08-18 — the same run as the sibling design:

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  `AssistantTool` — a thin tool wrapper · libs/llm/mcp/registry.py:202
  `StagingStore` — parks a validated but uncommitted action · registry.py:106
  showing 7 of 126 raw matches
== duplicate families in your area ==
  repo-wide duplicate families: 22 (all in apps/potential render + flows)
```

The MCP tool registry is a different registry — runtime tools, no overlap in
storage, lifecycle or readers. No extraction moment is triggered.

---

# A1. Custody transfer — the reason this phase exists

Verified in code, 2026-08-18:

```
checker.py:270   a passport is queued ONLY  if is_home_skill(...)
checker.py:278   TTL rot is computed ONLY   if verified_at is not None
seed_estate.py   _project_skill_category() returns "utility" for any
                 repo skill that is not a process skill
```

Consequence: move a skill into the repo and it arrives with `verified_at=NULL`
in the wrong category, so it is never TTL-checked and never audit-queued again.
**25 of our 27 home skills carry a passport** — the whole ф6 investment — and a
naive move discards every one of them while the tree looks perfect: files
present, tests green, links intact.

- **A1.1 Select by TRUTH, not by address.** Replace the audit branch's
  `is_home_skill(...)` selection with `kind='skill' AND category='knowledge'`.
- **A1.2 Give repo skills a knowledge category.** `_project_skill_category`
  needs a knowledge branch; today anything not a process skill is `utility`.
- **A1.3 Run the fact-sheet audit for repo knowledge skills** in the Saturday
  works, with the conductor stamping passports as the home lane does. Structural,
  not cosmetic: a git-lane fixer has no DB rights (the C2 split), so a repo-skill
  TTL row is un-completable without the conductor-stamps-the-passport mechanic
  that branch owns.
- **A1.4 A passport migration script**, ready to run during f7b: map each
  absolute-path row to its target part(s), carry `verified_version`,
  `verified_at`, `rot_speed`, and set `invalid_at` on the old row **at move
  time** — waiting for two mark-and-sweep Saturdays leaves a fortnight in which
  TTL clocks fire audits against deleted directories. Re-point live rows: repair
  1202 (`skill_content_stale` on `postgres-patterns`) is one. Where a merge is
  many-to-one, the part inherits its dominant source's stamp; the group head
  gets none. **The old-row → part mapping is f7b-time DATA, not f7a-time
  code:** the part layout does not exist until f7b performs the split, so the
  script takes the mapping as an INPUT FILE (f7b authors the real one), and
  this phase tests the script with a synthetic mapping against a copy of the
  live registry — never a hardcoded guess at f7b's layout.

**Cadence — owner's number, 2026-08-18: raise the cap from 4 to 8 per run, and
re-measure in f7b.** At 4, the 27 home directories take about seven weeks for a
full round. Per-part grain would push that past six months, which is the
appearance of supervision rather than supervision.

Eight is a working number, not a final one, because **the population to audit is
not the part count**. A3.4 converts every version number and vendor default into
a pointer to its live source, and a part built that way never rots and never
needs an audit. Only parts that still restate a volatile fact do. So f7b, once
the split and the pointer conversion are done, COUNTS those parts and tunes the
cap so a full round fits inside **eight weeks** — chosen because our fastest rot
tier is 30 days and the slowest 180, so a two-month round catches the fast tier
with margin without grinding over the slow one.

# A2. The probe bank — harvest, do not invent

**Eighty probes already exist** (corrected from sixty at the Design grill,
2026-08-18). FOUR `trigger-eval.json` files, 20 questions each, shaped exactly
as needed (question + `should_trigger`): three inside the home `*-workspace`
directories D11 slates for deletion, and a fourth —
`others/dry-skill-workspace/trigger-eval.json`, for the `dry` skill — inside the
repo's gitignored `others/`, which is DELETION-CANDIDATE space the Saturday
report sweeps for; it is at the same risk as the three. They were written when
someone last measured skill triggering. Copy them out before anything is
deleted. (`dry` itself stays a repo skill, untouched by f7b — its bank is
harvested for the trigger regime, not because the skill moves.)

- **A2.1 Harvest** the four banks into a permanent location.
- **A2.2 Extend** to cover all four target groups and every retired skill name.
- **A2.3 Build the runner.** There is none: the selfheal probe runner executes
  `cmd:`/`text:` strings per repair row, and skill-creator's `run_eval.py` tests
  one description in isolation rather than "which skill does a session open among
  ~83". Build or bend — the plan must say which.
- **A2.4 Make the majority MECHANICAL**: the group description contains the
  retired skill's trigger phrases · the index lists the part · the part exists ·
  ≤250 lines. Keep only a thin model-routing slice, run once per phase — routing
  evals are flaky and cost tokens.
- **A2.5 Baseline against today's 27**, per model (Haiku, Sonnet, Opus), and
  record it. Without the baseline "no worse than before" has no meaning, and f7b
  has no acceptance test.

# A3. Registry grain

- **A3.1 Register every file**, not just `SKILL.md`. The checker reads only a
  directory's `SKILL.md`, so the 191 part files on disk are invisible to rot and
  symbol drift.
- **A3.2 `parent_id`, part → head.** Without it nothing can answer "what state
  is this skill in as a whole", and retiring a head orphans its parts. Follow
  Kubernetes owner references: cascade on delete, with an explicit orphan option
  for a head that is superseded rather than retired. Precedence: **the part row
  wins**; the head row covers only `SKILL.md`. **"Delete" here means
  `invalid_at` propagation** — registry rows are soft-invalidated, never
  SQL-DELETEd, so the cascade lives in the retire/sweep path (head invalidated
  → parts invalidated in the same transaction), NOT in an `ON DELETE CASCADE`
  foreign key, which would never fire.
- **A3.3 A clock per part.** `running-infra/docker.md` rots when Docker ships,
  `postgres.md` when Postgres does. One date per group is a lie about both.
- **A3.4 The clock must tolerate content that cannot rot.** A part whose
  volatile facts are pointers to a live source never goes stale and must not be
  audited on a timer — so the clock is set per part at registration, not by a
  blanket default. The CONVERSION of those facts into pointers is content work
  and belongs to f7b §5; this phase only makes sure a pointer-only part can be
  recorded as clockless rather than forced into a 180-day cycle.

# A4. Three guards

- **A4.1 Size-cap scope.** `tests/test_skill_size_drift.py` covers the repo only
  and says so. It switches on over ~37,000 unchecked lines the moment they land,
  and 18 of 27 heads are already over the cap. This is why f7b splits before it
  moves.
- **A4.2 Link guard with ANCHORS.** Not merely "the file exists". MkDocs'
  validation tree is the checklist: `not_found`, **`anchors`**,
  `absolute_links`, `unrecognized_links`, strict mode halting the build. Anchors
  matter most — splitting a 2,756-line file renames headings wholesale, and a
  link to a section that no longer exists is exactly what this catches.
- **A4.3 Description-union guard.** Every retired skill name and its key trigger
  phrases must appear in some group's description. Silent trigger loss is the
  failure mode nothing else detects.

# A5. Commands have NO freshness regime — settled, split across two phases

Measured, live rows: `skill` 70 with 25 passports; **`command` 10 with 0
passports and 0 clocks.** A command is registered and repairable but never
checked for rot.

That matters because f7b moves THREE doing-skills into `commands/` —
`pre-mortem`, `tighten-types`, `try-except`. (`test-quality` is not a fourth:
its command already exists and only its knowledge half moves, f7b §4.) Moving
them naively repeats A1's defect in a second place.

The right answer is not to copy the skill regime across. **Knowledge rots from
outside; tools rot from inside.** `postgres-patterns` goes stale when Postgres
ships. `try-except` breaks when WE rename a flag or move a file. Comparing a
tool against vendor documentation proves nothing.

**Settled by the owner, 2026-08-18 — the work splits in two and only the first
half is in this phase:**

- **HERE: the record.** Give a command row a `verified_at` and a `rot_speed`,
  the same way a home skill gets one. It is the neighbouring branch of the code
  A1 already rewrites, so it is nearly free — and it means f7b's three migrated
  tools keep the passports they carry today (stamped 2026-08-04) instead of
  losing them at the move. This phase writes the place to record a check; it
  does not perform one.
- **LATER, `selfheal-f10 — estate lifecycle`: the check itself.** Deciding a
  command is broken means running what it depends on, and that needs a probe
  authored per command — thirteen of them, each with different supports
  (`/lint` leans on two CLI tools, `/e2e` on a test suite and a mock server,
  `/db-audit` on a live database) — plus a policy for the ones that cannot be
  probed cheaply. Its own design, not a bullet here.

Nothing regresses by waiting: **commands have never been checked** — all ten of
them today, thirteen once f7b lands — for the whole life of the machine. f7b does not create that hole, it
inherits it — and A5's record-keeping is what stops it deepening.

# A6. Two loose ends to settle before f7b can start

`test_skill_size_drift.py::test_no_model_invocation_flags` has an **empty**
allowlist and refuses `disable-model-invocation: true` anywhere under
`.claude/skills`, noting "a deliberate user-only skill gets an entry WITH an
owner note". The sibling design's decision 5 (doing-skills become commands)
sidesteps it, but the plan must state that rather than leave the collision
standing for whoever meets it next.

Also here, cheap and independent: **`skill-eval.sh` echoes 20,241 measured
characters into EVERY user prompt** — over a 40-turn session that exceeds every
SKILL.md combined. It dies naturally when `~/.claude/skills` empties (its glob
matches nothing), but edit it cleanly in-phase (door_hook, battery green). Its
`settings.json` registration is the owner's button — propose removal, never
touch.

# A7. Grill results — pressure-test record (Design session, 2026-08-18)

Pre-mortem framing ("three months later this failed — why"), red-team and
inversion, run against THIS doc after the three-reviewer second edition. Each
finding carries its disposition.

1. **A fourth probe bank was about to be lost** (found by re-measuring, not
   re-reading): `others/dry-skill-workspace/trigger-eval.json` — 20 more
   questions, same shape, in gitignored deletion-candidate space the earlier
   editions never counted. MITIGATED NOW: A2 corrected to four banks / eighty
   questions; harvest covers it.
2. **The migration script could hardcode a layout that does not exist yet.**
   A1.4's old-row → part mapping is f7b-time data; a script written now that
   guesses part names would be "tested" against its own guess. MITIGATED NOW:
   A1.4 states the mapping is an input file authored by f7b; f7a tests with a
   synthetic mapping.
3. **"Cascade on delete" invited a no-op FK.** Registry rows are
   soft-invalidated (`invalid_at`), never SQL-DELETEd — an `ON DELETE CASCADE`
   would never fire while reading as done. MITIGATED NOW: A3.2 pins the cascade
   to `invalid_at` propagation in the retire/sweep path.
4. **A1.1's selection switch could have opened a transition window** (f7a
   landed, f7b not yet) in which home skills fall out of the audit. VERIFIED
   SAFE on live data: the 24 home knowledge rows already carry
   `category='knowledge'` (22 of the 25 passports); the 3 passported `utility`
   rows are the doing-skills, which hold passports already — the passport queue
   skips them under either selection, and their future regime is A5 + f10.
   ACCEPTED with evidence, no change.
5. **A3.4's "clockless part" could have needed new machinery.** VERIFIED
   already present: `_ttl_days` (checker.py:157–163) returns `None` when
   `rot_speed` is NULL — registration merely needs to allow a NULL speed per
   part. ACCEPTED, no new mechanism.
6. **Part-precedence is an invisible invariant until coded.** "The part row
   wins; the head covers only `SKILL.md`" lives in prose; a naive checker edit
   double-audits a group or lets the head clock fire for content that moved to
   parts. DEFERRED TO PLAN as a named guard-test requirement: a head with parts
   yields no content-scope findings beyond its own `SKILL.md`.
7. **The description-union guard (A4.3) can go stale-green** if the
   retired-name list is a hardcoded copy instead of a registry read. DEFERRED
   TO PLAN: the guard's name list must come from one source of truth.
8. **Baseline cost (A2.5) rides the shared Max 20x rate limit**
   (`.claude/rules/claude-budget.md`) — 80 questions × 3 models is a one-time
   spend; the recurring regime stays mechanical by A2.4. ACCEPTED: run the
   baseline once, in-phase, outside the owner's working hours.

Inversion check: the failure-guaranteeing orderings are each blocked by an
explicit sequencing rule already in the doc — move-before-tooling (the phase
split itself), harvest-after-deletion (A2's "before anything is deleted"),
baseline-after-move (DoD 3 binds it to this phase). Prerequisite feasibility:
everything is local — one selfheal-DB migration (`parent_id`), no owner-side or
external setup, nothing to pre-confirm.

# A8. Self-review record

- Three independent reviewers (fresh-reader on executability · fact-checker on
  22 stripped claims · independent designer with the plan hidden) produced the
  second edition (`053b44a36`); an executor-lens self-review of the f7a/f7b
  pair fixed eight cross-document inconsistencies (`b39a46c18`).
- This Design session re-verified the load-bearing facts at source rather than
  trusting the doc: the three A1 code sites re-read (`checker.py:270`/`278`,
  `seed_estate.py::_project_skill_category`), the registry counts re-measured
  live (skill 70/25 passports · command 10/0 · `rot_ttl_days` unset
  everywhere), the 191 part files recounted, the probe banks re-enumerated —
  which is what surfaced grill finding 1.
- Signature-vs-prose: the columns the prose consumes (`verified_at`,
  `verified_version`, `rot_speed`, `rot_ttl_days`, `owner_pinned`,
  `invalid_at`) all exist in `artifacts` today; the one column the prose adds
  (`parent_id`) is declared as new in §New components. No section consumes a
  field no section declares.

# Definition of done

1. A repo knowledge skill gets a passport and a TTL clock — proven by a test
   that seeds one and watches the checker queue its audit.
2. Every part file is registered, carries `parent_id` and its own clock; part
   rows take precedence over the head row.
3. The probe bank exists, has a runner, and its baseline is recorded per model.
4. Three guards green: size (repo-wide), links (including anchors),
   description-union.
5. A command row can carry `verified_at` and a `rot_speed`, so f7b's three
   migrated tools keep the passports they hold today. The CHECK that fills them
   belongs to `selfheal-f10` and is explicitly out of scope here.
6. A6 is settled — the guard and the plan agree.
7. The passport migration script (A1.4) exists and is tested against a copy of
   the live registry, ready for f7b to run.

# Sources

All fetched 2026-08-18; re-read rather than trust — these are living documents.
The full table lives in the sibling design
(`2026-08-18-selfheal-f7b-skills-move-design.md` §Sources). The ones this phase
leans on:

- Kubernetes garbage collection (owner references, cascade, orphan, finalizers)
  — https://kubernetes.io/docs/concepts/architecture/garbage-collection/
- SLSA provenance (an attestation names its subject)
  — https://slsa.dev/spec/v1.0/provenance
- MkDocs configuration (what a link guard must cover)
  — https://www.mkdocs.org/user-guide/configuration/
- Anthropic skill authoring (evaluations before documentation)
  — https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices

Measured on this estate by command, not read anywhere: the three code sites in
A1, the passport counts in A1 and A5, the 191 part files in A3.1, the 18
over-cap heads in A4.1, the 20,241-character hook echo in A6.
