# selfheal-f8 — design (Part I: f8a Specs MOVE)

One design doc serves both f8 phases (owner 2026-08-20 «раздели на ровно два»). This
Part I is the FULL design of **f8a — Specs MOVE**. Part II (f8b — lifecycle senses) is
designed at its own Design stage after f8a closes and will be appended here; §7 fences
it off. Input: `docs/development/plans/2026-08-20-selfheal-f8-spec-lifecycle-research.md`
(adversarial verdict owner-accepted in full) + the backlog f8a row (owner requirements
2026-08-20). This doc dies at f8b's Post-work (the pair's last phase).

## 1. Problem

Context. The technical specs — the "consult BEFORE changing a feature" behaviour
truth — live in `docs/system/` (87 hand-authored files, 12,654 lines), outside the
instruction estate: no registry rows, no rot clocks, no repair leases
(`repair_queue.py` explicitly refuses `docs/system/**` — "not estate"). f8b cannot
build lifecycle senses for artifacts the machine cannot see or touch. The owner's
requirement (2026-08-20): specs move into a specs skill, `docs/system/` is DELETED
after, content moves VERBATIM with a mechanical proof, NO tombstones — the moving
commit rewrites every in-repo referrer in the same change.

Decision drivers (become §2 criteria):
- **Migration is where the phase dies** (adversarial verdict, top risk 1) — minimize
  hand-touched rewrites; prefer mechanical transforms with mechanical proofs.
- **Verbatim + 250-line cap in tension** — the park-wide size guard
  (`tests/test_skill_size_drift.py`, cap 250) bites ON ARRIVAL, so 14 oversized
  specs are carved BEFORE/DURING the move (f7b precedent: split-then-move), while
  the content proof must still hold per line.
- **Machine readers must keep working** — 12 test files, the dry generators and the
  reuse probe parse specs and dry output by path.
- **The estate lifecycle must engage on day one** — registry rows + rot clocks +
  standard TTL re-verification for every spec part (owner «верни судью… как и на
  других скилах»).
- **Shared-rate-limit frugality** — no LLM machinery in f8a beyond the deferred-out
  scope (`claude-budget.md`).

Success criteria (DoD, restated as §4.10): `docs/system/` gone; 87 specs live under
the specs skill verbatim-proven; full suite + `/lint` + dry gate green; `grep -rn
"docs/system"` returns zero lookup references (narration exemptions enumerated);
router triggers on the eval bank; registry rows per part with `category="spec"`,
SLOW clock and a baseline stamp.

Out of scope: everything in §7.

Scope corrections found at Design (Discover, 2026-08-20):
- The backlog said "15 specs over 250 lines" — the measured count of HAND-AUTHORED
  specs over 250 is **14** (the 15th was the generated `dry-registry.md`, 332 lines,
  which is re-homed, not carved). The 14, by size: `apps/lab/intake.md` 852 ·
  `tooling/selfheal.md` 705 · `apps/lab/general-board.md` 545 ·
  `apps/qa/claude-code-errors-and-compaction.md` 481 · `apps/qa/report.md` 412 ·
  `apps/potential/producer-dialog.md` 404 · `apps/visa/actions/photo-stamps.md` 359 ·
  `apps/visa/actions/pregnancy.md` 352 · `apps/visa/girls/cards-ukraine.md` 329 ·
  `libs/vision/vision-capture.md` 310 · `apps/lab/logging-events.md` 304 ·
  `apps/visa/architecture.md` 281 · `apps/potential/logging-events.md` 280 ·
  `apps/potential/llm-normalization.md` 262.
- The referrer census missed **7 production `.py` files** whose docstrings/comments
  cite spec paths (`apps/lab/features/board/panels.py` +
  `apps/potential/services/report/{detailed_rows,summary_tables}.py` +
  `apps/potential/services/report/templates/{__init__,detail,headers,summary}.py`)
  — citation-only, zero runtime reads; they join the rewrite sweep.
