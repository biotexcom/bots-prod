# selfheal-ф5а — design INPUT (raw material, NOT the design)

**What this file is.** The distilled substance of the owner's 2026-07-28 session: what he wants,
what was actually found in the live database and code, and every decision he stated out loud.
The Design session reads THIS plus the backlog row, then writes the design. Nothing here is a
design decision — it is evidence and owner intent, so the design does not have to re-derive it.

**Do NOT run the design from memory of a summary.** Every number below was read from the live
system on 2026-07-27/28 and is reproducible with the query or grep named beside it.

---

## 1. What the owner wants (his own words)

- «всё что попадает чинится или убирается субботней машиной, а я получаю отчёт»
- «я хочу чтобы он в субботу мог чинить хуки и меня не спрашивал»
- «я вообще хочу хуки открыть, мне хочется всё меньше говорить да или нет»
- «мне не надо наружу слать ничего»
- «что накапливается — будет три срабатывания, и он тогда возьмёт и починит»
- «пусть лучше стоит» (about the breaker — he accepts the machine stopping itself)

Read the intent as: **the owner stops being a step in the loop.** He is not a reviewer, not an
approver, not a triager. He receives a result. The only things that may still reach him are
things that are irreversible or that would let the machine ungovern itself.

Second, harder constraint, learned the hard way in this session: **he does not read files.**
Anything that must reach him appears in CHAT. A report written to disk does not exist.

---

## 2. What was found — the RED evidence

Every line here was verified live. Sources are named so the design can re-check, not trust.

### 2.1 The machine has never repaired anything

`SELECT id, planned, done, skipped, cost_usd, meta->>'doors' FROM runs ORDER BY id` →

| run | when | planned | done | skipped | cost | breaker |
|---|---|---|---|---|---|---|
| 1 | 2026-07-22 manual | 0 | 0 | 0 | $0 | closed |
| 2 | 2026-07-22 manual | 0 | 0 | 0 | $0 | closed |
| 3 | **2026-07-25 saturday, by timer** | 0 | **0** | **12** | **$4.43** | **open** |

Run 3 is the only real one: the breaker was OPEN, it took 12 rows, repaired NONE, and still
cost $4.43 (48k tokens, spent on the retro/checkup legs).

### 2.2 Why it repaired nothing — queued rows have no action

`SELECT id, attempts, action, probe FROM repairs WHERE status='open' ORDER BY found_at LIMIT 5`
→ every row has a filled `probe` (how to prove it is broken) and an **EMPTY `action`** (what to
do about it). A row without an action is picked up, looked at, and put back.

41 rows currently sit in `open`. Sampled ones all show the same shape.

### 2.3 A terminal status swallows findings — the one-way drain

- 65 rows sit in `status='owner_reviewed'`. On ALL 65: `outcome IS NULL` **and**
  `commit_sha IS NULL` (0 of 65 carry either).
- All 65 were stamped on the SAME day, 2026-07-25 — one retro run drained them in a single
  stroke.
- Nothing reads that status: `engine/repair_queue.py:21` takes `status='open'` only;
  `engine/conductor.py:472` takes `'proposal'`; `checker.py:61` and `archive.py:41` take
  open/waiting(/proposal).
- Nothing leaves it: there is no code path transitioning `owner_reviewed` → anything.
- It is written in exactly ONE place: `.claude/commands/process-retro.md` step 8 —
  «mark consumed observation rows … git log is the archive for their outcomes».
- **That archive does not exist.** No metrics row for a retro window (the `metrics` table has
  scopes `session` 3727, `artifact` 24, `estate` 2 — no retro scope); no retro report file
  anywhere under `docs/`; git log for 2026-07-25 contains only conveyor-2-fix work.

Consequence: a finding that was consumed is indistinguishable from one that was accepted and
never built. Journaled as **repair 187**.

