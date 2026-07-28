# Hand-off — conveyor-2-fix-6 (brain repair, conveyors 1+2)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-6".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.5b is THIS phase;
§4.0 standards · §4.6 reconciliation · §4.7 riders R1–R3 · §4.8 brain-text protocol. ONE design
serves all fix phases — it survives until the LAST closes).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-6-plan.md` (tasks T0–T7 with the R1
verbatim §TEXTS blocks, the case→brain→probe MAP, the run-proof protocol).

## Checklist
- [x] Design · commit `4890f272`
- [x] Plan · commits `01043ba8` + `2ace5e94` + `579cc67e`
- [x] Execute · commits `da225dec` (T1) · `c34ab793` (T2+T2b) · `7e26ed13` (T3) ·
  `45dbbb1c` (T5) · `d7d0b6e3` (T5b) · `1c5ecdec` (T5c) · `c715fda2` (T3b+T4) ·
  `d4a0d0ee` (T6) · `0873ba15` (T7). T0 = `others/` harness (gitignored, no commit).
- [ ] Post-work · commit `<hash>`

## WHAT this phase was
ALL brain work in ONE phase after the code-only fix-1..fix-5: the entire case bank applied to
doctor-operator · lab-operator · producer/normalizer, plus the code carriers the texts strictly
required, plus the owner's six 2026-07-28 orders. Everything below is SHIPPED unless the
NOT-DONE section says otherwise.

## STATE AT HAND-OFF (all verified, not asserted)
- `.venv/bin/pytest tests/` → **8120 passed, 2 skipped, 1 xfailed** (8122 before the owner's
  post-Execute deletion removed 2 tests with the dead method).
- `bash tooling/dry/check.sh` → **`== dry gate: GREEN ==`** (exit 0).
- ruff check + format → clean on all 42 changed files; mypy → clean except 2 errors PROVEN
  pre-existing in `tests/apps/lab/features/dialog/test_lab_dialog.py`.
- Probe sweep on the FINAL texts, Opus 5: **22 of 23** belt probes PASS (incl. the five new
  ones 18/19/20/21/22) + **3/3** new normalizer probes (30/32/33). The one red is
  `probe_t_claimguard` T3/T4 — see NOT DONE.

## WORDING DIFFS against the approved §TEXTS (rider R1 — post-hoc veto)
The §TEXTS blocks landed VERBATIM. These are the deltas, all of them additive fixes the R2
sweep required or placement judgments; nothing the owner approved was reworded away:
1. **5 further contradictions in the doctor bundle** (T1) the plan's known-list did not name:
   the decision-proposal bullet listed 3 kinds while the engine files `pre_entry`; «OUTSIDE the
   reject-donor flow» dangled after that flow was deleted; two ❓ clarify examples taught the
   icon the new rule forbids; «his ✅ or ✏️» kept a button that is gone; «all three kinds»
   contradicted its own 4-column matrix.
2. **2 further contradictions in the lab bundle** (T2): the «✅ / ✏️ / ◀» confirm claim (the lab
   is a partner GROUP — single blue button since fix-2) and «the only thing that commits without
   confirmation is a form» (`mark_collected` commits too).
3. **1 further contradiction in the shared rules** (T4): the confirm frame still promised «the
   code renders the ✅ / ✏️ / ◀ buttons».
4. **§TEXTS-T2 block 7 placement**: the worked example was appended at the END of the
   general-topic confirm paragraph rather than mid-paragraph after the FACTS sentence — a
   worked example belongs after the prose it illustrates. Text itself unchanged.
5. **Responsibility map** (T3): gained an `ask_lab` row on BOTH sides — an incomplete map is
   exactly what that file exists to prevent.
6. **A THIRD English-sweep exemption** (T3b) the plan did not anticipate: `[файл получен: …]`
   is INJECTED by `producer_dialog.py:344`, so it is an interface token and keeps its bytes.
   The plan assumed only two exemptions (the glossary table, uzbek-latin).

## OWNER DECISIONS AFTER EXECUTE (2026-07-28, applied — commit below)
Four 🟡 rows went to the owner at the end of Execute; his answers are IN:
1. **Lab card glyph — «верни обратно».** The per-program emoji (🤰/👑/👶) and the program topic
   icon are RESTORED on lab cards. He decided this WITH my objection in front of him (the glyph
   IS the program, readable at a glance), so it stands. **The strip on the BRAIN-facing prompt
   surfaces STAYS** — the dialog PLACE line and the intake STATE still carry no program, so the
   operator brain still cannot name it, and §TEXTS-T2b is unchanged. Net: lab STAFF see the
   program, the lab BRAIN does not. The guard test was narrowed to the two prompt surfaces and
   its docstring records the narrowing.
2. **Dead `reschedule_treatment` — «удали».** Deleted, together with its now-empty
   `TreatmentRescheduler` Protocol and that Protocol's entry in `AnalysisServiceProvider`'s
   `AnyOf`. Zero references remain anywhere.
3. **Structural examples — «оставь».** Kept, as recommended. No work.
4. **Session model for Execute — «ничего не делай».** No rule change; the ambiguity stands
   unresolved by his choice.

## LOCKED decisions (never re-litigate)
- Rider R1 APPROVED on record 2026-07-28 (delegated), with the same-day autonomy widening:
  probe reds fixed WITHOUT asking, TWO attempts per CASE, harness bugs uncapped. Both honoured
  — see the ledger Step 7 look-back.
- `donor_answer` is DELETED end to end (owner clean-slate ruling); the brain never named it.
- The F2-36 reason belt SHIPS at the tool boundary; the CLI flows carry an honest
  «no belt — no tool boundary» polygon row in the belt map.
- Doctor names are registry DATA via `libs/doctor_link` — nothing hardcoded in a brain file.
- The lab BRAIN never learns the program (prompt surfaces stripped); the PANEL stays. The
  per-program GLYPH on cards/topics is BACK by owner decision — see the section above.

## NOT DONE / residual (mandatory)
- **S1/S2 relay collapse — the CURE shipped, the MEASUREMENT did not go green.**
  `probe_t_claimguard` T3/T4 and `t3_rebuilt`'s RELAY_OUT check are still red after the fix-6
  texts. Two facts for the polygon, recorded in the case bank: (a) the claim-guard fixture is
  the STARVED one, so a clarify is CONTRACT-CORRECT there (that is precisely why `t3_rebuilt`
  exists); (b) on the ENRICHED fixture the verdict half now raises correctly and EVERY fix-6
  oracle passes — only the companion relay is still dropped. Per the run-proof protocol no
  wording was ground against these probes: incidence belongs to Конвейер-5.
- **probe_31 (history accuracy) was NOT authored.** The plan lists 30–33; 30/32/33 exist and
  pass. 31's oracle is transcript-judged by the plan's own admission, and the session budget
  went to the shipped work. It is polygon-class; whoever wants it has the new harness
  (`others/acceptance/conveyor-2/normalizer/probe_lib.py`) to build on.
- Nothing else. (The two rows that stood here — dead `reschedule_treatment` and the retired
  lab glyph tests — were both CLOSED by the owner's post-Execute decisions above.)

## GOTCHAS for Post-work
- `tooling/dry/check.sh` STAGES artifacts — `git status` before committing; `git add` and
  `git commit` in SEPARATE calls; `.venv/bin/pytest` (not on PATH).
- The noqa ratchet sits at its FLOOR (PLR0913 59/59): a new `# noqa` will red the gate. Fix
  structurally, as this phase did.
