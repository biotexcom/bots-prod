# selfheal — the estate ruler (auto-loads every session)

**The order.** Tripping over a broken instruction is an ESTATE DEFECT, not bad luck: repair it
through an open door, or journal it to the selfheal DB — never walk past silently. After
significant work, self-review with fresh eyes (principle 9). Never grade your own repair.

## The ruler — 10 principles (what "broken" means)
1. **LIE** — an instruction contradicts reality (file gone, API changed, version stale).
2. **CONTRADICTION** — two rules/skills disagree about one thing.
3. **NAKED PROMISE** — always/never/MUST with no guard test behind it.
4. **DEAD** — an artifact nothing invokes; an orphan with no home or trigger.
5. **REPEAT** — third time searching or doing the same thing → the knowledge lacks a home.
6. **BLOAT** — oversized file, duplication, knowledge at the wrong address.
7. **FRICTION** — a gate false-fires or a step is habitually skipped → the instruction is defective, not the people.
8. **ROT** — an artifact's passport is older than its rot clock.
9. **SELF-REVIEW** — after significant work: what did I miss · what did I do twice · what could be simpler · where did time leak.
10. **KNOWLEDGE HOLE** — repeated lookups of the same fact → it needs a home (skill/card).
   Live official-doc fetches (context7, Anthropic docs) are EXCLUDED — library truth stays
   live-fetched, never baked into a skill.

Three detection channels: collision during normal work (primary) · self-review after work ·
the Saturday sweep. NOTHING scans in the background of a normal session.