The 65 are not chaff. Classes present: `naked_promise` (main.md boot order has no guard;
handlers-potential except*-unwrap; testing.md §19 timeout mandate), `rule-conflict` ×5,
`gate-friction` ×6, `plan-blindspot` ×6, `doc-miss` ×5, `package_stale` ×4,
`retro_proposal` ×7 — including **162, the owner's own others/ hygiene request from
2026-07-21**.

### 2.4 The retro feeds its own proposals into the pile it later drains

`engine/conductor.py:515-525` inserts the retro's proposals with `status=PROPOSAL,
repair_class='retro_proposal'`; `:545-555` does the same for mock-drift findings. The next
retro reads `WHERE status='proposal'` and marks what it consumed `owner_reviewed`.

So the loop is: Saturday proposes → into the observations pile → next Saturday reads it →
marks it consumed → end. Its own output dies in its own input.

Additionally: `process-retro.md` references an accumulator with `## Log` and `## Retro history`
sections used to verify «did last week's change help?». **No such file exists** (`find docs
-iname "*retro*"` → empty). The verification loop the command describes cannot run.

### 2.5 There is no report

The run ends at `engine/conductor.py::_main` with a single `print(...)`:
`run 3: completed — planned 0, done 0, skipped 12, doors=open, cost=$4.43`.
It is started by a systemd timer, so that line goes to the system journal, which nobody opens.
Nothing is sent anywhere — grep for telegram/notify across `tooling/selfheal/` → no sender.

### 2.6 The door map is prose; the engine has one global flag

`engine/interlocks.py:59 doors_open()` — «True only when `state.doors` is explicitly 'open'
(fail-closed)». That is the ONLY door check in the engine. The per-category map (skills OPEN,
rules OPEN, hooks CLOSED, `settings.json` CLOSED FOREVER, prod brains per-surface) lives only in
`.claude/rules/selfheal.md` prose, read by sessions.

So a hooks-class row placed in `open` is held back by nothing mechanical — only by the fixer
agent reading the rule and stopping itself.

### 2.7 The batteries exist, nobody runs them, and they do not cover the hooks

`tooling/selfheal/batteries/` holds `battery-b.sh`, `battery-c.sh`, `battery-compaction.sh` —
scenario batteries that assert a gate still blocks what it must and passes what it must.
Grep for `batter` across `tooling/selfheal/engine/*.py` → **zero calls**. They are run by hand,
by a session, when someone remembers.

Worse for change (d): **3 batteries against 9 hooks.** Proven on 2026-07-28 — the
checkout-claim gate had NO battery at all; the 9 scenarios written to arm it live only in that
session's scratch and will die with it. So «the machine edits a hook and the battery judges it»
has no substrate for two thirds of the hooks. Building that substrate is part of change (d),
not an assumption it can lean on.

### 2.8 Hooks have been silently corrupted before (why this is not theoretical)

Repair 119: `install.sh` double-applied its diffs, corrupting three artifacts —
`.claude/hooks/dev-ledger-gate.sh` carries its Self-review block TWICE (inert: the first `exit 2`
wins) and `.claude/settings.json` gained duplicate top-level keys. A broken guard does not
raise; it silently stops guarding. Nobody noticed until an audit.

### 2.9 The one real revert, as the worked example of «the machine harmed itself»

The single `status='reverted'` row: the machine noticed that `timezone.md` calls itself the
registry of every timezone decision yet says nothing about which clock the Saturday engine runs
on — so it added a line to the rule. The edit was reverted. Note its `action` column is **empty
too**: we know the edit was undone, not what it was.

---

## 3. The five changes the owner agreed to

Stated here as INTENT, not as a mechanism — choosing the mechanism is the design's job.

### (a) No task without an action

A row may only enter the repair queue with a filled `action`. Enforced by the database, not by
discipline. The 41 existing rows get their `action` written in a one-time pass (by a Claude
session, not by the owner — he is not part of this).

### (b) Observation → task without the owner

Two paths, decided by the nature of the finding, NOT by a counter alone:

- **Unambiguous breakage** (a rule names a file that does not exist; a guard passes what it must
  block) → straight to the queue, one hit is enough.
- **Friction** («confusing», «I got lost») → a hit counter; **3 independent hits** promote it.

The retro command already states this intent in prose — «Keep: ≥2–3 independent cases · hard
breakages (single OK)» — with no mechanics behind it. The design gives it mechanics.

### (c) The graveyard status is removed

`owner_reviewed` disappears from the status set. Replaced by a closed state that CANNOT be
entered without a two-part reason:

- a machine-readable label: `became_task` · `rejected` · `obsolete`
- free text saying why (a label alone repeats today's problem in miniature — you would know it
  was rejected and not why)

DB-enforced. The existing 65 are re-sorted in the same one-time pass as the 41.

**Triage already done in this session** (evidence-checked, not eyeballed) — it is input, the
design may revise it:

- **10 verified already fixed:** rows 1 (handlers.md now says `CHAT_TOPIC`), 2 (the CSV row is
  gone from security.md — numbering starts at 3), 14 + 111 (`container.get` count in
  `lab_intake_service.py` is 0), 123 (`owner-report.md` exists and carries the 5-category
  taxonomy), 145 + 146 + 147 (`process.md:60` scopes READ-ONLY to settings.json/hooks only, and
  `:61` says rules and CLAUDE.md are OPEN), 67 + 68 (superseded by the fresher package rows
  149/150 — superseded, NOT solved).
- **~23 need the owner or a closed door:** the `require-selfverify.sh` family (69, 73, 85, 110,
  118), hook corruption (119), no hook fire-log (128), mypy-scope-over-tests (70, 155), rule
  demotions (4, 8, 160), prod brains (78, 84), package updates (149, 150), others/ sweep (162),
  behavioural corrections (101, 108, 121).
- **~32 the machine can do itself:** the timeout drift-lock (24/93/161 — one finding in three
  rows; verified STILL missing: nothing in `tests/test_rule_guards_drift.py`), the size ratchet
  counting `# noqa` literals instead of real violations (87), the dry-card staleness gate (106),
  the dev-plan self-verify gaps (153, 154, 158), gate friction in the cycle skills (66, 94, 100,
  105), plus the plan/test blindspots.

**Rows 21/103/112 (parallel sessions sweeping each other's files) — CLOSED during this session,
2026-07-28, commit `1ae9a834`.** They were first triaged as «already fixed» on the strength of
the hook file existing; a second look found `lib-checkout-claim.sh` defaulted to `advisory`,
i.e. it warned and let the write through — the mechanism was built and never armed. On the
owner's go it now defaults to `enforce`, proven by a 9-scenario battery and then live (this
session, foreign to the checkout, was blocked from its own commit). Mark them `became_task` →
`closed` in the one-time pass, not «obsolete».

Two method lessons from that flip, both worth carrying into the design:

- **A battery whose fixture sits in an exempt path proves nothing.** The first run put its
  fixture repo under `/tmp`, which is one of the gate's own scratch exemptions, and reported a
  false failure. Fixtures for a path-scoped gate must live where the gate actually looks.
- **The gate is NOT escapable by env from inside a tool call.** `CHECKOUT_CLAIM_MODE=advisory`
  set inside a Bash command does nothing: the hook runs in its own process and never sees it.
  This was asserted as a hole before it was tested, and the test refuted it.

### (d) The hooks door opens, gated by a battery

The machine may edit `.claude/hooks/*` itself. Immediately after any hook edit it runs that
hook's battery; **a red battery auto-reverts the edit**. No owner involvement, ever.

`.claude/settings.json` stays CLOSED FOREVER. It is the roster of which hooks are active — a
machine that can strike a guard off the roster defeats every battery, because there is no guard
left to examine.

### (e) A report the owner actually sees

The first session the owner opens after a run surfaces, IN CHAT: repaired N · failed M ·
reverted K, with the list. Nothing leaves the box. If the machine wants to delete files from
`others/`, it says so in that report and does not delete — see §4.

---

## 4. What must NOT change

- **`settings.json` — closed forever.** Reason above.
- **Prod brains (`ai/**`) — stay closed for now.** They open per surface once that surface has a
  frozen probe bank, i.e. a way to prove an edit did not make the bot dumber. No surface has one.
- **Deleting files under `others/` — report-only, never autonomous.** That tree is outside git:
  a deleted file is gone with no revert. It currently holds 85 GB, and among it the
  conveyor-2 acceptance ledger (1922 lines, the source of every fix-5 decision) that this
  session's plan cites throughout. The design may loosen this only if it invents a real
  safety net.
- **The breaker's reopen stays the owner's.** ≥3 reverted/recurred repairs in 7 days, or a
  verifier passing a decoy, closes the doors; only the owner reopens. A machine that can wake
  itself is not a breaker.

---

## 5. Questions the design must answer (open)

1. **Who writes the `action` for a new finding, and when?** The journaling session (it knows
   most, but is mid-task), the checker (mechanical, knows least), or the Saturday run itself as
   a first pass before repairing? A wrong answer here recreates today's 41 actionless rows.
2. **What exactly counts as «unambiguous breakage» vs «friction»** for path (b)? This decides
   whether promotion is mechanical or a judgement the machine must make.
3. **What is the identity of a repeated observation** — how does the counter know two sessions
   tripped over the SAME thing? (`journal.py::build_seed` already hashes trigger+evidence into a
   seed key and dedups; is that identity good enough for counting, or does it under-count
   because two sessions phrase the same trip differently?)
4. **Does the hook battery cover every hook?** 3 batteries, 9 hooks — and the one hook armed by
   hand this session had none. A hook with no battery either gets one written as part of ф5а, or
   stays closed to the machine. Decide which, and where a battery lives so it is not scratch:
   the 9 scenarios written on 2026-07-28 are already lost to a session directory.
5. **Where does the report live between the run and the next session** so that «first session
   after the run shows it in chat» is mechanical and not a habit a session can skip?
6. **What happens to a row the machine tries twice and fails?** Today: a third failure is a
   forced demotion to the queue. With the owner out of the loop, demoted-to-what?
7. **Does the retro survive at all?** With (b) promoting findings mechanically, the retro's
   proposal-making may be redundant; its pattern-clustering and its «did last week's fix help?»
   verification are not. Decide what it keeps.

---

## 6. Housekeeping facts the design will want

- Phase numbering: ф1–ф5 are hand-built and CLOSED (ф5 Post-work 2026-07-23). This is **ф5а**,
  hand-built, and it lands BEFORE the trial (2 Saturday runs on a dedicated branch, owner
  reviews the diff). ф6–ф9 are then executed autonomously by the finished machine.
- The ф1–ф9 map says «ONE design serves all nine phases, no further designs». ф5а breaks that:
  it changes the state machine, the doors table and the retro contract. It needs its own design,
  extending `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md`.
- Limits today (`engine/limits.py`, frozen by owner 2026-07-20): `repairs_per_run=12`,
  `run_budget_usd=10.0`, `decoys_per_run=1`, `retro_budget_usd=8.0`.
- Schedule: `selfheal-saturday.timer` → `OnCalendar=Sat *-*-* 03:00:00 Europe/Kyiv`.
- Statuses today: `open` 41 · `proposal` 30 · `fixed` 22 · `owner_reviewed` 65 · `reverted` 1.
- Journal entries this session, all readable in the DB: **180, 181, 184, 185** (the global
  python-testing-strategies skill repair) · **186** (its scoping-error follow-up) · **187** (the
  one-way drain).