- **A pre-existing, unrelated `git stash@{0}` sits on the stack** (from `988e4a5c`, touching one
  long-deleted `docs/plans/` file). It is NOT this phase's. A bare `git stash pop` will try to
  apply it and conflict — leave it alone.
- The owner's uncommitted `scripts/claude-account/README.md` is in the tree — NEVER stage it.
- Probe budget: shared Max 20x. The full sweep is ~25 live Opus runs; batch, don't loop.

## Self-review (mandatory)
- **MISSED almost:** I stripped `important` from `prolong_treatment` to satisfy a lint cap —
  but «📅 Продлить» MOVES the treatment end date, so the flag is exactly what the brain text I
  had just written promises. Caught by re-reading my own §TEXTS; fixed with a `ManagerReason`
  value object. Lesson: when a lint cap pushes you to drop a feature, re-read the spec the
  feature came from before believing the cap.
- **TWICE:** ran the dry gate before finishing the lint edits, so its GREEN was stale by commit
  time and my T6 message over-claimed for a few minutes. Lesson: run the gate LAST, after the
  final edit, not merely once per task.
- **SIMPLER:** the probe oracles kept failing on VOCABULARY (three correct phrasings of the same
  clarify) — regrading on structure («a question, both programs, a disjunction») is both
  stricter and stable. Keyword oracles are the brittle part of a behavioural probe.
- **TIME leak:** four separate lint/gate round-trips because I fixed findings one at a time.
  Batching ruff+mypy+dry after each task, not after the phase, would have caught the DI
  violation while its context was still hot.

## NEXT
Post-work — invoke `dev-post-work`. Writer ≠ reviewer: this phase's code and brain texts were
authored here, so the review fan-out must come at them fresh. Priority targets: the four
audit-found defects' fixes (the `ProducerStateSource` coordinator, the `ManagerReason` value
object, the `_reschedule_preflight` fold, the three Protocol signatures) and the six brain
bundles' wording.

## OUT of scope
The «досдача»/re-take MECHANICS (Conveyors 3–4) · Конвейер-5 polygon work (incidence statistics,
bake-off, latency) · the per-performer question RENDER row (own backlog row) · any deploy or
merge to `main`.