## Doors — may I repair this myself?
| Category | Door |
|---|---|
| Skills (`door_skill`) · commands (`door_command`) · packages (`door_package`) | **OPEN** — write-gate hook proven |
| Pure text moves (verbatim, no rewording) | **OPEN** — `/prove-pure-move` verbatim proof |
| Rules `.claude/rules/*` (dev, `door_rule`) | **OPEN — rules-gate live** (guard: `rules-gate.sh` + `battery-c`); an edit adding a promise must carry/keep a green guard test, journal, own commit — owner veto is post-hoc. **Wording check (owner 2026-07-27):** EVERY rule edit (typo-class included), in the editing session itself as the last step before `git commit`, dispatches a FRESH zero-context reader SUBAGENT («что двусмысленно?»); its ambiguity findings are fixed by the editing session (never by the reader), then committed — the gate checks form, the reader checks that future sessions read it ONE way |
| Root `CLAUDE.md` (dev, `door_claude_md`) | **OPEN — rules-gate live** (ф5: `rules-gate.sh` extended to root CLAUDE.md; shape guard `tests/test_selfheal_guards.py::test_claude_md_rewrite_shape`); a promise-adding edit must carry/keep a green guard, journal, own commit — owner veto is post-hoc. The wording check in the row above applies HERE TOO: every edit, typo-class included |
| Prod brains (`ai/**`, `door_brain`) — this covers every PROD rule and skill too | per surface: open once its frozen probe bank exists; today propose-only |
| Memory (`door_memory`) | **CLOSED** — the owner's own notes |
| Hooks `.claude/hooks/*` (`door_hook`) | **OPEN — battery-gated:** the hook's manifest battery must run green in the same change; a red one reverts it; re-stamp `.claude/approved-config.sha256`; journal + own commit. And, when the MACHINE repairs it (the Saturday engine, never a live session), shadow-laddered: the fixed candidate rides `shadow → warn → enforce` on real traffic while the OLD hook keeps deciding, and only the enforce swap lets the candidate decide anything (`process.md` §Hard boundaries — LIVE-FIRE). OPEN covers the hook's CONTENT only. WIRING — which script `settings.json` registers, for which event — is the `settings.json` row below, so a hook can be repaired but never added, removed or re-pointed. The gate scripts that verify OTHER doors (`rules-gate.sh`, `selfheal-write-gate.sh`, `require-harden-marker.sh`) are hooks like any other, but a session must never repair the gate that is checking its own edit in the same change — that is the verify-the-verifier rule below, one level down |
| Machine-auxiliary tooling `tooling/**` (`door_tool`) | **OPEN** (owner 2026-08-03). The artifact registry (the `artifacts` table, rebuilt by `tooling/selfheal/seed_estate.py` at every run's estate refresh) auto-seeds ONE artifact per top-level dir under `tooling/` (e.g. `tooling/dry`) — a NEW dir joins on the next run, no click needed — EXCEPT `tooling/selfheal/**`, which the seeder never registers: the machine must not repair its own engine or judges (the same verify-the-verifier principle as the `settings.json` row below). No other door reaches these paths: `door_package` gates installed plugin packages (the `package:*` rows), never `tooling/` |
| `settings.json` (NO door) | **CLOSED FOREVER — owner button.** It defines what an autonomous session may write at all; the verify-the-verifier chain must end outside the machine |

`state` is the SOURCE OF TRUTH for door values; this table mirrors it, drift-locked to its
keys (`test_selfheal_guards.py::test_doors_table_matches_the_state_keys`).

## Circuit breaker — the machine stops itself
Before ANY repair, read `state.doors` in the selfheal DB (`psql -d selfheal`). If it is `closed`, you only journal proposals — as if every door were shut. It closes on ONE leg — the code still calls it `breaker_leg_b`, a name kept from when a `leg_a` (the planted decoy, retired below) existed alongside it: **≥3 quality failures**, counted by WHEN the failure was recorded: repairs whose revert or `recurred` stamp landed inside the trailing 7 days, however old the repair itself is. The leg is COMPUTED, not remembered — every run's close-out calls `tooling/selfheal/retro.py::breaker_leg_b`, records the count as the `breaker_leg_b_count` metric, and closes the doors itself at the threshold, naming the counted repair ids in the reason. FOUR values of a repair's `repair_class` are CARVED OUT: a `recurred` stamp on one of them does not count, because in each case the stamp does not mean the repair failed. A recurrence of `skill_content_stale` or of `rot_ttl_expired` does not count because the world moved and the repair did not fail (owner's fact-rot ruling, 2026-08-11). A recurrence of `rot_symbol_drift` does not count because that class's stamp is wrong in both directions — it fires when nothing recurred, and cannot fire when something did. A recurrence of `retro_cluster` does not count because `retro_cluster` is a PROVENANCE label — «the retro merged several findings into this row» — so a second cluster written against the same artifact stamps the older row `recurred` while saying nothing whatever about any defect: the stamp is a FALSE POSITIVE about repair quality (run 80 wrote two of them, and they were two thirds of a doors-closing trip). A REVERT always counts, whatever the repair's `repair_class` is — so a genuine quality failure in any carved-out class still reaches the breaker through its revert. (Drift-locked to the code's own carve-out list: `tests/test_selfheal_guards.py::test_breaker_leg_b_numbers_match_the_code`.) **TWO OTHER LEGS ONCE EXISTED AND ARE RETIRED (owner 2026-08-17)** — do not rebuild either without his word. The PLANTED DECOY (a deliberately empty repair, to catch a verifier that green-lights nothing) never once caught a soft verifier in 8 runs; instead four consecutive «fake» defects turned out to be REAL, which is mutation testing's equivalent-mutant problem seen from the other side — a passed decoy said nothing about the judge. The JUDGE CANARY (one settled refusal replayed to the judge, a green reading as drift) shut the doors three times, every time on a CORRECT verdict, for three different reasons: a refusal caused by a failing probe (run 83), the same class voiced by the judge (run 89), and a prescription describing a STATE that the tree already satisfied, so the live judge answered about the diff and the replay judge about the world (run 90). Judging a judge needs a labelled bank and repeated sampling, not one replayed case; and Google SRE's rule — a signal never used for its purpose is a candidate for removal, and an automatic drastic action on a noisy signal is a red flag — applies to both. `status='decoy'` stays a readable HISTORIC status (`tooling/selfheal/db/migrations/005`), never written again. Guard: `tests/test_selfheal_guards.py::test_the_breaker_has_exactly_one_leg`. **REOPENING THE DOORS is the OWNER's alone** (this sentence is about `state.doors`, not about the retired legs above) — he says so in any session, and who reopened when is recorded.

**SCOPE — the breaker binds REPAIRS, never the dev cycle (owner 2026-07-24, `repair 146`).** `doors=closed` stops the self-repair machine: estate fixes, `harden-skill` work, Saturday-run repairs. It does NOT stop a Design/Plan/Execute/Post-work stage from shipping its own approved deliverable — including a rules or `CLAUDE.md` edit its design already contains. A cycle stage meeting a closed breaker ships through the normal door contract (marker + guard + own commit + journal) and does NOT ask. Cost of the old ambiguity: fix-1 Execute stopped on a one-line, fully-guarded `architecture.md` edit and spent an owner hour proving it was allowed (guard: `tests/test_selfheal_guards.py::test_breaker_scope_is_stated`).

## In the moment — classify first, then pick a tier
Classify the failure BEFORE choosing what to do: **transient** (retry, nothing to repair) · **broken-but-avoidable** (work around now, journal it) · **broken-and-blocking** (the only class that justifies pausing). Cap repair attempts at 2, then demote to workaround + journal.
- **Tier 1 — on the spot:** only when it blocks, or the fix is trivial — **≤5 min AND ≤3 files
  AND only artifacts already in hand**. Finish the current step cleanly first.
- **Tier 2 — background:** door open, non-blocking, ≤~30 min, no file overlap with your edits.
  A helper agent works in its OWN worktree and must have a machine-checkable done-condition
  (a test/probe goes green) — otherwise it is Tier 3.
- **Tier 3 — journal:** everything big, cross-cutting, door-closed or over budget.
- **Inherited RED** — when a stage's baseline or gate is red for debt the stage did not create,
  it never gets silently absorbed: prove the red pre-existed by running the same check on the
  pre-phase commit, record that evidence, journal a selfheal row against the change that armed
  it, then proceed with the stage's own work. Fixing it on the spot is allowed only inside the
  Tier-1 budget above (≤5 min, ≤3 files).
- **Budget: 1 on-the-spot + 1 background repair per session.** You were sent to build a feature, not to become a janitor.
- **BOOKMARK then fix** — write "what I was doing, what is next" down BEFORE touching anything
  (journal-then-fix, never fix-then-remember); after the repair, re-read it and restate the next
  step out loud. An artifact fixed on the spot is PROVISIONAL until N clean later uses.

## The repair spine (details: `harden-skill`)
RED proof (reproducible evidence, never opinion) → minimal DELTA edit (full-file rewrites are
forbidden — a rewrite silently drops detail) → re-run the exact operation that tripped → GREEN
by a FRESH zero-context verifier that never was the fixer → journal row in the DB → own commit.

## Goal function
- **FASTER** — the same work in fewer tokens and minutes, per cycle stage, trend week over week.
- **NEVER WORSE** — speed is never bought with quality: the judges (lint, mypy, tests, gates)
  are untouchable; "faster" counts only with green judges.
- **MECHANISM** — metrics find the most expensive spot → improve it (rule / skill / structure)
  → the trend confirms it, or it is reverted.

## The session-start line
`selfheal: doors=… open=… unreported-fixed=…` carries NUMBERS AND ENUM VALUES ONLY. DB free
text (a finding's evidence, a reason) is never injected into a prompt — it comes from session
records and foreign files and would be an injection channel. Read it only by opening the row.

## The report — the owner's only channel
`session-start.sh` prints a SECOND line, `selfheal: run N report pending …`, whenever a run's outcome has not reached the owner. The first ATTENDED session seeing that line renders the report in chat before its main work. The render set is EVERY unreported row (`meta.reported_at` absent), not only the flagged run's — each row on ONE line of its own: id · artifact path · its one-line `result_summary`, or `revert_reason` for a reverted row and `close_reason` for a closed one. Group them by run, newest run first, then a final «earlier fixes (no run recorded)» group. **Every unreported row is rendered IN FULL, and the set is never collapsed into a counter** (owner's ruling of 2026-08-11: he was shown both shapes and chose this one) — however long the first catch-up runs, a later session meeting a 70-line report may not «tidy» it into totals.
Repo-wide, added as context: the parked `waiting` backlog · observations that are RIPE (3 distinct-day hits) but still unequipped (no action/probe/artifact) · `others/` deletion candidates (REPORT-ONLY — the machine never deletes there) · during a TRIAL run (the first runs, landing on `selfheal/trial-run-<id>` instead of master) the branch to review.
Then call `mark_report_shown(<flagged run id>)` — EXACTLY ONE call for the whole report, never one per rendered run: that single transaction stamps every row of the set above, records the `report_shown` metric and clears the flag (guard, `tests/tooling/selfheal/test_store.py::test_mark_report_shown_stamps_and_clears_atomically`). It proves the flag was never cleared without the stamp; it CANNOT prove a human read the chat — which is why an unattended run leaves the flag up, and why the 7-day re-escalation is the real backstop: a run left unreported that long becomes a repair the machine queues against itself (`test_checker.py::test_a_run_unreported_for_seven_days_becomes_a_finding`).

## Reference freshness · probe tiers
A VOLATILE external fact inside an estate artifact — a version number, a vendor URL, an API default — is written as a POINTER to its live source, or checked live at use time; never as restated prose the machine re-fixes at every TTL. A fixer repairing `skill_content_stale` or `rot_ttl_expired` therefore prefers converting the claim into such a pointer over refreshing the number (the prompt says so: `tooling/selfheal/engine/launchers.py::FRESHNESS_CLASSES`).
Probes prefer the `fact` tier (`cmd:`) where the target is mechanically checkable; `text:` is for substance no command can attest.

This ruler is itself an artifact with a registry row — improve it through the same pipeline.