- dry writes THREE generated artifacts into `docs/system` (not one): `dry-symbols/`
  (7 shards), `dry-registry.md`, `FEATURES.md` — and additionally READS the spec
  corpus as INPUT (`tooling/dry/features/build_feature_index.py` and
  `tooling/dry/probe/sources/features.py::_SPEC_BASES`). The re-homing prerequisite
  covers the three outputs; the two spec-readers are repointed by the move commit.
- Research open question #9 (prod generator coupling) is CLOSED with evidence: the
  docs-reading generator `scripts/setup_qa_assistant.sh` exists only on `main`'s
  pre-restructure tree; on `master` the brains ship as committed `ai/**`,
  `.dockerignore` excludes `docs`, `scripts` AND `.claude` from the image, and
  `deployment/CLEANUP-ON-DEPLOY.md` documents the no-build-script era. A big-bang
  merge replaces `main`'s tree wholesale — deleting `docs/system` on master breaks
  no prod generation, and specs under `.claude/skills` never reach prod brains.

## 2. Decision

The owner fixed the WHAT (move + delete + verbatim + carve + no tombstones). The
design freedom is the target layout, the dry re-home destination, and the commit
topology.

### 2.1 Target layout — three options, weighted matrix

Options:
- **(A) ONE nested skill** — `.claude/skills/specs/` mirroring the old tree:
  `specs/apps/<proj>/…`, `specs/libs/…`, `specs/tooling/…`; one `SKILL.md` router.
- **(B) Per-project skills** — `specs-lab/`, `specs-potential/`, … (~9 heads).
- **(C) One flat skill** — f7b style, flat files with `<proj>-` prefixes.

Criteria and weights (sum 100), set before scoring: mechanical-rewrite fit — how
close the referrer sweep is to a pure prefix substitution (40, the top adversarial
risk); session context cost — how many head descriptions every session carries (20);
routing/trigger quality (20); registry + lifecycle fit for f8b (10);
scalability of the layout as specs multiply (10).

| Criterion (weight) | A nested | B per-proj | C flat |
|---|---|---|---|
| Mechanical rewrite fit (40) | 5 | 3 | 2 |
| Session context cost (20) | 5 | 2 | 5 |
| Routing/trigger (20) | 4 | 5 | 4 |
| Registry/lifecycle fit (10) | 5 | 4 | 5 |
| Scalability (10) | 4 | 4 | 2 |
| **Total** | **470** | **320** | **330** |

**Chosen: (A) one nested `specs` skill.** The dominant criterion decides alone: with
the tree preserved, EVERY path reference — external referrers, internal cross-refs
(all backtick prose; measured zero markdown links in the corpus), test constants —
rewrites as the literal prefix substitution `docs/system/` →
`.claude/skills/specs/`, and `git mv` of whole directories keeps history and
structure. Sensitivity: no plausible re-weighting makes B or C win while
"migration is the risk" stays true. Nesting is proven safe: the size guard walks
`iter_repo_files` recursively (`test_the_size_walk_reaches_nested_parts`), and the
registry seeder registers parts via `head_dir.rglob("*.md")`
(`seed_estate.py::_part_seeds`). The owner's own consolidation precedent (2026-07-19:
"монорепо = один проект → всё в одну папку, индекс + дробление по доменам") points
the same way.

### 2.2 dry generated-output re-home — chosen: `tooling/dry/generated/`

Two options: a `tooling/dry/generated/` dir vs a fresh `docs/generated/` tree.
Chosen: `tooling/dry/generated/{dry-registry.md, FEATURES.md, dry-symbols/}` —
"tools live in the tools' home" (CLAUDE.md), the generators/baselines already live
under `tooling/dry/`, and the name states the do-not-hand-edit contract. Basenames
stay IDENTICAL so this rewrite is also a pure prefix substitution. `.dockerignore`
already excludes `tooling` (dev-only artifacts — correct). Generated output must NOT
land inside `.claude/skills/` — the seeder would register every generated shard as a
skill part (rglob), which the owner's census universe explicitly excludes.

