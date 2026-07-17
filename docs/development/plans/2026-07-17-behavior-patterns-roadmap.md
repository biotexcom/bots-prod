# Behavior patterns & smart timing — ROADMAP (future project)

> Date: 2026-07-17 · Status: **ROADMAP / future project** (NOT being built now).
> A separate project with its own Design→Plan→Execute→Post-work cycle, exactly like its
> sibling `2026-07-02-ai-verdict-design.md`. It does NOT affect current work — nothing in
> the conveyor phases depends on it; this file only preserves the owner-agreed direction.
> Owner decisions recorded 2026-07-17 (f7→f8 probe-review session).

## 0. Goal (owner's words, distilled)
People have PATTERNS — when and how fast they answer, how they write (one message vs a
burst of five), when they are at the keyboard. The group brains (doctor observer, lab
operator) should KNOW those patterns and use them to time their own behaviour: wait out a
doctor's typical burst before raising ONE correct proposal instead of raise→supersede→
raise; ask a question when the person typically answers (8:50, not 23:00); let the
watchman tell a quiet Tuesday from a dead bot. The brain sets itself a smart deferred
wake-up ("wake me at T") instead of the fixed debounce.

## 1. Precondition — prod data volume
Start ONLY after the conveyor has lived on prod and the fate/dialog tables have real
volume (owner: "value grows with volume"). There is NOTHING to collect beforehand —
every needed timestamp is ALREADY captured today by shipped code:
- every group message time (capture layer / candidate events);
- every proposal's `created_at` → `fate_at` (+ f8 adds designated-presser columns);
- every dialog turn (brain_dialogs).
Patterns are a DERIVED aggregate: they can be computed retroactively over the whole
accumulated history at any moment. Zero code ships before this project starts.

## 2. Shape (owner-agreed direction; details at the project's own Design)
- **Pattern store** — an aggregate table: person × situation-kind × typical answer
  window × burst habits (medians/quantiles, working hours), recomputed periodically from
  the captured timestamps. Postgres in the existing DB; no new infrastructure.
- **Advisory STATE line** — the brain's first-turn STATE gains a hint line ("the doctor
  usually answers mornings, median 40 min; typically finishes a thought within ~40 s").
- **Self-set wake timer** — a tool for the brain: "wake me in N" (the conductor already
  owns timers/debounce; today's fixed 3 s window stays the floor).
- **HARD RULE (owner): patterns are HINTS, never gates.** The brain may lean on them and
  must survive them being wrong — one atypical day must not make the bot stupid. No
  pattern ever blocks, delays indefinitely, or auto-commits anything.

## 3. Expected UX wins (why this is worth building — owner-confirmed)
1. Fewer torn/superseded proposals during a doctor's multi-message bursts (the visible
   "jitter" disappears).
2. Questions asked when the person is actually there → answered in minutes, fewer
   hanging pendings → the conveyor moves faster.
3. The quiet-death watchman gets per-group rhythm baselines → fewer false alarms.
Honest sizing (owner agreed): centimetres, not kilometres — speed-and-quiet polish, not a
new capability; value scales with message volume.

## 4. Relation to the ai-verdict roadmap (`2026-07-02-ai-verdict-design.md`)
Different axis, same raw substrate: ai-verdict retrieves CLINICAL precedents (case →
ruling); this project aggregates TEMPORAL/behavioural habits (person → timing). Both read
the already-captured capture/fate tables and neither requires the other. If both are
live, they share the "improvement loop" spirit: captured outcomes teach the system.

## 5. When
After the conveyor is on prod and data accumulated (§1); owner triggers it explicitly.
Backlog row: `docs/development/backlog.md` → conveyor-2 section →
"behavior-patterns-smart-timing".

## Self-verify (gate — Plan hook; genre = roadmap, gates mapped honestly)

- **GROUND-TRUTH** — §1's "already captured" claims verified in code this session:
  message capture via `BehaviourLogMiddleware`/candidate events (logging.md §10), proposal
  `created_at`/`fate_at` columns seen live in probe rows (`libs/flows/observer_proposals.py`
  `ProposalRow`), f8 designated-presser columns are an owner-locked hand-off item.
- **CROSS-REFS** — backlog row ↔ this file ↔ the f8 hand-off's LAB PARITY protocol item 9
  (which points here as the future layer); sibling reference
  `2026-07-02-ai-verdict-design.md` exists (§4 relation honest: shared substrate, no
  dependency either way).
- **PATH-PIN** — referenced paths exist (checked 2026-07-17): `docs/development/backlog.md`,
  `docs/development/plans/2026-07-02-ai-verdict-design.md`,
  `libs/flows/observer_proposals.py`.
- **BLAST-GREP** — a roadmap: zero code changes; repo grep for
  `behavior-patterns-smart-timing` finds only the backlog row and this file.
- **REUSE-CATALOG** — the roadmap mandates reuse by construction: existing Postgres (no
  vector/new store), the existing conductor timers, the existing capture tables; explicitly
  bans new infrastructure before its own Design.
- **OBSERVABILITY** — the project's own Design will define it; the roadmap's only live
  claim (timestamps captured) is observable today in the named tables.
- **ERROR-SURFACING** — the HINTS-never-gates rule (§2) is itself the error-containment
  decision: a wrong pattern degrades to today's fixed-debounce behaviour, never blocks.
- **RED-FIXTURES** — N/A for a roadmap (no code, no tests); the future phase writes its
  own RED fixtures at its Plan stage per the standard cycle.
