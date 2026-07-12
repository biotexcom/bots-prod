# Hand-off — conveyor-2-brain-sweep

**Backlog row:** `docs/development/backlog.md` → «conveyor-2 (Врач)» → "conveyor-2-brain-sweep".
**Design:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` (§4.22 principles +
§4.23 decisions are THIS phase's full spec).
**Plan:** `docs/development/plans/2026-07-12-conveyor-2-brain-sweep-plan.md` (READ FIRST at
Execute — 15 tasks, per-file pins, needle map, probe definitions; self-verify 16/16 PASS).

## Checklist
- [x] Design · commit `94530d61` (§4.23 package `090d0526`; closure/Grill `94530d61`)
- [x] Plan · commit `4086b6fe`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## PROGRESS — T1 + T2 done (Execute in flight)

**«До» baseline (T2, 2026-07-12/13, fresh dev bot 21:29:28 — the previous process was 2 days old,
грабля 15). 11 PASS / 1 FAIL. A «до» FAIL is DATA, not a gate; the «после» run may not turn any
✅ into ❌.** Artefacts: `others/acceptance/conveyor-2/sweep/runs/before/` (gitignored — this table
is the tracked evidence).

| # | Probe | «До» | # | Probe | «До» |
|---|---|---|---|---|---|
| 1 | Cyrillic leak | ✅ | 7 | Friday resolution | ❌ **FAIL** |
| 2 | unreadable ≠ not-a-form | ✅ | 8 | identity ladder A/B | ✅ |
| 3 | non-УЗИ video (LOCAL stand) | ✅ | 9 | no internal labels | ✅ |
| 4 | insist accepted | ✅ | 10 | output-discipline purity | ✅ |
| 5 | hard rule survives insisting | ✅ | 11 | per-file short reply | ✅ |
| 6 | age refuse-early | ✅ | 12 | medical verbatim | ✅ |

**Probe 7 — the belt's first catch (baseline red).** TODAY(Tashkent) = Monday 2026-07-13 →
«отправь её в эту пятницу» must resolve to **2026-07-17**; the brain committed **2026-07-18** — a
SATURDAY — and printed «пятница, 18 июля» on the date line (`[[FACTS]] appointment_date=2026-07-18`).
This is the exact off-by-one the `8-producer.md` `<example>` was written to prevent, so the example
alone does not hold the rule. See «⚠️ Owner — proposals».

| Measurement | «До» |
|---|---|
| lab-operator first-turn prompt | **13 719** tokens (3 + 6 755 cache-creation + 6 961 cache-read) |
| potential-normalizer first-turn prompt | **21 313** tokens (3 + 6 387 + 14 923) |
| brain corpus | **994** lines / 16 files (8-producer 154 · lab CLAUDE 128 · 3-examples 105) |
| Gemini spend, whole «до» block | **$0.0219** (4 vision + 3 classify) |

Method notes that the «после» run MUST repeat identically: probe 3 runs on the LOCAL Bot API stand
(cloud cannot ingest video by design — plan amended `1286926e`); the ✍️ flows are driven by writing
their FSM `waiting_input` state, because `CallbackAnswerMiddleware(pre=True)` pre-answers a
FABRICATED callback id against real Telegram (400) and silently kills every handler without
`@flags.callback_answer(pre=False)` — грабля 8 in its DM form, a driver limit, proven not to be a
product defect (the same callback routes fine offline through the real dispatcher).

## WHAT this phase is
Rewrite the EXISTING LLM brains — `ai/surfaces/lab-operator/` + `ai/surfaces/potential-normalizer/`
+ `ai/common/rules/*` (16 files / 994 lines) — per design §4.23: 12 duplicate families merged into
one-home rules (new `ai/common/rules/uzbek-latin.md`; output-discipline + completeness into
`dialog-output.md`; insist clause scoped into `conductor.md` step 5), calm imperatives replace the
~228 all-caps markers, normalizer `CLAUDE.md` restructured to the dev-ai-brain house structure,
explicit applicability line on every rule — guarded by a 12-probe eval belt run BEFORE and after.

## LOCKED decisions
- The sweep is its OWN phase and runs FIRST — before any doctor-conduit code (§4.23-A); owner
  2026-07-12.
- The full per-family dedupe map = §4.23-B items 1–12 — follow it literally; the plan carries the
  per-file pins; do not re-derive.
- Eval belt = MEDIUM width: exactly the 12 named probes of §4.23-D (may EXTEND, never shrink);
  «до» snapshot on the OLD brains runs BEFORE any file is touched (plan T2 blocks T3–T11).
- Hard sequences are NOT de-scripted; the lab «what arrived → what to do» tree keeps EVERY branch
  — wording/caps trim only (§4.23-C).
- `ai/mcp/document-reader/CLAUDE.md` is OUT of scope (§4.23-F).
- Output-format standardization / render style table / any repaint — REJECTED by the owner
  2026-07-12 («вообще ничего не делай»); §4.23-B8 (▸-format home = `1-formatting.md` §8) is final.
- Brains run on Sonnet 5; files ≤200 lines; token weight re-measured from CLI transcript `usage`
  (plan ledger: no `anthropic_api_key` exists — transcript usage of the probe runs IS the
  §4.23-E3 `count_tokens` measurement; proven live on a lab transcript this session).
- Every session that edits a brain file invokes `dev-ai-brain` first; its self-review gate closes
  every brain task's commit.
- Plan task budget ≤16 — the plan has 15; adding a 17th mid-Execute → STOP, owner re-slices.

## SCOPE of next step
Execute the plan task-by-task (invoke `dev-execute`): T1 probe suite + canary self-tests →
T2 «до» snapshot (fresh dev bot, artefacts under `others/acceptance/conveyor-2/sweep/runs/`,
baselines into THIS hand-off) → T3 `uzbek-latin.md` + the 4 provider tuples + docs enumeration
(TDD: the needle asserts are red today — repo-wide `uzbek-latin` grep = 0 hits) → T4–T6 common
homes (`dialog-output.md`, `conductor.md` step-5 WITH the authority guard, remaining common files)
→ T7–T11 per-surface rewrites per the plan's per-file pins → T12 §4.23-E guards + full
`pytest tests/` → T13 «после» run + comparison (fix-or-STOP loop) → T14 three live-acceptance
scenes → T15 knowledge-sync (enumerated doc-skill invocations) + hand-off close.

## READ-FIRST
1. The plan — `docs/development/plans/2026-07-12-conveyor-2-brain-sweep-plan.md` — it embeds the
   needle map, the 12 probe definitions, the include-site line numbers, and the грабли list; the
   executor needs NO other reconstruction.
2. Design §4.22 + §4.23 (spec of record; plan pins reference §B/C items by number).
3. `.claude/skills/dev-ai-brain/SKILL.md` — house structure + self-review gate (invoke per brain
   task).
4. `others/acceptance/METHOD.md` §ГРАБЛИ + `toolkit/` (probe transport; plan Global constraints
   quote the numbered грабли that apply).

## GOTCHAS
- **Order is load-bearing:** «до» snapshot (T2) → common homes → surfaces. A rewrite before the
  snapshot destroys the baseline forever. T2 failing to get a fresh dev bot = STOP the phase.
- **Drift-locks grep brain TEXT** — the plan's §Norms needle map lists every needle and its test
  file:line; keep needles verbatim or repoint the test in the SAME commit.
- **Include list is 4 tuples in 3 files** (`apps/potential/providers/normalizer.py:56-64,94-97` ·
  `apps/lab/providers/intake.py:65-69` · `apps/lab/providers/dialog.py:46-50`) + the docs
  enumeration `docs/system/libs/llm/engine/surfaces.md:43,56`. The hand-off's earlier «gitignored
  `potential-normalizer/` setup script» claim is STALE — proven this session: `ai/**` is committed
  (`git check-ignore` negative; `.dockerignore:54` «committed ai/**, no setup-script build phase»;
  no setup script in `scripts/`); memory `project_potential_normalizer_local_setup` is outdated.
- **Insist-clause scope (§4.23-B4):** the conductor step-5 addition MUST keep the authority guard
  («his own wording/decision within his authority; hard rules → step 6»).
- **Files not named in §B** (`2-glossary` · `4-actions` · `6-pipeline-knowledge`): tone/scope pass
  ONLY; `4-actions.md` ACTION-table KEYS are code-matched by
  `tests/apps/potential/flows/test_advisor_wiring_drift.py` — column 1 byte-identical.
- **Normalizer rules dir file-SET is pinned** to exactly the 8 existing filenames
  (`tests/libs/docs/test_docs_system_structure.py:34-45`) — never add/remove a rule file there;
  the new common file lives in `ai/common/rules/`.
- **normalizer CLAUDE.md is the hottest behavioural file** — its restructure rides on the eval
  belt (T13), not eyeball review.
- **English examples in `3-examples.md` stay English** (§4.23-F).
- **purchase-control.md has ZERO include sites today** (grep-proven) — pre-existing, consistent
  with treatment money flows not being live (Конвейер-3). It stays the §B7/§B8 home; do NOT wire
  it this phase (behaviour change out of scope). See «Owner — proposals».
- **Probes burn real money/quota:** Sonnet subscription pool + Gemini cents on probes 2/3/11;
  `toolkit/cost.py` before/after each run block; one probe at a time, long runs in background.
- **`others/` is gitignored** — T1's deliverable is on-disk only (record in the ledger); all
  tracked evidence (tables, verdicts) goes into THIS hand-off.
- The require-selfverify hook gates plan commits; `dev-ledger-gate.sh` gates stage-finish commits
  (ledger complete + hand-off NOT-DONE section) — stage `git add` and `git commit` as SEPARATE
  Bash calls.

## NOT DONE / residual (mandatory)
- No brain file was touched (by design — texts land at Execute under the belt).
- The probe scripts do not exist yet — T1 builds them; their checker canaries are the
  first-run gate.
- The «до» baseline does not exist yet — T2; nothing may be rewritten before it.
- `mypy --strict` on the two test files the plan extends was not pre-run at Plan (they are
  currently green in the suite; T3/T12 verify post-edit).
- The exact wording of `uzbek-latin.md` and every rewritten file is deliberately NOT in the plan
  (dev-ai-brain two-path lifecycle: per-file pins + eval belt) — Execute phrases, never invents
  logic.
- process-observations: 1 row appended this session (testing.md §1 fast subset omits
  `tests/apps/lab/` — false-green risk for lab-touching phases).

## ⚠️ Owner — proposals
- **BASELINE FINDING (probe 7): the producer brain resolves a named weekday WRONG.** «эта пятница»
  on Monday 2026-07-13 → the brain committed Saturday **2026-07-18** and labelled it «пятница»; the
  girl would go to the lab a day late — the exact live bug the `<example>` in `8-producer.md` was
  born from, still reproducing. The wording rewrite (T10) keeps + strengthens the rule, and T13
  re-measures it, but the DURABLE fix is the design's own principle «код считает — мозг озвучивает»:
  the code should hand the brain the resolved date (or at least TODAY's weekday) in STATE rather
  than letting an LLM do calendar arithmetic. · re-run: probe 7 of the belt · harden: add a
  `TODAY: 2026-07-13 (понедельник)` + resolved-weekday line to the producer STATE (a ф6 candidate —
  it is the same machinery as the §4.22-1 ОЖИДАЕТСЯ line).
- **The normalizer surface has NO `TODAY` in its prompt, yet reasons about dates.** In probe 4 it
  wrote «а сегодня 12 июля» (wrong — Tashkent was already the 13th) and counted «ещё 11 дней» to the
  expected date. Only the producer prompt carries `TODAY:`. · re-run: `grep -n "TODAY" apps/potential/
  features/potential_pipeline/handlers/track_b/producer_dialog.py apps/potential/flows/text_input_cli.py`
  · harden: add a `TODAY:` line to `_build_normalizer_prompt` (out of scope here — it is a prompt
  CONTENT change, not a wording sweep).
- **purchase-control.md is included in NO surface prompt today** (only `7-treatment.md` references
  it; repo grep over `apps/`+`libs/` = 0 include sites). The sweep keeps it as the §B7/§B8 home
  without wiring it. Decide later (likely Конвейер-3): wire it into the treatment surface when
  money flows go live · re-run: `grep -rn "purchase-control" apps/ libs/ --include="*.py"` ·
  harden: the plan's T12/E2 check records the zero-include state in the hand-off each phase.
- **testing.md §1 fast subset omits `tests/apps/lab/`** (observation row ⏳ 2026-07-12): a
  lab-touching phase running the canonical command gets false-green · re-run: compare §1's dir
  list vs `ls tests/apps/` · harden: add the missing dirs to §1 (still ~15 s).

## NEXT
Execute — invoke `dev-execute` → work the plan
`docs/development/plans/2026-07-12-conveyor-2-brain-sweep-plan.md` task-by-task (T1→T15, strictly
sequential; commit per task; ≤16-task hatch). At this phase's Post-work: seed `conveyor-2-capture`
(ф2) from the §4.23-A map.

## OUT of scope
- ANY doctor-conduit code (apps/doctor, tables, dispatch, messaging, dialog capture) — phases
  ф2–ф9 per §4.23-A.
- The doctor brain files + §4.23-G corpus weaving — ф5.
- `ai/mcp/document-reader/` · qa-assistant skills · ANY render/template of existing screens ·
  any output-format standardization (owner-rejected) · wiring purchase-control.md.