### 2.3 Commit topology — chosen: one prerequisite commit + ONE atomic move commit

The owner's no-tombstone requirement is verbatim "the moving/deleting commit
rewrites ALL in-repo referrers in the same change" — so the move is ONE commit:
mv + carve + router + all referrer rewrites + `docs/system` deletion + guard
updates. The doors-table "own commit" convention for rule edits bends to this newer,
explicit owner requirement; the zero-context wording reader still runs on the rule/
CLAUDE.md wording before that commit. The dry re-home is its own PRECEDING commit
(independent, separately revertable, leaves every gate green). Registry seeding
changes follow in a third commit. Revert story: each commit reverts as a unit.
f7b's six-commit split is NOT copied: its groups had disjoint referrers; spec
referrers (rules, dev-skills, CLAUDE.md) span areas, so per-area commits would
leave dangling windows the owner's requirement forbids.

## New components/concepts

Probe run (dry §4 zone-scope carve-out; the phase's zone is the estate —
`.claude/skills`, `tooling`, `tests`; the only `apps/`+`libs/` touches are
docstring path-string rewrites, no component proposed there; all card shards were
still read in full):

```
uv run python -m tooling.dry.probe.reuse_probe "specs skill router; spec part carve
move; generated symbols index re-home; feature index build; registry artifact
category spec; structure drift-lock test; trigger eval harness; verbatim move proof"
--area tooling --area tests
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols == (7 of 1035 raw — nearest: FileCategory, SpeakerRole,
create_text_input_llm_router — none a neighbour of a docs migration)
== similar FEATURES == (7 of 31 raw — the spec files themselves)
== duplicate families in your area ==
families in your area: 0 (repo total: 22)
```

