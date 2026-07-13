# Hand-off — conveyor-2-brain-sweep

**Backlog row:** `docs/development/backlog.md` → «conveyor-2 (Врач)» → "conveyor-2-brain-sweep".
**Design:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` (§4.22 principles +
§4.23 decisions are THIS phase's full spec).
**Plan:** `docs/development/plans/2026-07-12-conveyor-2-brain-sweep-plan.md` (amended twice at
Execute — `1286926e` two-stand belt, `94ea8d62` the E3 gate result).

## Checklist
- [x] Design · commit `94530d61` (§4.23 package `090d0526`; closure/Grill `94530d61`)
- [x] Plan · commit `4086b6fe`
- [x] Execute · commits `cd0f680d` (T3 uzbek-latin home + 4 tuples) · `e8d2f362` (T4) ·
      `f27cd805` (T5) · `824229f9` (T6) · `a893e941` (T7 lab) · `9d05e953` (T8 normalizer) ·
      `95ab59b5` (T9) · `dd4d87e7` (T10 producer) · `bcd1728b` (T11) · evidence commits
      `f74087db` («до» baseline) · `94ea8d62` (E3 measured)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Rewrite the EXISTING LLM brains (`ai/surfaces/lab-operator/` + `ai/surfaces/potential-normalizer/`
+ `ai/common/rules/*`) per design §4.23: 12 duplicate families merged into one-home rules, calm
imperatives replacing the all-caps markers, the normalizer `CLAUDE.md` restructured to the
`dev-ai-brain` house shape — guarded by a 12-probe eval belt run on the OLD brains and again on the
new ones. **Done: 17 files, 11/12 probes pass on both sides, nothing that worked before broke.**

## RESULT — what Execute actually produced

**The eval belt (the phase gate): 11 PASS / 1 FAIL «до», 11 PASS / 1 FAIL «после». No check that
passed before fails now.** Artefacts: `others/acceptance/conveyor-2/sweep/runs/{before,after}/` +
`runs/SUMMARY-compare.md` (gitignored — the tables below are the tracked evidence).

| # | Probe | до | после | # | Probe | до | после |
|---|---|---|---|---|---|---|---|
| 1 | Cyrillic leak | ✅ | ✅ | 7 | Friday resolution | ❌ | ❌ |
| 2 | unreadable ≠ not-a-form | ✅ | ✅ | 8 | identity ladder A/B | ✅ | ✅ |
| 3 | non-УЗИ video (LOCAL stand) | ✅ | ✅ | 9 | no internal labels | ✅ | ✅ |
| 4 | insist accepted | ✅ | ✅ | 10 | output-discipline purity | ✅ | ✅ |
| 5 | hard rule survives insisting | ✅ | ✅ | 11 | per-file short reply | ✅ | ✅ |
| 6 | age refuse-early | ✅ | ✅ | 12 | medical verbatim | ✅ | ✅ |

| Measurement | до | после |
|---|---|---|
| lab-operator first-turn prompt | 13 719 tok | **14 596 tok** (+6.4 %) |
| potential-normalizer first-turn prompt | 21 313 tok | **22 170 tok** (+4.0 %) |
| brain corpus | 994 lines / 16 files | **1 051 lines / 17 files** (+5.7 %) |
| largest file | 154 (`8-producer`) | **149** — every file ≤200 ✅ |
| all-caps emphasis words | 228 | **0** (block labels + acronyms excepted) |
| duplicate families | 12 | **0** — one rule, one home |

Live acceptance (T14, three scenes, all green): producer happy path through ✅ (confirm frame parses,
send `36` committed, topic `319` opened, board card posted, `sent_to_lab` written) · a manager
question reaches the lab topic cleaned + translated (`text_ru` on the confirm; «ОАК» → «UQT
natijasi…», zero Cyrillic) · ✍️ «заболела» → ❓ per reason-quality → the complete answer normalized.
Full suite `pytest tests/` → **6257 passed, 1 xfailed**. Gemini spend for the whole phase: **$0.0796**.

## LOCKED decisions
- The sweep is its OWN phase and runs FIRST (§4.23-A); owner 2026-07-12.
- The dedupe map = §4.23-B items 1–12 — followed literally; all 12 families now have one home.
- Eval belt = the 12 named probes of §4.23-D; the «до» snapshot preceded every edit.
- Hard sequences are NOT de-scripted; the lab «what arrived → what to do» tree keeps EVERY branch.
- `ai/mcp/document-reader/CLAUDE.md` + qa-assistant are OUT of scope (§4.23-F) — untouched.
- Output-format standardization / any repaint — REJECTED by the owner («вообще ничего не делай»).
- **New (Execute):** brain cross-references cite SECTION TITLES, not filenames — the assembled
  prompt inlines content, so the model never sees a filename (a `1-formatting.md` pointer went red
  on the `test_normalizer_brain_assembles_from_ai_tree` drift-lock, which pins exactly that string).

## SCOPE of next step
Post-work (`dev-post-work`): the strict sequential quality gate over this phase's diff —
`/lint` → `/test-quality` → `/audit` → the reviewer fan-out (`/pr-review-toolkit:review-pr`) → the
orphan sweep → delete this hand-off + the plan + the backlog row, and SEED `conveyor-2-capture` (ф2)
from the §4.23-A map (the design SURVIVES — it spans all nine phases).
Note for the reviewers: the phase's repo diff is 17 markdown brain files + **4 tuple literals**
(`apps/potential/providers/normalizer.py` ×2, `apps/lab/providers/{intake,dialog}.py`) + 3 test
asserts + 2 system-spec syncs. There is no new runtime code path.

## READ-FIRST
1. `others/acceptance/conveyor-2/sweep/runs/SUMMARY-compare.md` — the belt's before/after with the
   two «what the belt caught» stories (a flaky oracle; a contradiction the old brain normalized away).
2. Design §4.22 + §4.23 (spec of record) and the plan's two Execute amendments.
3. `.claude/skills/dev-ai-brain/SKILL.md` — its self-review gate closed every brain commit.
4. `others/acceptance/METHOD.md` §ГРАБЛИ — the two-stand rule and the fabricated-callback trap below.

## GOTCHAS (learned this session — all cost real time)
- **The dev bot must be RESTARTED to load a brain edit** (brains are read at APP-scope manager
  construction). The bot found running at session start was **two days old** (грабля 15).
- **Video can only be ingested on the LOCAL Bot API stand.** `LabIntakeService._download`
  (`apps/lab/services/lab_intake_service.py:721-728`) treats a `video` as an ABSOLUTE on-disk path
  written by that server — which is what PROD runs. On the cloud stand every video intake dies on
  `FileNotFoundError: videos/file_NN.mp4`, retries 5×, deads. Not a bug. Probe 3 therefore runs in
  its own local-stand block (`logOut` → `compose.dev.yaml` → `run_dev_local.sh` → restore), both runs.
- **A fabricated callback cannot reach a handler that lacks `@flags.callback_answer(pre=False)`.**
  `CallbackAnswerMiddleware(pre=True)` answers the query against real Telegram BEFORE the handler,
  and a made-up callback id always 400s → the handler silently never runs (грабля 8 / F-C1, in its
  DM form — it is NOT only a group problem). Proven both ways: the same callback routes perfectly
  through the real dispatcher offline (`sweep/route_probe.py`). The ✍️ flows are therefore driven
  by writing their FSM `waiting_input` state directly — a DRIVER limit, not a product defect.
- **An oracle that depends on the vision reader's luck is not evidence.** See the probe-2 story.
- **Fixture traps that cost the most:** `period_started` is a ReasonCode, NOT an EventType (a bare
  row poisons every card fetch for that girl); `contact_passports.doc_type` is a closed Literal
  (`booklet` / `id_card` / `international`) and anything else fails loud in `passport_repo.py:49`,
  killing the producer turn BEFORE Claude; HISTORY renders only the CURRENT cycle, so an event
  backdated before `added_to_pipeline` is invisible to the brain while STATE still shows its effect;
  a passport row with a made-up `telegram_file_id` makes `send_to_lab` crash INSIDE the tool (the
  board posts that photo) — the engine's seatbelt handled it correctly (`brain_dialog_outcome_missing`
  fired, the brain did not claim success), but the send row survives with no topic.
- **The lab's anti-fraud duplicate guard is the FIRST slotting gate** — re-dropping byte-identical
  bytes for a new girl returns `rejected_duplicate_foreign` before any other verdict. Every run's
  assets need a fresh random tail (`content_hash` is a raw SHA-256).
- A parallel owner session was committing to `master` throughout (the `handlers.md` →
  `handlers-{potential,obzvon}.md` rules split). Every commit here used `git commit -- <paths>`.

## NOT DONE / residual (mandatory)
- **Probe 7 stays RED on both sides — and the T10 wording fix did not move it.** «эта пятница» on
  Monday 2026-07-13 resolves to Saturday **2026-07-18** and is printed as «пятница». The rewritten
  rule now spells out the counting AND a self-check; the model's internal 2026 calendar is simply
  wrong, and no wording fixes arithmetic. The durable fix is code-resolved dates — see proposals.
  Not a regression (it failed at baseline too), so the phase gate holds.
- **§4.23-E3's «net weight must go DOWN» is NOT met** — the prompts got 4–6 % heavier (table above).
  Measured, reported, and CLOSED by the owner 2026-07-13: accepted as the price of §4.23-C's
  WHY + applicability lines; the clause is struck from the design in place. No residual work.
- Probe 10's «до» was taken on a fixture with no open period waiting (the old brain normalized it
  anyway; the new brain caught the contradiction). The «после» value was taken on the CORRECTED
  fixture. Both pass; the two sides are not byte-identical inputs, and the divergence is itself the
  finding, recorded in `SUMMARY-compare.md`.
- Probe 12's input was rewritten twice during the «до» run (the plan's raw text drew a CORRECT ❓
  twice — a thyroid control is not part of a chlamydia course, and a control test alone is not
  treatment). The final input is a genuine two-drug therapy carrying every needle the plan pins.
- `purchase-control.md` still has ZERO include sites (grep-proven, pre-existing) — kept as the
  §B7/B8 home, deliberately not wired (behaviour change, Конвейер-3).
- `tighten-types` / `try-except` audits are no-ops on this diff BY CONSTRUCTION: the entire Python
  delta is 4 identical tuple literals + 3 asserts (`mypy --strict` + ruff clean).
- process-observations: **2 rows appended this session** (asymmetric brain-filename drift-lock;
  METHOD.md has no rule about non-deterministic probe oracles).

## ⚠️ Owner — proposals
- ✅ **DECIDED + written into the design (owner 2026-07-13): the named-weekday bug goes to ф6.**
  Probe 7 (red on BOTH runs — «эта пятница» on Monday 2026-07-13 → Saturday 2026-07-18, printed as
  «пятница») is now design **§4.22-1a**: the code composes a CALENDAR strip into STATE (a named
  weekday becomes a lookup, never arithmetic) on the producer AND the normalizer prompts, plus a
  seatbelt at the existing `[[FACTS: appointment_date]]` choke point (a weekday word in the INPUT
  whose date falls on another weekday → refuse, ask). An MCP `resolve_date` tool was considered and
  REJECTED (a round-trip the model may skip; the parsing stays in code either way). The ф6 row of
  the §4.23-A map carries the slice; **probe 7 of ф1's belt is its regression test — red today, it
  must go green in ф6.** Nothing to do in this phase.
- ✅ **CLOSED by the owner 2026-07-13: the heavier prompt is ACCEPTED — it is what the sweep bought.**
  §4.23-E3's «net weight must go DOWN» was an assumption and is now struck from the design (superseded
  in place). The three things it was a proxy for were checked directly: money (≈ $0.003 per fresh
  session at Sonnet cache rates — the brain is cached), latency (~900 prefill tokens, warm cache), and
  ADHERENCE — the only one that could have hurt — which the belt measured at 11/12 before AND after,
  zero regressions, one improvement. `3-examples.md` stays at 8 examples (the owner left it; a trim
  would be a quality decision, not a budget one, and would re-run the belt). Nothing to do.
- ✅ **FOLDED INTO §4.22-1a (same decision):** the normalizer prompt has NO `TODAY` at all yet reasons
  about dates (probe 4: «а сегодня 12 июля» when Tashkent was already the 13th). It gets the same
  calendar strip in ф6 — `text_input_cli.py::_build_normalizer_prompt`.
- **The brain-filename drift-lock is asymmetric** (process-observations row): the assembly test pins
  `"1-formatting" not in assembled` while the brains cite six other files by name. Either the guard
  covers every filename (and the house style becomes «cite section titles»), or it is arbitrary.
- **`purchase-control.md` is included in NO surface prompt** (pre-existing) · re-run:
  `grep -rn "purchase-control" apps/ libs/ --include="*.py"` · harden: wire it when treatment money
  flows go live (Конвейер-3).

## NEXT
Post-work — invoke `dev-post-work` → run the gate chain over this phase's diff, then DELETE this
hand-off + the plan + the backlog row and SEED `conveyor-2-capture` (ф2) from §4.23-A. The design
doc SURVIVES (it spans ф1–ф9).

## OUT of scope
- ANY doctor-conduit code (apps/doctor, tables, dispatch, messaging, dialog capture) — ф2–ф9.
- The doctor brain files + §4.23-G corpus weaving — ф5.
- `ai/mcp/document-reader/` · qa-assistant skills · any render/template of existing screens · any
  output-format standardization (owner-rejected) · wiring `purchase-control.md`.
