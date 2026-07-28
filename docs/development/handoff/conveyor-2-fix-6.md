# Hand-off — conveyor-2-fix-6 (brain repair, conveyors 1+2)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-6".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (READ FIRST —
§4.5b is THIS phase; §4.0 standards · §4.6 reconciliation · §4.7 riders R1–R3; §4.8
brain-text protocol. ONE design serves all fix phases — it survives until the LAST closes).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-6-plan.md` (COMPLETE — tasks
T0–T7 with the R1 verbatim §TEXTS blocks, the case→brain→probe MAP, the run-proof protocol).

## Checklist
- [x] Design · commit `4890f272` — the shared conveyor-2-fix design; §4.5b (this phase)
  added by owner order 2026-07-26 in the same doc.
- [x] Plan · commits `01043ba8` + `2ace5e94` (amendment: owner-ordered fresh-eyes re-check —
  3 defects fixed — plus his three 2026-07-28 words: T5 Step 4b reason belt, T5b
  `donor_answer` deletion, clarify-3 names closed); self-verify gate all-PASS + the
  amendment re-check line; RED fixture run in-session (`extend_action_payload(important=…)`
  → TypeError).
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
ALL brain work in ONE phase, after the code-only fix-1..fix-5. Apply the ENTIRE case bank
(`docs/development/conveyor-5-brain-case-bank.md`) to every brain it names: doctor-operator ·
producer · lab-operator · potential-normalizer — plus the two code carriers the texts strictly
require (the F2-33 `important` transport, the F2-37 ❓ display strip) and the knowledge-sync.

## LOCKED decisions (inherited + Plan-added — never re-litigate)
- Rider R1: the brain texts are the plan's §TEXTS blocks — **the OWNER approves them BEFORE
  Execute applies** (`ai/**` stays his button). Execute's FIRST action: confirm the approval is
  on record (chat); without it, stop.
- PROOF DUTIES (owner 2026-07-26, design §4.5b): whole-brain contradiction sweep per edited
  brain (R2, Step 1 of every brain task) · EVERY edit proven by real probe RUNS, 2–3 per case,
  judged on BEHAVIOUR — text without a green run = NOT DONE · reuse formulations that worked
  live.
- Probes run **Opus 5** (`77a5e772`); the harness still pins `MODEL_SONNET` — plan T0 re-pins
  it BEFORE any probe run, and gives `ask_lab` a session store + fresh tid (the T2 re-judge
  probe needs real session carry-over).
- `donor_answer` is NEVER taught to the doctor brain (owner 2026-07-26 supersession), and the
  engine residue is DELETED at T5b (owner 2026-07-28: prod is clean-slate — zero conveyor
  tables; dev rows are disposable; «строим с начала и до конца»).
- The F2-36 reason belt SHIPS (owner 2026-07-28 «добавь»): `reschedule_send` refuses a
  reasonless call at the tool boundary (T5 Step 4b) + two R3 belt-map rows.
- No hardcoded doctor names in brain files (owner 2026-07-28 «правильно не надо») — the
  principle-based rule stands (plan clarify 3).
- Plan-level resolutions (clarify log, closed): the `important` carrier = a `[[FACTS:
  {"important": …}]]` line on CLI reschedule normalizations (parsed by `parse_reply_markers`,
  threaded via `CliSaveContext` → `extend_action_payload(important=…)`) + an optional
  `important` arg on `reschedule_send`; the ❓ icon stays the CLI's machine protocol
  (detection `text_input_cli.py:369` runs FIRST) and is stripped at DISPLAY only; groups and
  the producer dialog drop the icon entirely.
- selfheal 78 (numbered-list contradiction) is ALREADY FIXED (`c3dd49d1`, 2026-07-13) — T7
  records the resolution in the bank; do not "re-fix".
- fix-5 code truths the brains must match: unchanged from the seed (role separation absolute ·
  forwards carry ALL cycle submissions · queen sweep after ANY verdict · per-PERFORMER
  questions · the DM write standard ✏️-less).

## SCOPE of next step (Execute)
Per `dev-execute` + the plan: T0 (harness re-pin, `others/` — no commit) → T1 doctor bundle →
T2 lab bundle → T3 normalizer bundle (T1–T3 any order) → T4 shared `ai/common/rules` → T5
code carriers incl. the reason belt (TDD; `[P]` with T4) → T5b `donor_answer` deletion
(after T1) → T6 whole-estate green (suite + lint + dry gate + FULL probe sweep) → T7
knowledge-sync (spec/skill/bank). Every brain task: R2 sweep → apply §TEXTS
verbatim → pin-test RED→GREEN → probes 2–3 runs → brain-template self-review → own commit.

## READ-FIRST
1. The plan, WHOLE — the §TEXTS blocks are the deliverable; the MAP + needle tables are the
   safety rails; the run-proof protocol is the proof procedure.
2. Design §4.5b + §4.7 (R1/R2/R3) — the phase contract the plan implements.
3. `tests/apps/doctor/test_brain_contract.py` + the lab/normalizer pin tests — the needles
   every rewrite must keep (the plan's §Norms table lists them; trust the tests, not memory).
4. `others/acceptance/conveyor-2/observer/PLAYBOOK.md` — how to run the belts (env, PG :5433,
   Redis db 1, artifacts).

## GOTCHAS
- The doctor + lab bundles are PURE ENGLISH (zero Cyrillic, hook = the brain-contract test);
  every §TEXTS block for them is English by construction — do not "improve" by quoting RU.
- Brain files cite section «Titles», never filenames (`test_brains_cite_section_titles_never_filenames`).
- `text_input_cli.py:369` detects clarifications BY the leading ❓ — strip at display only,
  AFTER detection; killing the icon at the source breaks the CLI review flow.
- The probe scratch DB truncates `observer_proposals` per probe; fresh epoch tids are the law
  (`probe_lib.py:147-157`) — a fixed tid resumes yesterday's session and your brain edit never
  reaches the model.
- Probe budget: shared Max 20x (`claude-budget.md`) — batch runs per task, one closing sweep
  (T6); never iterate wording against the probes (polygon owns statistics).
- `tooling/dry/check.sh` STAGES artifacts — `git status` before committing; `git add` and
  `git commit` in SEPARATE calls; `.venv/bin/pytest` (not on PATH); `build_symbols` after the
  `extend_action_payload` signature change.
- The owner's uncommitted `scripts/claude-account/README.md` sits in the tree — NEVER stage it.
- Dev window stands: until Execute lands, the dev stand runs fix-5 code with old brain texts
  (the doctor-1 brain still names the deleted `record_donor_answer`) — accepted, do not patch
  ad hoc.

## NOT DONE / residual (mandatory)
- Execute has NOT started; no brain file, test or carrier is edited yet — the plan is the only
  artifact. The R1 owner approval of the §TEXTS blocks is PENDING (he ordered a fresh-eyes
  re-check — done, `2ace5e94` — but has not yet said «утверждаю»; offer stands to paste the
  §TEXTS into chat block-by-block, since he reads only chat).
- Probe scripts 18–22 / 30–33 do not exist yet (created at Execute per the plan's specs);
  probes 30/31 carry partly transcript-judged oracles — recorded honestly in the plan.
- Journaled selfheal observations this session: 0 (honest zero — residue findings became plan
  tasks T5b/T5-4b or owner-report rows; see the ledger Step 8 line).

## Self-review (mandatory)
- MISSED almost: the §TEXTS-T3 numbering gap and a guessed file (`libs/flows/text_input_llm.py`)
  survived until the gate pass — both fixed; lesson: verify every Files list by grep before the
  gate, not during it.
- TWICE: read the F2 ledger sections twice (case bank quotes overlap the ledger) — acceptable
  redundancy, the bank alone is NOT contract-complete (the ledger's §F2-53/§F2-68 full texts
  matter).
- SIMPLER: the ❓ resolution (strip-at-display) avoided a new marker + a two-surface rewrite —
  the cheapest mechanism that satisfies F2-37 п.5.
- TIME leak: reading all four always-read skills late in the session; next Plan loads them
  BEFORE the deep code reads so their patterns shape the carrier design from the start.

## NEXT
Execute — invoke `dev-execute` → apply the plan T0–T7. **GATE: the owner's word approving the
plan's §TEXTS blocks (R1) must be on record BEFORE any `ai/**` edit; without it, Execute stops
at T0.**

## OUT of scope
Any code change beyond the plan's T0/T5/T5b + pin-test edits · the «досдача»/re-take MECHANICS
(Conveyors 3–4) · Конвейер-5 polygon work (incidence statistics, bake-off, latency
instrumentation) · the per-performer question RENDER row (own backlog row) · any deploy or
merge to `main`.