Reuse verdict: compose existing components — the move rides `git mv` +
`/prove-pure-move` (md mode) + f7b norms N2/N3 (git history `350b367d9..9453c7711`);
the re-home extends the existing generators `tooling/dry/registry/build_registry.py`
· `tooling/dry/symbols/build_symbols.py` · `tooling/dry/features/build_feature_index.py`
(output-path constants only); registry rows come from the existing
`tooling/selfheal/seed_estate.py::_part_seeds` sweep (one category branch + a part
rot-speed argument added); guards extend `tests/test_skill_size_drift.py` (already
park-wide, zero edits) and `tests/test_skill_parts_shape.py` (`_GROUPS` gains
`specs`). No new apps/libs component; the only NEW artifacts are the `specs` skill
router page, one structure drift-lock replacing `test_docs_system_structure.py`'s
docs/system half, and a gitignored trigger-eval scratch harness (f7b method,
repair 1225: skill-creator's own run_eval is blind to existing skills).

## 3. Changes — overview

Present to the OWNER first ("anything missing?"); §4 numbers match.

| № | What changes | Files (owners) |
|---|---|---|
| 1 | dry re-home (PREREQUISITE, own commit): 3 generated artifacts move to `tooling/dry/generated/`; writers + readers + gate + citations repointed; regenerated at new home | `build_registry.py` · `build_symbols.py` · `build_feature_index.py` (output paths) · `probe/sources/registry.py` · `check.sh` · `tooling/dry/README.md` · `.claude/skills/{dry,dev-plan,dev-design}` · `.claude/hooks/require-selfverify.sh` (battery re-run + config re-stamp) · 6 `tests/tooling/dry/*` files |
| 2 | The MOVE (one atomic commit): `git mv` 87 specs → `.claude/skills/specs/{apps,libs,tooling}/**`, tree preserved | whole `docs/system/{apps,libs,tooling}` |
| 3 | The CARVE (same commit): 14 over-250 specs split into ≤250 parts by line-range extraction; split maps authored at Plan; carve prefers the layered cut (mechanical enumerations vs decision prose) where the file's structure allows | the 14 files of §1 |
| 4 | `specs/SKILL.md` router: frontmatter + consult-before-changing description + grouped per-project index of every part; skill-creator used for structure/description only | new `.claude/skills/specs/SKILL.md` |
| 5 | Referrer sweep (same commit): every in-repo `docs/system` reference rewritten to the new home; `docs/system/` deleted; repair 1319's two rule lies (`handlers.md` checklist spec home, `logging.md` §8 registry home) fixed to the true new paths | `CLAUDE.md` · rules `dependency-injection.md`/`handlers.md`/`logging.md` · skills `dev-execute`/`dev-post-work`/`dev-hand-off`/`harden-skill/spec-template.md` · command `process-retro.md` · 7 `.py` docstrings · internal cross-refs in moved specs · living docs (`2026-07-02-conduit-0-foundation-design.md`, 2 hand-offs) · `repair_queue.py` comments |
| 6 | Machine-reader repoints (same commit): dry spec-readers switch input roots to the skill; FEATURES.md regenerated; the two logging-events enumeration tests read the moved (possibly carved) spec | `build_feature_index.py` (input) · `probe/sources/features.py::_SPEC_BASES` · `tests/apps/{lab,potential}/test_logging_events.py` · `tests/tooling/selfheal/engine/test_repair_queue.py` fixtures |
| 7 | Guard updates (same commit): docs/system structure lock replaced by a specs-skill lock + `not exists`; router↔disk parity guard (f7b precedent); `specs` joins `test_skill_parts_shape._GROUPS` | `tests/libs/docs/test_docs_system_structure.py` (reworked) · new parity test · `tests/test_skill_parts_shape.py` |
| 8 | Verbatim proof: `/prove-pure-move <baseline> md` over the move; sanctioned `>` lines checked against a list GENERATED from the split maps (Contents lists, tail H1s, router), not eyeballed | proof run recorded in commit message + ledger |
| 9 | Registry entry (third commit): `seed_estate.py` — `specs` → `category="spec"`, head+parts `RotSpeed.SLOW`; one-time baseline `verified_at` stamp script (f7b `migrate_passports` precedent); seeder tests extended | `tooling/selfheal/seed_estate.py` · `tests/tooling/selfheal/*` · one-off stamp script |
| 10 | Trigger-eval harness (gitignored scratch, deleted at close): question bank from real spec topics, router triggering measured before/after the CLAUDE.md repoint; numbers to ledger/hand-off | `others/f8a/trigger_eval.py` + bank |

Process wrapping: harden marker before any estate write; zero-context wording
reader on the rule + `CLAUDE.md` wording before the move commit; selfheal journal
rows (incl. closing repair 1319) at finish.

## 4. Detail

### 4.1 Target tree and naming (changes 2, 4)

```
.claude/skills/specs/
  SKILL.md                  # router (frontmatter lives ONLY here)
  apps/<proj>/…             # verbatim subtree, incl. apps/call, apps/visa
  libs/…                    # literal libs mirror, as today
  tooling/…                 # selfheal + tg-rooms-mcp specs (carved where over cap)
```

Basenames and directory names stay EXACTLY as in `docs/system` (incl. `apps/call`
vs the code's `apps/call_bot`, and `apps/visa` whose bot lives outside this repo —
they move verbatim like everything; the router labels visa "external bot"). Carved
parts follow f7b N6 naming: children inherit the parent stem
(`intake.md` → `intake.md` + `intake-<domain>.md`, first part keeps the name so
most citations survive unchanged). Parts carry NO frontmatter
(`test_skill_parts_carry_no_frontmatter` is park-wide). Cross-spec references stay
backtick prose paths (measured: the corpus has ZERO markdown links today), so the
part-link ban never fires. Every reference inside moved content is rewritten to the
full new path (`.claude/skills/specs/…`) — same rule as f7b N3.2.

### 4.2 Verbatim mechanics and permitted changes (changes 3, 8)

f7b norms adopted verbatim from git history (`3b0199e2b`, `263ae7254`,
`9453c7711` — the plan file itself is deleted; git log is the archive):
- **N2**: `git mv` first (history follows), then carve TAILS by line-range
  extraction (`sed -n 'A,Bp'`), never by retyping through Write. Write/Edit stay
  the tools for AUTHORED content only: the router, the guards, surgical repoints.
- **Permitted content changes — the CLOSED list** (everything else noticed while
  packing is journalled, never fixed in-flight): (1) path-string rewrite of moved
  references (prefix substitution); (2) `## Contents` insertion for parts over 100
  lines, GENERATED from the part's own H2s; a pre-existing TOC in a cut source is
  REPLACED; (3) a tail part opens with one authored H1. f7b's N4 (volatile-fact →
  pointer conversion) is deliberately NOT adopted — f8a keeps the move minimal;
  conversion happens organically when TTL repairs fire (the fixer prompt already
  prefers it, `launchers.py::FRESHNESS_CLASSES`).
- **Proof**: `/prove-pure-move <pre-phase-sha> md`. Improvement over f7b's eyeball:
  the Plan's split maps mechanically determine every sanctioned `>` line (each
  Contents block, each tail H1, the router file, the rewritten path strings), so
  Execute diffs the proof's `<`/`>` set against a GENERATED expectation list;
  a nonempty remainder fails the task. At ~130 parts an eyeball is where a silent
  edit hides.

### 4.3 The carve (change 3; split maps at Plan)

Only the 14 over-250 files are carved; the other 73 move 1:1. Cut rules for Plan:
cuts at H2 boundaries; each part ≤250 (aim ≤200 for headroom — f7b norm N11);
prefer the LAYERED cut where the file's structure allows — mechanical enumerations
(symbol lists, event tables, DI wiring) separate from decision prose (owner
rulings, external contracts) — so f8b's generated-vs-hand-authored split lands on
pre-shaped parts; f8a does NOT build any generator for them. Files that machines
parse (§4.4) get their parsed surface kept in ONE part, or the reader repointed to
the parts, decided per file in the Plan split map.

### 4.4 Machine readers (change 6 — enumerated, each with its fate)

- `tests/apps/lab/test_logging_events.py` (`_LOGGING_EVENTS = Path(...)`) and
  `tests/apps/potential/test_logging_events.py` (`_DOC`) — parse the two
  logging-events specs, BOTH over 250 and carved: repoint constants; if the event
  table spans parts, the test globs the part family (Plan decides per split map).
- `tooling/dry/features/build_feature_index.py` — input roots become
  `.claude/skills/specs/apps` + `…/libs` (row unit stays "spec file"; carved parts
  each carry an H1 per N3.3, so the index grows to ~110 rows — accepted; the
  generated index lives at `tooling/dry/generated/FEATURES.md` after change 1).
- `tooling/dry/probe/sources/features.py::_SPEC_BASES` — same two new roots.
- `tests/tooling/selfheal/engine/test_repair_queue.py` + `repair_queue.py`
  comments — the "docs/system/** is never granted: not estate" carve-out becomes
  obsolete (specs BECOME estate under `door_skill`); comments and fixtures are
  rewritten to say so. Verified: the exclusion lives in comments/docstrings and
  test fixture strings, not in a runtime deny-list.
- The checker's cited-path sweep (`checker.py::scan_artifact`) starts covering
  every spec automatically once rows exist — the first mechanical drift tier
  (cited file exists) turns ON as a side effect of the move. Plan runs a pre-move
  inventory (the checker's `cited_paths` over the corpus) to MEASURE how many
  stale citations the first Saturday will find; stale citations are inherited rot
  — journalled, never silently absorbed and never mass-fixed in-flight
  (`selfheal.md` §Inherited RED).

### 4.5 Referrer sweep (change 5 — count and rule)

Repo-wide `grep -rln "docs/system"` (excluding `docs/system` itself and `others/`)
measured 2026-08-20: **47 files**, by name —
7 production `.py` (docstrings/comments; named in §1) ·
1 hook (`require-selfverify.sh`, message text; handled in change 1 with its
battery) · 1 command (`process-retro.md`) · 1 root `CLAUDE.md` · 1 rule
(`dependency-injection.md`) · 7 skill files (`dev-design` · `dev-execute` ·
`dev-hand-off` · `dev-plan` · `dev-post-work` · `dry` ·
`harden-skill/spec-template.md`) · 12 test files
(`tests/apps/lab/features/board/test_render.py` ·
`tests/apps/lab/test_logging_events.py` ·
`tests/apps/potential/test_logging_events.py` ·
`tests/libs/docs/test_docs_system_structure.py` ·
`tests/libs/docs/test_manager_skills_english_only.py` ·
`tests/tooling/dry/test_{build_symbols,check_sh,feature_index,gate_wiring_drift,registry_drift,reuse_probe}.py` ·
`tests/tooling/selfheal/engine/test_repair_queue.py`) · 9 `docs/development`
files (`backlog.md` · `handoff/owner-console-k1.md` ·
`handoff/selfheal-f10-estate-lifecycle.md` · plans `conduit-0-foundation` ·
`dry-tooling` · `tooling-dry` · `dry-4-research-brief` · `selfopt-bootstrap` ·
the f8 research doc) · 7 `tooling/dry` files (`check.sh` ·
`features/build_feature_index.py` · `probe/sources/features.py` ·
`probe/sources/registry.py` · `README.md` · `registry/build_registry.py` ·
`symbols/build_symbols.py`) · 1 `tooling/selfheal` file (`engine/repair_queue.py`).
PLUS 20 files INSIDE `docs/system` whose internal cross-refs rewrite with the move
(prefix substitution, §4.1). Two more rewrite sites cite paths that never existed
(the repair-1319 lies): `handlers.md`'s checklist names
`docs/<project>/<name>.md` and `logging.md` §8 names
`docs/<project>/logging-events.md` — both rewrite to the true new paths.
Rewrite rule: a reference a future reader would FOLLOW
is rewritten to the new path. NARRATION of the old path in the f8 research doc and
the f8a/f8b backlog rows (text describing this very migration) is exempt — those
rows/docs die with their phases; the exemption list is enumerated in the Plan so
the DoD grep has an auditable allowlist.
`CLAUDE.md`'s "Where to find things" line
becomes: behaviour truth = the `specs` skill (path named explicitly — the pointer
must not depend on trigger quality).

### 4.6 Router + trigger (changes 4, 10)

`specs/SKILL.md`: frontmatter (`name: specs`; description written for the real
trigger moment — "before changing/designing any feature's behaviour, consult its
spec here") + a grouped index: one line per part (path + the spec's H1), grouped
per project, `libs`, `tooling`. ~130 lines; contingency if it outgrows 250:
per-project index parts (`apps/lab/index.md` …) with SKILL.md routing to them.
skill-creator is used ONLY for structure/description review (owner scope ruling;
its run_eval is blind to existing skills — repair 1225). Measurement: rebuild the
f7b-method harness as `others/f8a/trigger_eval.py` (gitignored, deleted at close;
method from git history + memory — baseline shape "N-of-8 banks"): a bank of ~10
real questions a session would ask before touching a feature ("how does lab intake
decide a slot?", "what closes an obzvon card?"), run before (CLAUDE.md path line
only) and after (skill + line), numbers recorded in ledger + hand-off. A
router↔disk parity guard (f7b post-work precedent) asserts every part file is
listed and every listed part exists.

### 4.7 Registry entry and clocks (change 9)

`seed_estate.py`: `_project_skill_category` gains an explicit `"specs"` → `"spec"`
branch; the head seed and (via a new optional `rot_speed` argument to
`_part_seeds`, used only by the specs head) every part seed carry
`RotSpeed.SLOW`. Consequences, verified against the code: `category="spec"` keeps
all ~130 rows OUT of the first-passport audit queue
(`checker.py::wants_passport_audit` is knowledge-only) — no Saturday flood; the
TTL tier (`scan_artifact` verified_at+ttl branch, slow = `DEFAULT_TTL_DAYS`)
engages only with a stamp, so a ONE-TIME script (f7b `migrate_passports.py`
precedent) stamps `verified_at` = the move date on every spec row, recorded in
`meta` as "migration baseline, not an LLM verification". The upsert's COALESCE
semantics (`store.py::_UPSERT_ARTIFACT`) preserve both the stamp and the clock
across weekly refreshes. Net effect: standard registry treatment from day one —
rot clock running, first LLM re-verification arriving at TTL expiry, spread across
Saturdays exactly like every other artifact (owner's ruling); `GRACE_DAYS` gives a
2-week quiet window before the first cited-path sweep.

### 4.8 Guards (change 7)

- `tests/libs/docs/test_docs_system_structure.py`: the docs/system half is REPLACED
  by assertions that `.claude/skills/specs/{apps,libs,tooling}` exist, that
  `docs/system` does NOT, and that `docs/` holds only `development` (+ gitignored
  `compact-snapshots`); the `ai/` relocation locks in that file stay untouched.
- New parity guard (may live in the same file): router↔disk (each part listed in
  `SKILL.md`, each listed path exists) — the f7b post-work guard class.
- `tests/test_skill_parts_shape.py::_GROUPS` gains `"specs"`: >100-line parts carry
  Contents (N3.2 generates them), parts never markdown-link parts (corpus has zero
  links — holds by construction).
- `tests/test_skill_size_drift.py` needs NO edit — park-wide by construction; it is
  the reason carving precedes arrival.

### 4.9 Doors, gates, process wrapping

Everything this phase edits is door-covered for a cycle stage: skills + commands
(`door_skill`/`door_command` open), rules + root CLAUDE.md (rules-gate; wording
reader MANDATORY before the commit), the hook message (battery-gated —
`require-selfverify.sh` has manifest coverage; its battery re-runs green in change
1's commit + `.claude/approved-config.sha256` re-stamp), `tooling/**`
(`door_tool` open; `tooling/selfheal` is machine-excluded but open to a HUMAN
cycle phase — this is one). Harden marker precedes estate writes. Subagents: only
the sanctioned ones (wording reader; skill-creator structure pass counts as a
skill-edit assist at Execute — PERMITTED per the doors table).

### 4.10 DoD (all mechanical)

1. `docs/system/` absent; structure lock green.
2. `/prove-pure-move <baseline> md` remainder EMPTY after subtracting the
   generated expectation list (§4.2).
3. Full `uv run pytest tests/` green (all 12 repointed test files included);
   `/lint` clean; `bash tooling/dry/check.sh` green end-to-end at the new homes.
4. DoD grep: `git grep -n "docs/system"` hits ONLY the enumerated narration
   exemptions.
5. Trigger-eval numbers recorded; router parity guard green.
6. Registry (after seeder run): one row per part, `category="spec"`,
   `rot_speed=slow`, baseline `verified_at`; count matches disk.
7. Journal rows written (incl. closing repair 1319); owner findings table in chat.

## 5. Grill results (pre-mortem, design-grill mode + red-team)

"Three months later f8a failed — why":
1. **A carve broke a machine reader** (logging-events tests parse a table that got
   split). Mitigation: §4.4 enumerates every reader; each split map names its
   readers and their fate; the full suite runs before the single move commit lands.
2. **Sessions stopped consulting specs** — the CLAUDE.md line was replaced by a
   trigger that under-fires (f7b measured haiku 60% / sonnet 89% trigger rates on
   knowledge groups). Mitigation: CLAUDE.md KEEPS an explicit path pointer to the
   specs skill (not trigger-dependent) + the §4.6 eval with recorded numbers;
   residual risk accepted — behaviour identical to today's (a path line in
   CLAUDE.md), so no regression is possible, only upside from the trigger.
3. **A silent edit hid inside 130 sanctioned `>` lines** during the eyeball of the
   move proof. Mitigation: the §4.2 generated expectation list replaces the eyeball
   — the remainder must be EMPTY, which is machine-checkable.
4. **The atomic commit half-landed** (interrupted mid-mv, dirty tree confusion).
   Mitigation: Execute drives the move from a Plan-generated script (mv + carve
   ranges), idempotent from a clean tree; any interruption = `git checkout . &&
   git clean -fd -- .claude/skills/specs docs/system` and re-run; nothing commits
   until the suite + proof are green.
5. **The first Saturday floods with spec findings** (stale citations in 87 specs
   enter the cited-path sweep). Mitigation: Plan MEASURES the volume pre-move
   (§4.4); findings are legitimate rot (journalled inherited-RED, not absorbed);
   `GRACE_DAYS=14` + the run's own repair caps (12/run) pace the intake; and
   `category="spec"` keeps the passport-audit queue closed (§4.7).
6. **Registry stamp dishonesty** — baseline `verified_at` claims verification that
   never happened, and f8b's git-sha tier later anchors on it. Mitigation: the
   stamp's `meta` marks it a migration baseline; f8b's changed-since sha is
   recorded separately in `artifacts.meta` at its own phase; accepted trade — the
   alternative (NULL) leaves specs OFF the freshness regime entirely, which
   contradicts the owner's "from day one".
7. **Inversion check**: guaranteed failure = carving by retyping (forbidden, N2) ·
   moving before carving (size guard reds ~4,600 lines on arrival — f7b's lesson) ·
   per-area commits with cross-area referrers (dangling windows — §2.3 forbids) ·
   generated output inside the skill tree (seeder registers junk — §2.2 forbids).
8. **Prerequisite feasibility**: no owner-side/external setup exists in f8a; the
   one external coupling (prod generator) is closed with evidence in §1. The only
   owner action is design approval itself.

## 6. Self-review

Pass recorded 2026-08-20 (author, main context): checked duplication (none — each
referrer class handled once, in one numbered change), contradiction between §2.3
(one commit) and §4.9 doors ("own commit" convention — resolved explicitly in
§2.3), signature-vs-prose (no typed signatures introduced; the one API touched —
`_part_seeds` — gains an optional argument stated where consumed, §4.7), scope
(f8a alone; carve maps deferred to Plan by design), unproven assumptions (each
load-bearing fact re-verified at source this session: `.dockerignore` lines 49/59 ·
`wants_passport_audit` knowledge-only predicate · upsert COALESCE · rglob part
seeding · zero md links in corpus · 14-not-15 over-cap count · 47-file referrer
census · f7b norms from git history). Fixed inline: §4.5 originally restated the
backlog's stale "~50 sites", then miscounted the measured census as 41/11 — both
replaced with the by-name 47-file / 12-test enumeration (the "counts need names"
rule, repair 1219).

## 7. Out of scope (Part II fence + deferrals)

- **f8b — everything sensing**: the census + unit denominator, cited-SYMBOL tier,
  git-sha changed-since tier, moved-candidates counter, death lifecycle
  (mark → grace → owner-signed delete), sensor extension to all registry skills,
  research open questions #1/#3/#7/#8/#10. f8b is designed AFTER f8a closes, into
  this same doc.
- The weekly LLM drift judge — deferred out of f8 entirely (owner-accepted
  verdict); only the standard TTL re-verification (§4.7) ships.
- N4 pointer conversion of volatile facts inside specs (§4.2).
- Writing MISSING specs, fixing spec content, layered-spec GENERATORS — f8b+.
- `ai/**` manager skills, memory files, `docs/development` lifecycle — untouched.
- Deploy/`main` — nothing here deploys; the big-bang analysis in §1 is evidence,
  not action.
