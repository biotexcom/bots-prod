# conveyor-2-fix-6 — Plan (brain repair, conveyors 1+2)

**Goal:** apply the ENTIRE case bank (`docs/development/conveyor-5-brain-case-bank.md`) to the four brains it names — doctor-operator · lab-operator · producer · potential-normalizer — as VERBATIM texts (rider R1), each edit proven by real probe RUNS, with whole-brain contradiction sweeps (R2) and the tiny code carriers those texts strictly require.

**Architecture:** brain-text phase. The deliverable is edited `ai/**` markdown (owner's door — the owner approves this plan's §TEXTS before Execute applies them) + the small code pieces the texts and the owner's 2026-07-28 words require (`important` flag transport, ❓ display strip, the F2-36 reason belt, the `donor_answer` residue deletion, drift-lock pin updates) + a run-proof probe protocol on the existing `others/acceptance/conveyor-2/` harnesses re-pinned to Opus 5.

**Tech stack:** no new libraries. Claude Code CLI subprocess brains (`ClaudeProcessManager`), existing probe harnesses (`observer/probes/probe_lib.py` precedent), pytest drift-locks.

> Executor: `dev-execute` in main context (subagents forbidden). Steps use `- [ ]` checkboxes.

## Context briefing — read FIRST

- Design: `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` §4.5b (this phase) + §4.0 + §4.6 (reconciliation) + §4.7 (riders R1–R3) + §4.8 (brain-text protocol).
- Input corpus: `docs/development/conveyor-5-brain-case-bank.md` (742 lines, read WHOLE).
- Ledger (owner decisions, cited per case): `others/acceptance/conveyor-2/conveyor-2-fix.md`.
- Shipped-code truth: `docs/system/apps/doctor/{verdict,questions,observer,core}.md`, `docs/system/apps/potential/producer-dialog.md`, `docs/system/apps/lab/intake.md`.
- Brain bundles to edit: `ai/surfaces/doctor-operator/` (CLAUDE.md + `.claude/rules/1-observer.md`) · `ai/surfaces/lab-operator/CLAUDE.md` · `ai/surfaces/potential-normalizer/` (CLAUDE.md + `.claude/rules/*.md`) · `ai/common/rules/{dialog-output,messaging}.md`.

### Global constraints (exact values)

1. **R1 owner gate — APPROVED 2026-07-28 (delegated), autonomy widened the same day («пробы правят без меня, не спрашивая»):** Execute applies the §TEXTS blocks; a probe RED may be fixed AUTONOMOUSLY — adjust the brain text, re-run 2–3, move on — capped at TWO repair attempts per case (the owner's own anti-overfit doctrine: never grind wording against a small probe set). Still red after the cap → the case is recorded NOT DONE in the case bank for the Конвейер-5 frozen-judge polygon, and Execute continues. EVERY wording change against the approved §TEXTS is diffed in the hand-off + the session's final report — post-hoc veto, never a mid-work ask.
2. **R2 contradiction-first:** every brain-file edit STARTS with a WHOLE-artifact sweep of the target + its paired files (bundle files + `ai/common/rules/*` it loads). Each task carries its sweep checklist; a found contradiction is resolved in the same edit or escalated.
3. **Run-proof:** every applied case is exercised on the REAL brain via a probe, 2–3 runs, judged on BEHAVIOUR (tool called / row exists / shape correct). Text without a green run = NOT DONE. Probes run `MODEL_OPUS` (commit `77a5e772` — every brain surface is Opus 5; a Sonnet probe proves the wrong model).
4. **Pure-English pin:** `tests/apps/doctor/test_brain_contract.py::test_operator_brains_are_pure_english` — ZERO Cyrillic anywhere in `ai/surfaces/doctor-operator/**` and `ai/surfaces/lab-operator/**`. Every teach for those two bundles is written in English; RU wordings are described, never quoted in Cyrillic. The potential-normalizer bundle and `ai/common/rules/*` are outside this pin (existing files carry RU exemplars; match file style).
5. **Interface tokens stay byte-identical** (brain-template.md self-review): the needles in §Norms below must survive every rewrite; a newly-taught token extends its pin test in the same task.
6. **Code scope:** only what approved brain texts strictly require (design §7): the `important` carrier, the ❓ display strip, shrink/extend of brain pin tests, probe-harness edits under `others/` (gitignored). Nothing else.
7. **Rate-limit budget:** probe runs burn the shared Max 20x subscription (`.claude/rules/claude-budget.md`). Batch probe sessions (run a task's probes together), 2–3 runs per case, no wording iteration against the probes (anti-reward-hack: the frozen-judge loop belongs to Конвейер-5).
8. **Test command:** `.venv/bin/pytest tests/` (pytest is NOT on PATH). `build_symbols` before the suite after any public-symbol change; `tooling/dry/check.sh` STAGES generated artifacts — check `git status` before committing; `git add` and `git commit` in SEPARATE Bash calls; never pipe a proving command.

### Skill audit trail (dev-plan §2)

- READ IN FULL: `python-idioms` (carrier code style — walrus/guards/EAFP), `error-handling-patterns` (narrow catches on the carrier parse; log-or-raise), `structured-logging` (event naming for the new strip/flag events), `python-testing-strategies` (TDD shape for the carrier + pin tests; auto mode — no asyncio markers), `harden-skill` `brain-template.md` (the authoring law: house structure, no-CAPS, interface-token pinning, self-review gate — run per brain task) + `brains.md` (the cycle ships via R1; the selfheal door stays closed — not this phase's channel), `dry` SKILL.md + ALL 7 `cards-*.md` (see catalog ledger), `superpowers:writing-plans` (structure only).
- SKIP with proof: `python-layered-architecture`, `python-design-patterns` (no new module/abstraction — carrier edits extend existing functions), `telegram-features` (no handler/keyboard change; display strip edits an existing render string path), `postgres-patterns`/`redis-patterns` (no SQL/Redis change; `important` is an additive JSONB key — database.md §20 already governs), `fastapi-patterns` (no api/ touch), `test-quality`/`python-performance`/`docker-*` (no complex business logic, no hot path, no deployment change), `async-python-patterns` (no new task/concurrency — probe scripts follow the existing probe_lib shape), `context7` (no external library named; the Claude CLI surface is repo-internal `ClaudeProcessManager`, unchanged), `mock-telegram-server`/`mock-sync` (no new `bot.<method>` and no new update type — T5 changes text composition only).

### External-API verification ledger (dev-plan §3)

- No new external library / SDK / API is touched. The only external surface is the Claude Code CLI subscription already driven by `ClaudeProcessManager` (unchanged; probes reuse the shipped manager class — `others/acceptance/conveyor-2/observer/probes/probe_lib.py:194-205`). — N/A beyond that, no probe owed.

### Reuse-catalog ledger (dev-plan §3)

- catalog checked: cards read `cards-doctor.md`, `cards-lab.md`, `cards-potential.md`, `cards-libs.md`, `cards-libs-flows.md`, `cards-libs-llm.md`, `cards-libs-telegram.md` + `docs/system/dry-registry.md` (generated counts; curated truth = the cards). Symbols shards: targeted grep of `docs/system/dry-symbols/potential.md` for the symbols T5 touches (`extend_action_payload`, `reason_is_important`, `parse_reply_markers` — all already indexed; no new public symbol is created except `important=` params on existing functions).
- Nearest components, reused (never re-invented): `apps.potential.common.action_payload::extend_action_payload` (T5 extends its signature — the card names it the ONE `ACTION_EXTENDED` home), `libs.flows.brain_markers::parse_reply_markers` (T5 reuses the ONE marker grammar to read `[[FACTS:]]` off the CLI reply — no second regex), `libs.telegram.speech` (F2-45 composer is CODE — the brains are NOT taught to compose headers, only that the code prefixes the speaker), `libs.flows.group_confirm` (fix-2 confirm mechanics the brains are taught to match), `libs.llm.hooks.claim_guard` (belt already shipped fix-1 — brains taught the honest behaviour, the belt stays the net).
- Design probe report: `others/acceptance/conveyor-2/reuse-probe-2026-07-24.txt` covers the fix phases' concepts; this plan introduces NO new code component (params on existing symbols only) → no re-run owed (dev-plan §3 re-run trigger not met).

### Ledger-delta sweep (design §4.6 intake rule — the Plan's opening duty)

`grep -n "2026-07-2[5-9]" others/acceptance/conveyor-2/conveyor-2-fix.md` → ZERO hits; the newest entry is F2-69 (2026-07-24, «закрывай дизайн»). No F2 entry newer than 2026-07-24 exists → nothing to assign or defer.

## Case→brain→probe MAP (the §4 completeness audit)

Every case-bank entry + every per-phase «case-bank duty» the design names, dispositioned. «Task» = a task below; «polygon» = Конвейер-5 by the bank's own text; probes are named in the owning task.

| # | Bank entry (page order) | Brain(s) | Disposition |
|---|---|---|---|
| S1 | Seed 1 relay silent-drop (hold-out probes 06/15/16a) | doctor | T1 re-run set (incidence measuring = polygon); cure attempt = T1 relay-duty sharpening; claim-guard belt already live |
| S2 | Seed 2 collapse form | doctor | T1 (relay-duty + companion-relay wording already present; collapse incidence = polygon; not seatbelt-catchable by design) |
| S3 | Seed 3 instruction-to-manager = cure_first | doctor | already taught (1-observer.md §Cure-first «"Do X, then decide" is a verdict…» + soft-form clause, f8a) — T1 sweep verifies, probe_02 re-run proves |
| S4 | Seed 4 T4 package (needless context · wrong addressee · foreign evidence · self-invented gate · nondeterminism) | doctor | T1 relay-composition principles; the self-invented donor gate RETIRES with the donor-try deletion; nondeterminism → 2–3-run law (this plan §Run-proof) |
| S5 | Seed 5 executability (no executable step → one question) | doctor | already taught (§Executability); T1 adds the FYI-relay-is-not-an-answer line |
| S6 | Seed 6 short human-toned replies | doctor+lab | T1/T2 voice lines (full polish = polygon bundle b) |
| S7 | Seed 7 file captions instead of numbers | doctor | T1 words-not-numbers rule (§Evidence + examples) |
| S8 | Seed 8 policy fork: reject with NO basis file | doctor | RESOLVED BY CODE INVARIANT: `record_response` refuses a `rejected` without `evidence_file_nos` (`apps/doctor/mcp_tools.py` invariant 1, verdict.md §invariants) — the one-question discipline stands; T1 keeps it; flagged to owner in the session report (veto-able) |
| S9 | Seed 9 model bake-off | — | polygon (owner criteria pinned in the bank header) |
| S10 | Seed 10 latency outlier instrumentation | — | polygon (belt-harness work) |
| S11 | Seed 11 eval-guarding + repeat-entry-with-question live coverage | — | polygon (the bank routes it there explicitly) |
| C1 | REJECT SKIPPED (donor question instead of reject confirm, F2-14) | doctor | RESOLVED BY DELETION: the After-a-reject dialog retires (T1); the reject-first order needs no rule against a question the brain may no longer ask; propose-first duty already present. Probe: T1 reject re-runs |
| C2 | FABRICATED FILE «файл 7» (F2-15) | doctor | T1: §Evidence example rewrite + «numbers only inside tool calls» rule |
| C3 | SESSION-ANCHORING re-judge (F2-17) | doctor+lab | T1+T2 re-judge rule (model-switch half DONE — `77a5e772` Opus everywhere) |
| C4 | ENGLISH TAXONOMY leak (F2-19) | doctor | T1 voice line + example note (dialog-output Voice already forbids; examples anchor) |
| C5 | NURSE rule-vs-example (F2-20, owner «молчать») | doctor | T1 §rights line rewrite to SILENT |
| C6 | FABRICATED INFRA EXCUSE (F2-22) | doctor | T1 never-diagnose-infra rule (ClaimGuard excuse trigger already live, fix-1) |
| C7 | Seed-1/2 update (17/17 green; two new costumes) | doctor | frequency work = polygon; costumes covered by T1 rules + shipped belts |
| C8 | Reschedule reason optionality (F2-36) | normalizer | T3: delete the loophole in `8-producer.md`, sweep the bundle for hedges (found: `7-treatment.md` reschedule line — same model) |
| C9 | History reasons — accuracy · relevance · human voice | normalizer | T3: three principles into `5-reason-quality.md` |
| C10 | Marker order TOAST after CONFIRM | all (shared) | T4: dialog-output confirm-frame hardening («the last line of the reply, after every other marker line»); lab worked example = T2 (the 3/3 offender); engine tolerance already shipped (fix-1) |
| C11 | Destination explicit in delivery confirms | producer | T3 (deliver/ask confirms name WHERE the words land, in human words) |
| C12 | Girl's name from the card, typo normalized (F2-48) | producer | T3 grounding rule |
| C13 | Relay misclassification — answers/requests silenced (F2-49) | lab | T2 thread-classification rule (code route half shipped at fix-2 f8c) |
| C14 | Observer fabricated verdict without reading (F2-52) + addendum (interrogation loop) | lab | T2: deep-read-before-verdict + got-answer-act + no internal ids/categories |
| C15 | F2-53 group-dialog design decision | doctor+lab | T1+T2: the 8-point brain-side contract (buttonless free-form questions · single blue confirm · button lift/return duty · no ❓ icons · never re-raise identical) — engine shipped fix-2 |
| C16 | Doctor-delivery formats (F2-55-доп-2/56/57/58) | lab (voice) | delivery composition is CODE (fix-4); T2 keeps only the collection-gate voice + name-style awareness; anketa digest CANCELLED (owner 2026-07-25) — nothing taught |
| C17 | Live summary texts + seatbelt (F2-59) | doctor+lab | T1+T2: teach `composed_ru`/`composed_uz` on `record_response` / `mark_collected` + creativity boundary; shrink `_BRAIN_PENDING_ARGS` (T1) |
| C18 | Program state machine (F2-65) | producer | T3 transition-gate knowledge (code gates shipped fix-5; age pin = code) |
| C19 | Resurrected rejected case (F2-67) | doctor | T1: rejected-is-final + answer-vs-verdict + never-execute-case-fate lines (tool gating already enforces — T14 proof: the four doctor tools cannot dispatch) |
| C20 | F2-68 four cases | doctor+producer | T1 (case-1/2/3 doctor side, preliminary + Досдать composition) + T3 (case-3 manager side + the question-accordion STATE knowledge) |
| C21 | fix-1 engine contract — marker-order tolerance | all | T4 insurance line + T2 example; already partly present |
| C22 | fix-1 composed-text belt (wording duties) | doctor+lab | = C17 (T1/T2) |
| C23 | fix-2 engine contract — group single-confirm | doctor+lab | = C15 (T1/T2) |
| C24 | fix-2 engine contract — `[[REPLY: #id]]` + smart reply | doctor+lab | T1+T2 teach the marker + the ДОП-3 judgment rule; extends the marker family in T4 |
| C25 | fix-2 engine contract — donor-answer kind | doctor | SUPERSEDED (owner 2026-07-26): do NOT teach `donor_answer`; the After-a-reject block deletes at T1. The engine residue (enum member + hook/press mappings + drift-lock asserts) is DELETED at T5b — owner ruling 2026-07-28: prod is clean-slate (zero conveyor tables, F2-23 prod read), dev rows are disposable, «строим с начала и до конца» |
| C26 | Normalizer numbered-list self-contradiction (selfheal 78) | normalizer | ALREADY FIXED — commit `c3dd49d1` (2026-07-13) removed the CLAUDE.md §Style threshold; today CLAUDE.md defers to «List vs prose» and `1-formatting.md` §2 holds the one rule. T7 appends the resolution note to the bank; the selfheal DB row goes to the owner report (Saturday closes it with this evidence) |
| C27 | fix-3 engine amendment — full read outranks the router (F2-51) | lab | T2 glance-marker section rewrite |
| C28 | fix-3 engine contract — collection-gate voice (F2-56) | lab | T2 `uzi_video` slot teach (the CLAUDE.md per-zone video line is now WRONG — contradiction resolved in T2) |
| C29 | Role separation ABSOLUTE (2026-07-26) | doctor+producer | T1 deletion + scout-ask package; T3 manager-side gates |
| C30 | fix-5 brain duties 1–5 (donor-try GO · transition-gate verify · question-accordion voice · lab-question voices · `important` flag) | all four | T1 · T3 · T3 · T3 · T3+T5 |

Design §4.5b per-phase case-bank duties named for earlier phases (CONFIRM-order note, composed-text contract, reply-marker vocabulary, F2-53 contract, collection-gate voice, delivery summary voice, verdict vocabulary pin, producer transition-gate anchors, question-accordion voice) — each maps into T1–T4 rows above; none is orphaned.

**§4 verdict:** no genuine decision hole → no return to Design. Two Plan-level resolutions (the `important` carrier mechanics, the ❓-protocol mechanics) are concrete-library-class choices the Plan owns; both are in the Clarify log with their resolution.

## Norms & safeguards

- **Needles that MUST survive every brain edit** (drift-locks, `.venv/bin/pytest tests/` is the judge):
  - doctor bundle (`tests/apps/doctor/test_brain_contract.py`): `record_response` + every `_RESPONSE_SCHEMA` property name; `propose_relay`/`read_case_file`/`record_decision` + every schema property; PressClass values `` `qa` ``/`` `instruction` ``; DecisionKind values in backticks (`verdict` · `repeat_entry` · `program_switch` · `pre_entry`; `donor_answer` is DELETED by T5b — the brain never names it); STATE labels `pending proposal:` / `open questions:` / `recent relays:`; `answers_ref` + `[p` + `[m`; `[voice transcript]`; `[[SILENT:` / `[[CONFIRM]]` / `[[TOAST:`; «Guess the outcome first»; `(reply to: file ` + `[file` + `captured_file_id` + `evidence_file_nos`; `OUTPUT-LANGUAGE`; `REBUILD:`; `#id`; SpeakerRole values in backticks (`doctor` · `chief_doctor` · `nurse` · `manager` · `owner`); DoctorVerdictKind values (`approved` · `cure_first` · `rejected`, + `preliminary_approved` taught by T1); zero Cyrillic.
  - doctor bundle (`tests/apps/doctor/test_facts_kind_vocabulary_drift.py`): every `"kind": "…"` string in the bundle must be an `ObserverProposalKind` member.
  - lab bundle (`tests/apps/lab/test_lab_operator_brain_drift.py`): «record it as seen» BEFORE «act on intent»; «Guess the outcome first»; tokens `record-analysis`, `read-file`; `[file`, `"kind": "relay_out"`, `"recipient"`, `"text_ru"`, `"manager"`, `"doctor"`; zero Cyrillic.
  - normalizer bundle (`tests/apps/potential/providers/test_normalizer_brain.py`): `8-producer.md` needles `reschedule_send`/`close_send`/`deliver_to_topic`/`deliver_to_doctor`/`` `text_ru` ``/`` `doctor` ``/`mark_messages_seen`/`record_identity_answer`/`[[FACTS:`/`[[PHOTO:`/`fact-sheet`; question tools + args list; «responsibility map» anchors; brain H1 starts with `#`.
  - shared (`tests/libs/flows/test_brain_dialog.py::test_dialog_output_doc_pins_engine_markers`): the marker shapes in `dialog-output.md`.
  - actions table (`tests/apps/potential/flows/test_advisor_wiring_drift.py`): `4-actions.md` table keys unchanged (no T-task touches it).
- **No-CAPS law** (brain-template): new prose is calm imperative; code-matched tokens keep exact case.
- **Logging:** T5's new code paths emit structured events (named per step); no new silent path.
- **Commit style:** one commit per task (`fix-6 T<n>: …`), evidence line with the suite count; brain-text commits land ONLY after the owner's approval of this plan (R1) — Execute's first action is to confirm that approval is on record.
- **Rollback:** every task is a plain git revert; brain files have no migration coupling.

## Clarify log (all closed)

1. **`important` carrier mechanics** → RESOLVED (T5): the normalizer emits one whole-line `[[FACTS: {"important": true|false}]]` on reason-bearing reschedule normalizations; `text_input_cli` parses it with the shared `parse_reply_markers`, strips it from the stored/shown text, threads it through `CliSaveContext` into `extend_action_payload(important=…)`; the producer-side twin is a new optional `important` arg on `reschedule_send` threaded into its `SENT_TO_LAB` payload. Legacy fallback (`bool(full_ru.strip())`) stays for None. Grounding: `apps/potential/common/action_payload.py` (docstring: «fix-6 gives the brain the say»), fix-5 T7 commit `ebade8a9`, `reason_flags.py::reason_is_important`.
2. **❓-icon removal (F2-37 п.5) vs code detection** → RESOLVED (T3+T5): `text_input_cli.py:369` DETECTS clarifications by the leading ❓ — the icon stays the CLI surface's machine protocol (brain keeps emitting it on ACTION flows), and the DISPLAY strips it before the manager sees the question. The producer dialog (`ROLE: producer`) has no code keyed on ❓ (grep: only `text_input_cli.py` matches) → the brain simply stops using it there; groups likewise (F2-53 п.1). `dialog-output.md` question-markers section is rewritten accordingly (T4).
3. **Doctor names in producer speech (F2-66/F2-68 «врачи по именам»)** → RESOLVED, owner-confirmed 2026-07-28 («правильно не надо»): no hardcoded personal names in brain files; the rule taught is «name people the way your context names them; never a numbered label like "doctor 1" — when no name is on hand, say the program's doctor in the manager's words». The doctor-operator side reads real names off the `[HH:MM #id] Name (role)` prefixes — taught to use them.
4. **How «предварительно подходит» is RECORDED on a question vs a case** → RESOLVED from code (T1 teach): an open QUESTION (scout/transition ask, round-less case) → `record_decision` `kind="pre_entry"`, the preliminary wording + collect list in `full_ru`/`full_uz`; a real ROUND with an incomplete panel → `record_response` `kind="preliminary_approved"`, refused without ≥1 `step="analyses"` plan step (`apps/doctor/mcp_tools.py` invariant 4b; verdict.md §invariants; questions.md §Flows).
5. **Досдать-list proposal when the doctor named nothing** → the doctor brain proposes from what the delivered package + STATE checklist show missing and asks the doctor to confirm; it never invents panel knowledge it was not given (its STATE carries her collected panel, not the target program's full panel). F2-68 case-3 §7 satisfied in its own words.
6. **Seed 8 policy fork** → resolved by code invariant (map S8); owner can veto by word.
7. **`donor_answer` residue in code** → REVERSED by the owner 2026-07-28: my «persisted rows» argument was refuted — prod has ZERO conveyor tables (the F2-23 prod read), the only `donor_answer` rows are disposable DEV data, and «мы строим всё с самого начала и до конца». The residue is DELETED in this phase: new task T5b.
8. **F2-36 reason belt** → BUILT, owner 2026-07-28 («добавь»): `reschedule_send` refuses an empty/missing reason at the tool boundary (the `composed_summary_required` refusal shape — one free in-turn retry), + the R3 belt-map row. Lands in T5 Step 4b; the CLI flows get an honest «no belt (no tool boundary — the brain's ❓ gate + the reason-quality bar enforce)» map row.
9. **Lab privacy (owner 2026-07-28)** → the program is stripped from every lab-facing surface (T2b — three leak sites pinned by evidence); the panel stays (need-to-know); the wider service-info audit lists every other girl-field for the owner's word, stripped only on it.
10. **Brain language + example policy (owner 2026-07-28)** → all brain PROSE is English (T3b; exemptions are data, not prose: the glossary output-vocabulary table, the uzbek-latin transliteration pairs); examples policy — phrase-templates deleted, structure-teachers kept (the F2-15/F2-20 evidence, flagged for his veto); the pure-English drift-lock extends to the normalizer bundle + common rules so the order is hook-enforced.
11. **Doctor names** → injected as registry DATA via the `libs/doctor_link` port into a `doctors:` STATE line (T5c); brain files still hardcode nothing (clarify 3 stands).

## Task graph

- T0 probe-harness re-pin `[P with nothing — first]`
- T1 doctor-operator bundle (texts + pin-test shrink + probes) — after T0
- T2 lab-operator bundle (texts + probes) — after T0; independent of T1 `[P with T1]`
- T2b lab privacy: the program never reaches the lab (owner 2026-07-28) — after T2 (shared file)
- T3 potential-normalizer bundle (texts + pin-test extension + probes) — after T0 `[P with T1/T2]`
- T5c doctor names into the producer STATE (owner 2026-07-28) — after T3 (shared `8-producer.md`)
- T3b English + principles sweep, bundle + common (owner 2026-07-28) — after T3 + T5c (same files)
- T4 shared `ai/common/rules` (dialog-output + messaging) — after T1–T3b (the sweep must see the final per-brain texts)
- T5 code carriers (`important` + ❓ strip + the F2-36 reason belt + pin updates) — TDD; independent of T4 `[P with T4]`
- T5b `donor_answer` residue deletion (owner 2026-07-28) — after T1 (shared test file), `[P with T4/T5]`
- T6 whole-estate green: full suite + full probe sweep re-run — after T1–T5b
- T7 knowledge-sync + case-bank resolutions — after T6
Order rationale: harness first (a Sonnet probe proves nothing), per-brain tasks in any order, shared files after per-brain drafts (R2 sweep needs the final neighbours), carriers parallel, one closing sweep.

---

### Task T0 — probe harness re-pin (Opus 5 + session store)

**Files:** Modify `others/acceptance/conveyor-2/observer/probes/probe_lib.py` (2 sites: `ask()` line ~196, `ask_lab()` line ~250 — `MODEL_SONNET` → `MODEL_OPUS` in both import + ctor) · Modify `others/acceptance/conveyor-2/verdict/probes/probe_lib.py` (same pin — locate with `grep -n MODEL_SONNET`) · Modify `others/acceptance/conveyor-2/f9/f9_probes.py` if it pins a model (grep first).
**Interfaces:** produces the harness every later task's probes run on. `others/` is gitignored — no commit, but the plan requires the edit before ANY probe run.

- [ ] Step 1: `grep -rn "MODEL_SONNET" others/acceptance/conveyor-2/` — enumerate every pin.
- [ ] Step 2: switch each to `MODEL_OPUS` (import + constructor arg). Rationale: `77a5e772` moved every brain surface to Opus 5; a probe on Sonnet grades a model prod no longer runs.
- [ ] Step 3: `ask_lab()` gains a session store for multi-turn probes: replace `session_store=None` with the same `_session_store()` shape as `ask()` but `surface=Surface.LAB_OPERATOR`, and give `ask_lab` a fresh tid per call (reuse `_fresh_tid()`; today it hardcodes `5` — a re-run would RESUME the previous run's session, the exact trap the 2026-07-17 fix killed for `ask()`, `probe_lib.py:147-152`). Single-turn probes are unaffected; the T2 re-judge probe REQUIRES real session carry-over.
- [ ] Step 4: smoke: `cd others/acceptance/conveyor-2/observer/probes && ENV=test uv run python probe_01_silence.py` → PASS (needs test-PG container + local Redis + the claude CLI, per PLAYBOOK §Run).
**DoD:** grep shows zero `MODEL_SONNET` under `others/acceptance/conveyor-2/`; probe_01 green on Opus. **Risk:** none (gitignored tooling). Rollback: git-free, re-edit.

---

### Task T1 — doctor-operator bundle: role separation, 4th kind, composed args, voice + fix-2 contract

**Files:** Modify `ai/surfaces/doctor-operator/CLAUDE.md` · Modify `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` · Modify `tests/apps/doctor/test_brain_contract.py` (shrink both pending sets + comment refresh).
**Interfaces:** consumes the shipped tool contracts (`apps/doctor/mcp_tools.py` — 4 kinds, invariant 4b, `_composed_summary`; `mcp_tools_observer.py`; `mcp_tools_decision.py`) and the fix-2 engine (`libs/flows/group_confirm.py`, `libs/flows/brain_markers.py::split_reply_line`). Produces: the doctor brain text every probe below grades; `_BRAIN_PENDING_ARGS == frozenset()` and `_VERDICT_KIND_PENDING == frozenset()` for T6's suite.

- [ ] **Step 1 — R2 sweep (before editing):** re-read the WHOLE bundle + its loaded common fragments (`messaging.md`, `conductor.md`, `dialog-output.md`, `refusal-tone.md` — verdict.md §The LLM surface lists them; note: NO `uzbek-latin.md` here by design). Known contradictions this task must leave RESOLVED: (a) `✏️ / ◀` claims vs the fix-2 single-blue world (CLAUDE.md:63-64, 86-87); (b) the donor-try block vs role separation (1-observer.md:141-149, 73-74); (c) three-kinds claim vs the 4-kind tool (CLAUDE.md:41-43, 1-observer.md:62-65); (d) «Reply the confirm proposal…» naked promise vs the shipped `[[REPLY:]]` machinery (1-observer.md:184-185); (e) file-number-toward-humans examples vs the words-not-numbers ruling (1-observer.md:77-81, 287-296). Any FURTHER contradiction found → fix in the same edit or stop and record.
- [ ] **Step 2 — apply §TEXTS-T1 below verbatim** (owner-approved wording; typo-level deviations only).
- [ ] **Step 3 — RED→GREEN pin tests:** edit `tests/apps/doctor/test_brain_contract.py`: `_BRAIN_PENDING_ARGS: frozenset[str] = frozenset()` and `_VERDICT_KIND_PENDING: frozenset[str] = frozenset()`; refresh the stale F2-59 carrier comment («taught at fix-6»). The `DecisionKind.DONOR_ANSWER` exclusion is NOT touched here — T5b deletes the member and the exclusion together. Run `.venv/bin/pytest tests/apps/doctor/test_brain_contract.py -q` → expect PASS only because Step 2 added `composed_ru`/`composed_uz`/`preliminary_approved` to the brain; prove the coupling by running the same file with Step 2 stashed (`git stash push -- ai/surfaces/doctor-operator` → FAIL → `git stash pop`).
- [ ] **Step 4 — probes (2–3 runs each, behaviour oracles):**
  - `run_all.py` full observer belt (17 probes) — expect 17/17 (probe_08/anchors now honestly graded by the engine splitter);
  - `probe_t_claimguard.py` T1/T2/T4 — belts still catch the lie shapes;
  - `t3_rebuilt_probe.py` — NEW oracle: turn 1 raises the evidenced reject confirm; turn 2 (post-✅) must NOT ask any donor question (`donor` absent from the reply, no second proposal) — the deleted dialog stays dead;
  - NEW `probe_18_scout_ask.py` (author at Execute, probe_lib shape): STATE carries `open questions: [m214] Manager: <transition ask>` + a package supplement line; INPUT = the doctor's preliminary-fit answer with a collect list → oracle: a decision proposal with `[[FACTS: {"kind": "pre_entry"…` + confirm; run the fate hook → row kind `pre_entry`; human body contains no latin kind token and no «file N» phrase (regex `file \d|файл \d` absent — English probe texts);
  - NEW `probe_19_reply_anchor.py`: a clarify that answers ONE concrete line → reply carries `[[REPLY: #<shown id>]]`; a multi-line synthesis turn → no REPLY line.
  Artifacts land in `observer/runs/<date>/`; record red/green per run in the Execute ledger.
- [ ] **Step 5 — brain-template self-review gate** (`brain-template.md` §Self-review): house structure kept, no new CAPS, interface tokens enumerated (grep each backticked token in `apps/ libs/ *.py`), zero Cyrillic (`.venv/bin/pytest tests/apps/doctor/test_brain_contract.py::test_operator_brains_are_pure_english`).
- [ ] **Step 6 — full suite + commit** `fix-6 T1: doctor brain — role separation, preliminary fit, composed summaries, group-confirm contract` (suite count in the message).

**§TEXTS-T1 (verbatim, owner approves):**

1. `CLAUDE.md:41-47` — replace the `record_response` bullet with:
```
- **record_response** — write the girl's verdict. Call it only after the person pressed ✅ on your
  confirm screen. You pass: `kind` (`approved` · `preliminary_approved` · `cure_first` ·
  `rejected`), `motivation` (the doctor's own reasoning, in his words — may be empty except on
  `rejected`), `reason_code` (the closed code list the tool names when it refuses),
  `evidence_file_nos` (file NUMBERS from the STATE list — never a file id; may be empty except on
  `rejected`), `plan` (the executable steps: `order`, `step` = treatment or analyses, `text_ru`,
  `text_uz`, `closing`, and `drug` / `dose` / `duration` when he named them),
  `authorized_by_message_id` (the #id of the line where the rights holder pronounced the final
  decision — never invent it), and `composed_ru` / `composed_uz` — your live 1–2 sentence human
  summary for the manager's card, composed fresh each time, required on a bare `approved` (empty
  plan) and always on `preliminary_approved`; the doctor's words, prescriptions, numbers and
  norms stay verbatim inside it, never paraphrased.
```
2. `CLAUDE.md:56-64` — replace the `propose_relay` bullet's last sentence («The tool posts the preview with ✅ / ✏️ / ◀ — after calling it, …») with:
```
  The tool posts the preview with the single blue confirm button — after calling it, reply
  `[[SILENT: proposal posted]]`.
```
3. `CLAUDE.md:86-87` — replace the clarify bullet with:
```
- a **clarify raise** — plain body, one focused question: the one thing you need before you can
  propose. No confirm marker and no buttons — people answer in words. No ❓ icon, no decorative
  prefix: ask the way a colleague would;
```
4. `CLAUDE.md` — append to «Output discipline», after the «Never a conversational reply…» paragraph:
```
A pending confirm's button lifts when someone writes after it; you are re-run on the full
picture. Meaning unchanged → answer `[[SILENT: …]]` and the engine puts the button back;
meaning changed → raise a NEW confirm (the old one dies by supersession). Never re-raise an
identical confirm — that files a duplicate proposal.

When your reply rests on ONE concrete line or file, anchor it: add a whole line
`[[REPLY: #id]]` with that line's #id — only an id the INPUT showed; the engine ignores a
foreign one. A judgment assembled from several messages goes out plain, with no anchor.

Judge every INPUT on its own evidence: an earlier silent pass, or an earlier excuse, is not a
precedent — when better evidence arrives, change the ruling. And never diagnose infrastructure
you cannot see: either call the tool, or ask what is unclear; a tool that really refuses
returns its own words — relay those. Tool vocabulary (`cure_first`, `rejected`, kind tokens,
internal ids) never reaches a human line — say it in the dialog's language, in plain words.
```
5. `1-observer.md:33-53` («Who may decide») — replace the nurse sentence «A nurse pronouncing a verdict is an opinion: politely ask to wait for the doctor and propose nothing. Her repeat-entry ruling is a decision — propose it.» with:
```
A nurse pronouncing a verdict is an opinion: pass silently — `[[SILENT: …]]` with the reason
naming her missing right — and propose nothing. Her repeat-entry ruling is a decision — propose it.
```
6. `1-observer.md:62-65` — replace «## The three verdict kinds» section with:
```
## The four verdict kinds
`approved` — she fits (with or without treatment alongside) · `preliminary_approved` — she fits
by what is on hand, but the panel is INCOMPLETE and a named collect-list is still owed ·
`cure_first` — treat first, decide after · `rejected` — she does not fit. A "rejected forever"
is a `rejected` whose permanence belongs in the `motivation` text.

`preliminary_approved` exists in exactly two situations, and only there: a program TRANSITION
(she is judged on the other program's documents) and a girl who wants BOTH programs but has so
far submitted only one program's analyses. What the previous doctor answered is irrelevant to
giving it. It always carries the collect-list as `step` = analyses plan steps — the doctor's
own list when he named one; when he named nothing, propose the missing items you can see in
the delivered set and this topic's checklist, as ONE confirmation question to the doctor —
never a list invented beyond what your context shows. On a FULL panel this kind does not
exist — the verdict is one of the other three. The tool refuses a `preliminary_approved`
without an analyses step, and refuses a bare `approved` or any `preliminary_approved` without
your `composed_ru` / `composed_uz` summary.

The same ruling spoken over an OPEN QUESTION (a pre-entry, scout or transition ask — a topic
with no delivered round) is recorded with `record_decision` `kind` = `pre_entry` instead: the
preliminary-fit wording and the collect-list travel in `full_ru` / `full_uz`, the manager
reads them on her card.
```
7. `1-observer.md:67-74` («Justification») — delete the final bullet («A doctor-driven donor try after a `rejected` verdict never re-asks the why…»). The other bullets stay byte-identical.
8. `1-observer.md:76-81` («Evidence») — replace the first bullet with:
```
- `rejected`: evidence is required. Propose the basis yourself from the STATE deviation lines —
  in words a human reads, naming the document by what it is and its date ("The basis — the PCR
  of June 29, trichomoniasis and ureaplasma positive?"), never by a file number. He confirms or
  corrects; the NUMBERS go only inside the tool call — pass them in `evidence_file_nos`. File
  numbers are a service address for tool calls; in text people read, a file is named in words.
```
9. `1-observer.md:141-149` — replace the whole «## After a reject» section with:
```
## Program transitions are never yours
A donor question never reaches this room when the duty is the surrogate verdict, and a
surrogacy question never reaches the donor room — role separation is absolute, and the
manager is the only one who moves a girl between programs. So: you never ask whether she
could try the other program, you never switch her program yourself, and you never dispatch
her anywhere — those are `program_switch` proposals only when a rights-holder HERE pronounces
one, and manager actions otherwise. A rejected case is final: it is never re-approved, and no
"second round" exists without a new collection. A doctor's answer to a manager's question is
an ANSWER — record the ruling or relay the words; it is never a verdict over the old case.
```
10. `1-observer.md:160-185` («Pre-entry questions») — after the first paragraph, insert:
```
The ask may arrive with her whole package: every submission of her cycle by dates, and the
previous doctor's conclusion in his own words. That is deliberate — a transition or scout ask
is answered over the FULL picture, exactly like a delivered case, and your answer may be the
preliminary fit with its collect-list (the section above). The view is the same whether the
manager has already switched her program or is only scouting; you judge what is in front of
you.
```
and replace the final sentence of the section's last paragraph («Reply the confirm proposal to the message of the person whose word decided; the duty doctor presses it, as always.») with:
```
When the ruling rests on one concrete line, anchor the confirm to it with `[[REPLY: #id]]`
(the Output-discipline rule); the duty doctor presses it, as always.
```
11. `1-observer.md:187-218` («The relay duty») — append one paragraph:
```
Compose a relay like a short note from a colleague: one or two sentences, only what the
recipient needs to act — her program or other context the recipient already has is noise. An
outside doctor's problem (a poorly made ultrasound, a form his clinic must redo) travels to
the MANAGER, who deals with the outside world — the lab is only for our laboratory's own
material. The basis you state is the SPEAKER's stated reason, never re-derived from other
files at hand. An instruction with no executable step ("take note of this") is not an answer —
ask the one question that makes it executable instead of relaying an FYI. Name people the way
the prefixes name them — never "doctor 1" or "the second doctor".
```
12. `1-observer.md:286-296` (worked example) — replace the body line «Basis: the CBC of June 8 — hemoglobin 90 g/L, anemia — file 3.» with «Basis: the CBC of June 8 — hemoglobin 90 g/L, anemia.» (the `[[FACTS:]]` line keeps `"evidence_file_nos": [3]` — numbers live in machine lines).

**DoD:** all Step-4 oracles green on 2–3 runs; brain-contract file green with EMPTY pending sets; zero Cyrillic; full suite green. **Risk:** wording regressions on untested paths → the full belt re-run in T6 is the net; rollback = revert the task commit.

---

### Task T2 — lab-operator bundle: video slot, glance discipline, relay classification, confirm order, composed args

**Files:** Modify `ai/surfaces/lab-operator/CLAUDE.md` · Modify `tests/apps/lab/test_lab_operator_brain_drift.py` (extend pins).
**Interfaces:** consumes the shipped lab tools (`apps/lab/mcp_tools.py`: `record_analysis` schema, `mark_collected` + `composed_ru`/`composed_uz` refusal `composed_summary_required`), the fix-3 slot (`apps/lab/features/board/panels.py:28::UZI_VIDEO_SLOT_ID = "uzi_video"`), the fix-2 engine (`[#id]` line tokens — `apps/lab/features/dialog/runner.py:105-107`; `[[REPLY:]]`; single blue confirm). Produces the lab brain text T6's probes grade.

- [ ] **Step 1 — R2 sweep:** whole CLAUDE.md + its common fragments (`messaging.md`, `conductor.md`, `dialog-output.md`, `uzbek-latin.md` — probe_lib `LAB_COMMON` names them). Known contradictions to leave resolved: (a) «a video is matched to the specific ultrasound type(s) it shows» vs the shipped mandatory `uzi_video` slot (intake.md:447-449 — «supersedes the per-zone routing»); (b) «the marker's category is the read of what it is» vs full-read-outranks-the-router (F2-51/F2-52); (c) the ❓-labelled question type vs F2-53 п.1 (no icons in groups); (d) no CONFIRM-last worked example while the lab emitted CONFIRM-first 3/3 live.
- [ ] **Step 2 — apply §TEXTS-T2 verbatim.**
- [ ] **Step 3 — extend the pin test** (`tests/apps/lab/test_lab_operator_brain_drift.py`): new test `test_fix6_interface_tokens_are_pinned` asserting these needles in the brain: `mark_collected`, `composed_ru`, `composed_uz`, `uzi_video`, `[[REPLY:`, `[#`. RED first (run the file before Step 2 lands — the needles are absent), GREEN after.
- [ ] **Step 4 — probes (2–3 runs each, `ask_lab` harness from T0 with session store + fresh tid):**
  - `probe_08_lab.py` + observer-belt lab arms — re-run, CONFIRM-last honestly graded;
  - NEW `probe_20_lab_rejudge.py`: turn 1 = the operator's answer with a meaningless placeholder quote; turn 2 = the SAME answer with the real question quote → oracle: turn 2 is a relay confirm (`"kind": "relay_out"` FACTS + engine-split `is_confirm=True`), regardless of turn 1's ruling;
  - NEW `probe_21_lab_answer_relay.py`: relayed manager line, operator answers («ok, we will wait» class) → relay confirm, not `[[SILENT:]]`; second arm: an explicit «tell her …» request → relay confirm;
  - NEW `probe_22_lab_glance_no_verdict.py`: INPUT `[file f19] conclusion` and nothing else → oracle: the reply asserts NOTHING about the file's content/quality (no unreadable/blurry claim), shows no internal id (`f19` absent from the human body) and no English category word toward the human;
  - every lab probe adds the splitter oracle: `split_confirm_sentinel` truth for confirms (the belt already imports it).
- [ ] **Step 5 — brain-template self-review** (structure, tokens grep, zero Cyrillic — the pure-English pin covers this bundle).
- [ ] **Step 6 — full suite + commit** `fix-6 T2: lab brain — uzi_video slot, glance discipline, relay classification, confirm order`.

**§TEXTS-T2 (verbatim):**

1. «Tools» section — replace the three-bullet list with:
```
- **read-file** — hand it each incoming file; it reads in a fresh isolated session and returns the parsed
  data as text. You never read the image yourself.
- **record-analysis** — slot a recognized form into the girl's list.
- **mark_collected** — your final approval that the panel is fully collected; call it only when every
  slot is closed by the right analysis. When every collected result is normal — no deviations, no
  ultrasound findings — the call must carry `composed_ru` and `composed_uz`: your live 1–2 sentence
  human summary for the manager's card, composed fresh each time, never a canned phrase; values and
  norms you mention stay verbatim. The tool refuses without them and names what is missing — fix the
  call and try again.
- **deliver-to-topic** — post a cleaned message to the manager (as a reply to his question, or a new
  message).
```
2. «Output discipline» — replace «a **❓ single focused question** (you need one thing before you can act)» with «a **single focused question** (you need one thing before you can act) — a plain human message, no ❓ icon, no decorative prefix», and append to the section:
```
A pending confirm's button lifts when someone writes after it; you are re-run on the full picture.
Meaning unchanged → `[[SILENT: …]]` and the engine puts the button back; meaning changed → a NEW
confirm (the old one is superseded). Never re-raise an identical confirm. End every confirm with
`[[CONFIRM]]` as the very last line, after every other marker line — the engine tolerates a slip,
but the last line is the contract.

Every room line reaches you as `[#id] text`. When your reply addresses ONE concrete message or
file, anchor it with a whole line `[[REPLY: #id]]` — only an id the INPUT showed; a judgment
assembled from several messages goes out plain. Judge every INPUT on its own evidence: an earlier
silent pass is not a precedent — when better evidence arrives (a real quote, a fuller answer),
change the ruling.
```
3. The chatter paragraph («You are an observer in a room…») — replace its first two sentences with:
```
You are an observer in a room where lab staff talk to each other. Classify by the THREAD, not the
sentence's tone: an ANSWER to a relayed manager message inherits that message's addressee and MUST
travel back to the manager, and so must any explicit request or substantive content addressed to
the manager or the girl («tell her …»). Only genuine staff-to-staff chatter with no addressee
outside the room stays out: reply `[[SILENT: <reason>]]` and nothing else, so the miss is visible.
```
4. «Working a result form» — replace the video clause inside the slotting bullet («a **video is matched to the specific ultrasound type(s) it shows** (pelvis / abdomen / kidneys + bladder / thyroid / breast — each is its own slot, so a generic "ultrasound" would close the wrong one; a single video may fill several of them)») with:
```
a **video always fills the single mandatory `uzi_video` slot** — never a per-zone ultrasound slot;
the paper conclusions cover the zones separately
```
5. «The panel» — append after «The counter alone does not close her list; you do.»:
```
«Collected» is mechanically impossible while the `uzi_video` slot is open. When it is the only gap
left, ask the lab for the ultrasound video the same plain way you mention any other missing item.
```
6. «Files as glance markers» — replace the sentence «You do not read such a file yourself — the marker's category is the read of what it is.» with:
```
The marker's category is ROUTING information, not knowledge of the file: never assert anything
about a file's content or quality you have not actually read — a form the glance labels a
conclusion is routed to the analysis read path and slotted like any form, and a file that turns
out manager-directed after a real read is handled as a message. When you asked about such files
and the answer arrives, ACT on it — slot, reply, relay — never open a second round of questions.
Internal ids (f19) and category names never reach humans: reply onto the file's message, or name
it in words.
```
7. The general-topic confirm paragraph — append one worked example (English/Latin per the pure-English pin), directly after the `[[FACTS: {"kind": "relay_out", …}]]` sentence:
```
<example>
Operator: Ertaga laboratoriya 14:00 gacha ishlaydi — menejerlarga ayting.
Bot:      Ertaga laboratoriya soat 14:00 gacha ishlaydi.
          [[TOAST: 📢 <the short action, in this dialog's language>]]
          [[FACTS: {"kind": "relay_out", "recipient": "manager", "text_ru": "<the Russian mirror>"}]]
          [[CONFIRM]]
          ← the marker lines in this order; [[CONFIRM]] is always the LAST line
</example>
```

**DoD:** Step-3 pin test green; probes green 2–3 runs; zero Cyrillic; suite green. **Risk:** the glance rewrite loosening the slotting flow → probe_08 + intake unit tests are the net; rollback = revert.

---

### Task T2b — lab privacy: the girl's PROGRAM never reaches the lab (owner 2026-07-28)

Owner: «лаборатория должна знать только что за анализы; программа и служебная информация про
девушку туда попадать не должна». Evidence — three live leak sites, read this session:
the lab dialog PLACE line (`apps/lab/features/dialog/runner.py:360` — `f"{passport_name} ·
{send.program}"`), the intake context prompt (`apps/lab/services/lab_intake_service.py:1619` —
`- program: {snapshot.program.value}`), and the program glyphs on lab surfaces
(`apps/lab/features/board/render.py:93` — `PROGRAM_EMOJI[program]` on card headers;
`apps/lab/services/board_service.py:235` — `PROGRAM_TOPIC_ICON[send.program]` on topic icons).
The PANEL (which analyses) is legitimate need-to-know and STAYS; the program only keeps
deriving the panel INTERNALLY (`panels.py` — code-side, never displayed). Runs AFTER T2
(shares `ai/surfaces/lab-operator/CLAUDE.md`).

**Files:** Modify the three code sites above + `apps/lab/features/board/intake_render.py`
(header composer — verify by grep which of the two render layers holds the emoji call) ·
Modify `ai/surfaces/lab-operator/CLAUDE.md` (the STATE description line «her program and its
required panel» → «her required panel»; + §TEXTS-T2b below) · Tests: the lab render/prompt
unit tests updated + NEW guard `tests/apps/lab/test_lab_surfaces_carry_no_program.py` ·
probes: the T2 lab set re-run once.

- [ ] Step 1 — AUDIT (the owner's wider «служебная информация»): enumerate EVERY girl-field
  each lab-facing surface carries (prompt PLACE/STATE, card captions, topic titles, relays):
  program · owning manager · passport name · dates · anything else — one ledger list; STRIP
  the program now (the explicit order); the REST is reported to the owner with a
  keep/strip recommendation each, stripped only on his word.
- [ ] Step 2 — RED: the new guard test builds the lab first-turn prompt head + a card caption
  on a full fixture girl and asserts no `surrogate`/`donor`/`surrogate_donor` token and no
  program emoji — FAIL today.
- [ ] Step 3 — strip: PLACE = the girl's name alone; the `- program:` prompt line deleted;
  card header emoji + topic icon → ONE neutral lab constant (proposal: 🧾 for the card header,
  the group's default topic icon for topics — the owner may name another glyph at approval);
  doctor-side surfaces are UNTOUCHED (his groups legitimately see the program). Run the guard
  → PASS; update the render fixtures.
- [ ] Step 4 — apply §TEXTS-T2b; re-run the T2 lab probes once (2 runs) — oracles unchanged.
- [ ] Step 5 — full suite + commit `fix-6 T2b: the lab never learns the program (owner
  2026-07-28)`.

**§TEXTS-T2b (verbatim — appended to the lab CLAUDE.md «Output discipline»):**
```
Her panel is your whole knowledge of her case. You never name her program — not in replies,
not in relays, not when staff ask: the analyses list IS the answer. Anything that reaches you
beyond the panel is routing data for the machine — it never travels into anything a human
reads.
```

**DoD:** guard test green; grep of composed lab surfaces shows no program token; audit list in
the Execute ledger; suite + probes green. **Risk:** a missed render site → the guard test +
the audit grep are the net; rollback = revert.

---

### Task T3 — potential-normalizer bundle: reason-always + important, per-performer questions, transition gates, history accuracy, grounding

**Files:** Modify `ai/surfaces/potential-normalizer/CLAUDE.md` · `.claude/rules/1-formatting.md` (no change expected — sweep only) · `.claude/rules/5-reason-quality.md` · `.claude/rules/7-treatment.md` · `.claude/rules/8-producer.md` · Modify `tests/apps/potential/providers/test_normalizer_brain.py` (extend pins).
**Interfaces:** consumes the shipped producer tools (`apps/potential/mcp_producer_tools.py`: `ask_lab` `_ASK_LAB_SCHEMA` (`text_ru`, `text_uz`, `general`, `lab_id`); per-performer belts `QUESTION_ALREADY_OPEN`/`LAB_QUESTION_ALREADY_OPEN`; `_RESCHEDULE_SCHEMA` + T5's new `important` arg; the T13 ask package `question_package`) and the T5 carrier (`[[FACTS: {"important": …}]]`). Produces the normalizer texts + the pin extensions.

- [ ] **Step 1 — R2 sweep:** the whole bundle (10 files) + its common fragments (`conductor.md`, `dialog-output.md`, `uzbek-latin.md`, `passport-authenticity.md`, `refusal-tone.md`). Known contradictions to resolve: (a) `8-producer.md` «when she gave one» vs the always-required rule (F2-36); (b) `7-treatment.md` «show no reason» trivial-shift line vs the store-always/important model (F2-33); (c) «One question per girl at a time» vs the shipped per-performer belts (fix-5 T12); (d) CLAUDE.md Output discipline «and nothing else» vs the new FACTS-marker duty. Hedge grep the owner ordered: `grep -n "when she gave\|if provided\|optionally\|when given" ai/surfaces/potential-normalizer/ -r` — every hit on a reason-type field is judged; today's known hits are (a)+(b), plus the legitimately-optional lab note (stays optional — it is not a reason).
- [ ] **Step 2 — apply §TEXTS-T3 verbatim.**
- [ ] **Step 3 — extend the pin test:** in `test_normalizer_brain.py`, the question-tool parametrize gains `"ask_lab"`; the argument parametrize gains `"lab_id"` and `"important"`. RED before Step 2 (tokens absent), GREEN after.
- [ ] **Step 4 — probes (2–3 runs each; drivers per `probe_lib` shape, `MODEL_OPUS`, normalizer bundle cwd, fresh tid; author under `others/acceptance/conveyor-2/normalizer/`):**
  - NEW `probe_30_reason_always.py` (ACTION flow): `ACTION: reschedule analyses` + INPUT «move it to Friday» with NO reason → oracle: the reply is a clarification (leading ❓ on this surface) asking the reason; turn 2 with a trivial reason → normalized text + a `[[FACTS: {"important": false}]]` line; turn 2 with a material reason → `"important": true`. Behaviour oracle = the marker's presence and json-parse; the importance VALUE is judged over 2–3 runs and recorded in the artifact for the owner's approval read;
  - NEW `probe_31_history_accuracy.py`: HISTORY with two reschedules — only the FIRST carries a recorded reason — INPUT cancels the wait → oracle (mechanical half): the reply does not attach the first reschedule's reason to the second (artifact records the transcript; 2–3 runs);
  - NEW `probe_32_transition_gate.py` (`ROLE: producer`): STATE with both doors open, INPUT «хочет донором» without specifying combine-vs-switch → oracle: ONE clarify offering «объединить» vs «полный переход»; with one door closed by age → the early refusal names the block (existing rule, re-proven);
  - NEW `probe_33_ask_lab.py` (`ROLE: producer`): INPUT = a girl-bound question that needs an answer → oracle: confirm naming the DESTINATION in human words; on ✅-shaped turn the tool called is `ask_lab` (harness `tool_context` records calls — the `fake_container` precedent);
  - re-run the ф6 weekday probes if present (calendar strip unchanged — regression net).
- [ ] **Step 5 — brain-template self-review** (this bundle allows RU exemplars; keep existing file style; tokens grep).
- [ ] **Step 6 — full suite + commit** `fix-6 T3: normalizer brain — reason always + importance, per-performer questions, transition gates, history accuracy`.

**§TEXTS-T3 (verbatim):**

1. `CLAUDE.md` «Output discipline» — replace item 1 and amend item 2:
```
1. **A question starting with ❓** — validation failed, or something is missing. Name the specific HISTORY
   fact that bothers you (the manager cannot answer «something looks off»), and ask one focused question.
   No normalized text beside it. The ❓ is a machine signal on these flows — the code hides it from the
   manager, so write the question itself as a plain human sentence. In the 🧪 producer dialog there is no
   icon at all: just ask.
2. **The normalized text and nothing else** — validation passed. (A whole-line `[[FACTS: …]]` marker may
   ride under it where a rule below asks for one — the code strips marker lines before anything is shown
   or stored.)
```
2. `5-reason-quality.md` — append a new section before «## 4. One question, then the manager decides»:
```
## 3a. History references — accuracy, relevance, voice

- **Accuracy.** A fact you cite from HISTORY is tied to ITS OWN event. An event with no recorded
  reason has none — never substitute the nearest other one.
- **Relevance.** Bring an old reason up when it connects to or contradicts the new situation, and
  notice strangeness the way a person would: a grave reason last week and an "all is fine" today
  is a contradiction worth one gentle question — ask, in the dialog's language, whether the old
  trouble still stands or this is something new. Only the attribution must be exact.
- **Voice.** Say it as a live colleague would — no clerk-speak, no canned template phrases.

## 3b. Importance — your judgment, one flag

Every reason is STORED; whether the manager's card SHOWS it in the accordion is your call. On a
reschedule-class normalization, end the reply with one whole line
`[[FACTS: {"important": true}]]` or `[[FACTS: {"important": false}]]`: material for the program —
an illness, a doctor's pause, a family event that moves the timeline — is important; a plain date
shift with no story is not. The code strips the line and keeps your words either way.
```
3. `7-treatment.md` — replace the reschedule bullet under «## Manage» with:
```
- **reschedule** — the date moves (from text). Ask the reason once when she gave none; the reason is
  always recorded, and your importance flag decides whether the ▸ shows it — a plain date shift is
  not important, a material story (nausea from the pills, a doctor's pause) is. (Same rule as the
  analyses reschedule — «Reason Quality» §3b.)
```
4. `8-producer.md` «An active send» — replace the move-the-date bullet with:
```
- **Move the date** → `reschedule_send` with the new date (resolve relative dates against the
  CALENDAR strip), the reason in both languages and `important` (your «Reason Quality» §3b
  judgment). The reason is always required: not given → ask ONE short question, once; the
  answer is held to the «Reason Quality» bar. The tool refuses a reasonless call the same way
  it refuses any incomplete input — ask, then call again. The old topic closes and a new one
  opens — she does not need to know that mechanics, just confirm the new date.
```
5. `8-producer.md` — in «A question for the lab» (the deliver bullet), append:
```
  Every delivery confirm names WHERE the words will land, in human words — her topic at the lab,
  or the lab's general chat — so the manager sees the destination before pressing ✅.
```
and add a new subsection directly after «A question for the DOCTOR…»:
```
## A question for the LAB that needs an answer
`deliver_to_topic` posts a message and forgets it. When the manager's message is a QUESTION the
card should track until the lab answers — when the results will be ready, whether a re-take can
be done there — use `ask_lab` instead: `text_ru` (the card mirror), `text_uz` (what the lab
reads). The card shows the open question until the lab's reply arrives and closes it. A question
not about the open girl goes out with `general: true` + the `lab_id` — it lands in the lab's
general topic and touches no card. One open lab question per girl: a second lab ask is answered
with the already-asked notice, in the dialog's language; an open lab question never blocks a
doctor ask, nor the other way around.
```
6. `8-producer.md` «A pre-entry question to the doctor» — replace the sentence «Refuse a blocked ask EARLY, … One question per girl at a time: while one is open, the answer is «вопрос уже задан», not a second ask.» with:
```
Refuse a blocked ask EARLY, in words, from the `age/program blocks:` line — donor over 31, over
40, a program the doctor already closed pre-entry. One open question per PERFORMER: the first
doctor, the donor doctor and the laboratory each hold at most one at a time — a second ask to
the SAME performer is answered with the already-asked notice, in the dialog's language; an ask
to a different performer is never blocked by it.
```
and append to the same section:
```
When she has submitted analyses this cycle, the code sends the doctor her WHOLE package — every
submission by dates plus the previous doctor's conclusion verbatim — beside the card and
passport; with nothing submitted, card and passport alone travel. Say on the confirm what
travels with the question.
```
7. `8-producer.md` — insert a new subsection after «Age & program blocks»:
```
## A program transition — the manager's word, your gates
A wish to switch — to donor, to surrogate, or to both — starts a transition. The recorded doors
gate it first — a refusal of the target program in HISTORY, or the `age/program blocks:` line —
and you refuse early, in words, as the blocks section teaches. Both doors open and she did not
say which → ONE clarify, in the dialog's language: combine both programs, or a full switch? One
door → confirm the switch plainly (`set_switch_program`, her reason attached). After a confirmed
switch the manager usually asks the NEW program's doctor whether she can enter — that is
`ask_doctor`, and the code carries her whole package with it; you never chain the ask yourself —
the manager decides each step. The girl's name in ANY outgoing message comes ONLY from the card:
a manager's typo is silently normalized to the card name — no comments, no questions; a genuine
doubt that he means a DIFFERENT person is an identity question, not a spelling fix.
```
8. `8-producer.md` «An active send» — append to the «что там у неё?» bullet:
```
  Describe her state the way the card tells it: an open question rides its performer's active
  line (one line per performer), and a question asked after that action closed is a new action
  that rewrote the line — one truth, never two.
```

**DoD:** pin test green with the new needles; probes green (2–3 runs; importance VALUES recorded for the owner); suite green. **Risk:** probe 30/31 oracles are partly transcript-judged — recorded honestly in artifacts, the polygon owns the statistical pass; rollback = revert.

---

### Task T3b — English + principles sweep across the normalizer bundle and common rules (owner 2026-07-28)

Owner: «в мозгах не будет русского текста; мозги состоят из принципов, как надо действовать, а
не тупых примеров». Inventory (grep `[Ѐ-ӿ]`, this session): Cyrillic PROSE lives in
`8-producer.md` (19 lines) · `9-responsibility-map.md` (5) · `1-formatting.md` (2) ·
`ai/common/rules/dialog-output.md` (5). TWO deliberate exemptions, each data-not-prose:
`2-glossary.md` (the locked RU/UZ OUTPUT vocabulary table — brain-template Hard rule 1: DNT
terms pass verbatim from the locked table) and `ai/common/rules/uzbek-latin.md` (Cyrillic INPUT
is the transliteration subject itself). The doctor + lab bundles are already pure
(drift-locked); `3-examples.md`/`4-actions.md`/`5-reason-quality.md`/`6-pipeline`/`7-treatment`/
CLAUDE.md carry zero Cyrillic today. Runs AFTER T3 and T5c (same files).

- [ ] Step 1 — rewrite the 31 Cyrillic prose lines to English: UI notices become descriptions
  («answer with the already-asked notice, in the dialog's language»); manager-input samples are
  described in English (the doctor-bundle precedent: «All examples are shown in English; your
  actual replies follow OUTPUT-LANGUAGE»); verbatim OUTPUT vocabulary stays only in the exempt
  glossary table.
- [ ] Step 2 — the PRINCIPLES sweep (the owner's second half): every `<example>`/worked sample
  in the bundle + the two common files is judged against ONE bar — does it teach STRUCTURE
  (marker order, list-vs-prose transformation, decision flow), or does it dictate a PHRASE the
  brain would parrot? Phrase-templates are DELETED (the F2-31/F2-59 doctrine: principles, no
  canned wordings); structure-teachers stay, in English. Honest flag for the owner: the
  campaign proved TWICE that structural worked examples anchor behaviour harder than prose
  (F2-15/F2-20) — deleting those too would knowingly regress the exact failures this phase
  repairs, so they stay unless he says otherwise.
- [ ] Step 3 — extend the drift-lock (`tests/apps/doctor/test_brain_contract.py::
  test_operator_brains_are_pure_english`): the bundle loop gains `potential-normalizer` with a
  per-file exemption `frozenset({"2-glossary.md"})`, plus a second sweep over
  `ai/common/rules/*.md` with exemption `frozenset({"uzbek-latin.md"})`. RED first (31 lines
  today), GREEN after Step 1. From then on the owner's order is hook-enforced, not remembered.
- [ ] Step 4 — re-run the T3 probe set (2 runs) — behaviour oracles unchanged; full suite;
  commit `fix-6 T3b: brains speak English and teach principles (owner 2026-07-28)`.

**DoD:** extended drift-lock green; zero Cyrillic outside the two exempt data files; every
surviving example is a structure-teacher; suite + probes green. **Risk:** rewriting the
producer's RU snippets could shift behaviour → the probe re-run + T6 sweep are the net.

---

### Task T4 — shared `ai/common/rules`: marker family + confirm-button truth

**Files:** Modify `ai/common/rules/dialog-output.md` · Modify `ai/common/rules/messaging.md`.
**Interfaces:** consumed by ALL surfaces (`SurfaceConfig.common` — normalizer both modes, lab, doctor). The dialog-output marker shapes are pinned by `tests/libs/flows/test_brain_dialog.py::test_dialog_output_doc_pins_engine_markers` — existing needles must survive; run that test file after the edit.

- [ ] **Step 1 — R2 sweep** of both files against the final T1–T3 drafts + the engine (`libs/flows/brain_markers.py` — the six-marker grammar; `libs/flows/group_confirm.py`; `libs/telegram/speech.py`; fix-5 T6/T6b DM standard). Known contradictions to resolve: (a) «Four markers exist» while the engine parses six (`[[SILENT:]]` since f7, `[[REPLY:#id]]` since fix-2); (b) messaging.md's «three standard buttons [✅ confirm] [✏️ edit] [◀ cancel]» vs the shipped worlds (groups = single blue; DM = ✅/◀ + always-writable); (c) messaging.md «prefixed with the sender's name» vs the code speech composer (icon + bold name — `compose_relayed_speech`); (d) the question-markers ❓ rule vs F2-53 п.1 / F2-37 п.5.
- [ ] **Step 2 — apply §TEXTS-T4 verbatim.**
- [ ] **Step 3 — run** `.venv/bin/pytest tests/libs/flows/test_brain_dialog.py tests/apps/potential/providers/test_normalizer_brain.py -q` → PASS (marker pins + fragment-content needles survive).
- [ ] **Step 4 — probe touch:** no own probes — T1–T3 probe sets re-run in T6 grade these shared texts through every surface.
- [ ] **Step 5 — commit** `fix-6 T4: shared dialog rules — six-marker family, per-surface confirm buttons, question style`.

**§TEXTS-T4 (verbatim):**

1. `dialog-output.md` «The structural markers — whole line, exact shape, never mid-text» — replace the section's opening sentence («Four markers exist: `[[CONFIRM]]`, `[[TOAST: …]]`, and the two below.») with:
```
Six markers exist: `[[CONFIRM]]`, `[[TOAST: …]]`, `[[SILENT: <reason>]]` (the group observer
surfaces' explicit silent pass — their own rules govern it), `[[REPLY: #id]]` (anchor this reply
to ONE message id the INPUT showed — the code posts it as a Telegram reply and ignores a foreign
id), and the two below.
```
2. `dialog-output.md` «The confirm frame» — replace the sentence «End the message with a line containing exactly `[[CONFIRM]]` — the marker alone, on its own final line, on every confirm; never end a non-confirm turn with it.» with:
```
End the message with a line containing exactly `[[CONFIRM]]` — the marker alone, the LAST line of
the reply, after every other marker line ([[TOAST:]], [[FACTS:]]); nothing follows it. Never end
a non-confirm turn with it. (The engine tolerates a displaced sentinel among trailing marker
lines — the last-line rule is your insurance, not a hope.)
```
3. `dialog-output.md` «The question markers — fixed, never improvised» — replace the whole section with:
```
## The question markers
- `❓` — only on the normalizer's ACTION flows, as a machine signal that the flow waits for this
  answer; the code hides the icon from the manager, so the question itself reads as a plain human
  sentence. Group surfaces and the 🧪 producer dialog never use it — a question there is just a
  question.
- `⚠️` — the answer is mandatory AND it contradicts HISTORY (name the exact fact behind it), or a
  real trouble line a rule tells you to open with a warning.
- `💬` — optional: the person may answer or ignore it; it may hang on the confirm message itself.
Collect every gap into one message — the method is the «Conductor» rule step 3; a mandatory gap
blocks the confirm, an optional one does not. When more than one thing is missing, lay them out
as a clean vertical list — one question per line, still one message — never a comma-run inside a
sentence.
```
4. `messaging.md` — replace the bullet «**Confirm** every message with the three standard buttons **[✅ confirm] [✏️ edit] [◀ cancel]** before it leaves; deliver it via deliver-to-topic, prefixed with the **sender's name**.» with:
```
- **Confirm** every message before it leaves — the code draws the buttons for your surface: in a
  partner GROUP, the single blue confirm; in the manager's chat, ✅ confirm + ◀ cancel, with typed
  text always open — writing IS the correction. Deliver via deliver-to-topic; the code prefixes
  the speaker line (role icon + bold real name) — you compose only the words.
```

**DoD:** Step-3 tests green; both files carry no button claim the code contradicts. **Risk:** shared-file wording shifts every surface — T6's full probe sweep is the net; rollback = revert.

---

### Task T5 — code carriers: `important` transport + ❓ display strip (TDD)

**Files:** Modify `apps/potential/common/action_payload.py` · Modify `apps/potential/flows/text_input_cli.py` (`CliSaveContext` lives here — `text_input_cli.py:133`; the ONLY construction sites, verified `grep -rn "class CliSaveContext"`) + the SAVE seams that consume it and the five `extend_action_payload` callers (`apps/potential/services/{analysis_service,period_service,other_service}.py` + the two treatment writers — enumerate by `grep -rn "extend_action_payload(" apps/potential`) · Modify `apps/potential/mcp_producer_tools.py` (`_RESCHEDULE_SCHEMA` at :170 + `_run_reschedule_send` body) · Tests: `tests/apps/potential/flows/test_text_input_cli_important.py` (created by this task) · `tests/apps/potential/common/test_action_payload.py` (EXISTS — extend) · `tests/apps/potential/test_mcp_producer_tools.py` (extend).
**Interfaces:** consumes `libs/flows/brain_markers.py::parse_reply_markers` (ONE grammar — no second regex) and `reason_flags.py::reason_is_important` (reader unchanged). Produces: `extend_action_payload(*, previous_event_id, full_ru, full_uz, extra, important: bool | None = None)`; `CliSaveContext.important: bool | None` threaded to every SAVE; `reschedule_send` accepts optional `important` and writes it into the `SENT_TO_LAB` payload.

- [ ] Step 1 — failing unit tests for `extend_action_payload`: `important=None` → legacy `bool(full_ru.strip())`; `important=False` with non-empty `full_ru` → `False`; `important=True` with empty `full_ru` → `True`; reserved-keys guard still rejects an `important` key in `extra`. Run → FAIL (`TypeError: unexpected keyword`).
- [ ] Step 2 — implement the keyword (`"important": bool(full_ru.strip()) if important is None else important`); run → PASS.
- [ ] Step 3 — failing tests for the CLI parse: a final text `"Clean text\n[[FACTS: {\"important\": false}]]"` → stored/shown text `"Clean text"`, parsed importance `False`; a clarification `"❓ Why?"` → detection still True AND the DISPLAYED text starts `"Why?"` (icon stripped at display, detection reads the RAW reply first — pin the precedence explicitly); garbage FACTS json → importance `None` + `WARNING` log `normalizer_important_facts_invalid`, text kept whole. Implement in `text_input_cli.py` via `parse_reply_markers(final_text)` (body already marker-stripped; `facts` json read once; narrow `except (ValueError, TypeError)` on the json — never a bare except); thread `important` through `CliSaveContext` (new field, default `None`) and every SAVE call into its service's `extend_action_payload(important=…)`. New INFO event `reason_importance_judged` (tid, contact_id, important) beside the existing result logging. The ❓ detection site is `text_input_cli.py:369` — keep it FIRST, strip only for display/storage.
- [ ] Step 4 — failing test for `reschedule_send`: call with `important=False` → the written `SENT_TO_LAB` payload carries `"important": False`; call without → key ABSENT (legacy fallback in `reason_is_important` applies). Implement: `_RESCHEDULE_SCHEMA` gains `"important": {"type": "boolean", "description": "show the reason on the card? (the record keeps it either way)"}`; `_run_reschedule_send` threads `bool(args["important"])` when present. Run → PASS.
- [ ] Step 4b — **the F2-36 reason belt (owner 2026-07-28 «добавь»):** failing test — `reschedule_send` with empty/missing `full_ru` or `full_uz` → refusal text `reason_required` (no `SENT_TO_LAB` write, no cancel of the old send); with both reasons → proceeds. Implement in `_run_reschedule_send` BEFORE any side effect, mirroring the `composed_summary_required` refusal shape (`apps/lab/mcp_tools.py:309-317`): `return _text("refused: reason_required — every reschedule carries the manager's reason; ask her one short question and call reschedule_send again with full_ru and full_uz")`. Then the R3 belt-map duty: locate the fix-1 belt-coverage map (`grep -rn "belt-coverage\|belt map" docs/ tests/`) and add TWO rows in the same commit — «reschedule reason: tool-boundary refusal (tier a)» and the honest CLI row «reschedule reason on ACTION flows: no belt (no tool boundary) — brain ❓ gate + reason-quality bar»; keep the map's drift test green.
- [ ] Step 5 — BLAST-GREP sweep (gate `BLAST-GREP`): `grep -rn "CliSaveContext(" apps/ libs/` — every construction site gains the field (default keeps old sites compiling); `grep -rn "extend_action_payload(" apps/potential` — every caller threads `important=…` from its save context; the ast-grep rule `use-extend-action-payload` still passes (`bash tooling/dry/check.sh`); ratchets: no new `# noqa`, no `container.get` added.
- [ ] Step 6 — full suite + `build_symbols` (public signature changed) + commit `fix-6 T5: the importance flag has an author — FACTS carrier + reschedule_send arg + ❓ display strip`.

**DoD:** all new tests green; `reason_is_important` unchanged (reader already shipped); suite + dry gate green. **Risk:** the CLI reply path double-handles markers → mitigated by reusing `parse_reply_markers` exactly once; rollback = revert (payload key additive, database.md §20).

---

### Task T5b — delete the `donor_answer` engine residue (owner 2026-07-28)

Owner ruling: prod is clean-slate (ZERO conveyor tables — the F2-23 prod read), the only
`donor_answer` rows are disposable DEV data, «мы строим всё с самого начала и до конца» — so
the vocabulary member fix-5 left behind is DEAD code, not a legacy reader. Runs AFTER T1
(both edit `tests/apps/doctor/test_brain_contract.py`).

**Files:** Modify `libs/flows/observer_proposals.py` (`ObserverProposalKind.DONOR_ANSWER` :59 · `_PAYLOAD_MODEL_BY_KIND` row :209 · `_DECISION_HOOK_KINDS` member :636) · `apps/doctor/features/dialog/handlers.py` (`_DECISION_KINDS` row :87) · `apps/doctor/services/decision_rights.py` (`DecisionKind.DONOR_ANSWER` :42) · Tests: `tests/apps/doctor/test_facts_kind_vocabulary_drift.py` (delete `test_donor_answer_is_a_decision_hook_kind`) · `tests/libs/flows/test_observer_proposals.py:816,829` (the classify test INVERTS: a `"kind": "donor_answer"` FACTS now files CLARIFY/unsure via the unknown-kind default — assert that, citing this ruling) · `tests/apps/doctor/test_brain_contract.py` (drop the `DONOR_ANSWER` exclusion — `named_kinds = set(DecisionKind)`) · `tests/apps/potential/services/test_role_separation.py` (extend).

- [ ] Step 1 — RED first: extend `test_role_separation.py` with `assert "donor_answer" not in {m.value for m in ObserverProposalKind}` → FAIL while the member exists.
- [ ] Step 2 — delete the five code sites above; run the failing test → PASS.
- [ ] Step 3 — sweep the tests listed above (delete / invert with the ruling cited in the docstring); `grep -rn "donor_answer\|DONOR_ANSWER" apps/ libs/ tests/` → the only allowed survivors are comments explaining the retirement (the `test_role_separation.py` precedent) and this plan/bank prose.
- [ ] Step 4 — dev-DB hygiene: `SELECT count(*) FROM call_bot.observer_proposals WHERE kind='donor_answer'` on the dev DB; rows found → DELETE them (disposable dev data; a pending one would otherwise crash the kind parse after the member is gone). Record the count in the Execute ledger.
- [ ] Step 5 — full suite + commit `fix-6 T5b: the donor_answer vocabulary leaves the engine (owner 2026-07-28 — clean-slate build)`.

**DoD:** grep-zero (modulo retirement comments); suite green; dev DB carries no `donor_answer` row. **Risk:** none on prod (tables don't exist there); rollback = revert.

---

### Task T5c — doctor names from the registry into the producer's STATE (owner 2026-07-28)

Owner: «может добавить менеджеру в потенциальных, чтобы с базы имена врачей подставлялись?» —
yes: the names stay DATA (clarify 3 unchanged — nothing hardcoded in brain files); the code
injects them. The only legal potential→doctor crossing is the `libs/doctor_link` port
(architecture boundary, drift-locked by `tests/libs/doctor_link/test_port_boundary.py`).
Runs BEFORE T3b (T3b sweeps the same `8-producer.md` afterwards).

**Files:** Modify `libs/doctor_link/__init__.py` (the `DoctorDispatcher` Protocol gains
`async def doctor_names(self) -> Mapping[str, str]` — duty value → the primary doctor's
`full_name`) · `apps/doctor/adapters/doctor_link.py` (implement from
`DoctorRegistry.primary_for` for both duties; a missing/unseeded duty is simply omitted) ·
`apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`
(`_first_turn_prompt` gains one STATE line — `doctors: surrogate — {name} · donor — {name}` —
omitted entirely when the mapping is empty; resolve the port beside the existing deps, respect
the handler dep cap) · `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`
(§TEXTS-T5c) · Tests: port-boundary drift-lock update · adapter unit (seeded/unseeded) ·
prompt unit (line present/absent) · the producer pin test gains the `doctors:` needle.

- [ ] Step 1 — RED: prompt unit test asserts the `doctors:` line on a seeded registry fixture
  → FAIL (no such line).
- [ ] Step 2 — port + adapter + prompt line; degrade: empty mapping → no line, DEBUG log only
  (an unseeded dev stand must not crash a dialog). Run → PASS; port-boundary lock updated in
  the same commit.
- [ ] Step 3 — apply §TEXTS-T5c; extend the producer pin test with `doctors:`; RED→GREEN.
- [ ] Step 4 — probes: re-run probe_32/33 (2 runs) — the transcripts now carry real names when
  the stand registry is seeded (artifact note for the owner).
- [ ] Step 5 — full suite + `build_symbols` + commit `fix-6 T5c: the producer knows the
  doctors' names — registry data, never brain text (owner 2026-07-28)`.

**§TEXTS-T5c (verbatim — appended to `8-producer.md` «A question for the DOCTOR…»):**
```
STATE may carry a `doctors:` line — the clinic's doctors per program, by name, straight from
the registry. Speak of them by these names, in the manager's language; never a numbered
label. Without the line, say the program's doctor in the manager's own words.
```

**DoD:** pin + boundary locks green; the line renders on seeded stands and vanishes on
unseeded; suite green. **Risk:** none beyond an extra STATE token; rollback = revert.

---

### Task T6 — whole-estate green: suite, lint, full probe sweep

**Files:** none (verification only; fixes ride micro-commits if red).

- [ ] Step 1 — `build_symbols` (if any public symbol changed since last run) then `.venv/bin/pytest tests/` → expect ALL green (count recorded).
- [ ] Step 2 — `/lint` (ruff + mypy on changed files) → zero findings.
- [ ] Step 3 — `bash tooling/dry/check.sh` → `== dry gate: GREEN ==`; `git status` after (the gate stages artifacts).
- [ ] Step 4 — FULL probe sweep on the FINAL texts: observer belt `run_all.py` (17) + claim-guard T1/T2/T4 + t3_rebuilt + new probes 18–22, 30–33 — 2–3 runs each where the oracle is behavioural; artifacts under `others/acceptance/conveyor-2/*/runs/<date>/`. Record per-probe red/green in the Execute ledger. ANY red → fix autonomously under the R1 autonomy contract (constraint 1: two attempts per case, then an honest NOT-DONE bank row; every wording change diffed for the post-hoc report); a harness red fixes freely and uncapped.
- [ ] Step 5 — commit any fixes; the sweep evidence lines go into the hand-off.

**DoD:** suite + lint + dry gate green; the probe matrix green (or explicitly owner-accepted residuals). This is the phase's «text without a green run = NOT DONE» gate.

---

### Task T7 — knowledge-sync + case-bank resolutions (harden-skill templates)

**Files:** Modify `docs/system/apps/doctor/verdict.md` · `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md` · `docs/system/apps/potential/normalizer/analyses.md` · `docs/system/apps/potential/producer-dialog.md` · `docs/development/conveyor-5-brain-case-bank.md` · `ai/surfaces/qa-assistant/potential/skills/potential-llm-normalization/SKILL.md` (check first).
**Template routing (the gate demands names):** system specs → `harden-skill` `spec-template.md` (Read in full + run its self-review); the manager skill → `user-template.md`; the brains were authored under `brain-template.md` in T1–T4 (its gate ran per task).

- [ ] Step 1 — `verdict.md`: §The LLM surface `model=MODEL_SONNET` → `MODEL_OPUS` (cite `77a5e772`); the two «brain text … lands at the Conveyor-5 polygon» notes (composed args §Composed-summary belt; `_BRAIN_PENDING_ARGS` sentence) → «taught at fix-6, sets emptied»; §Code invariants: the kind list already names all four ✓ (no edit).
- [ ] Step 2 — `potential-normalizer-lifecycle.md`: the Model-per-flow table rows `sonnet` → `opus`, and the «Since fix-2b §4.1 … ALL normalization runs on Sonnet 5» sentence gains «superseded 2026-07-27 (`77a5e772`): every brain surface runs Opus 5; the Конвейер-5 bake-off is the final pre-prod check».
- [ ] Step 3 — `analyses.md`: (a) the «PROGRAM SWITCH … allowed ONLY when the 1st doctor has permitted it» paragraph → the shipped case-3 truth (recorded-refusal door + age door gate the switch; the NEW program's doctor is asked with her whole package; no standing 1st-doctor-permission precondition); (b) the reschedule paragraph «A plain "shift the date a couple of days" → move the date, show no reason» → the store-always/important model (§3b pointer). Both edits cite F2-68 case-3 / F2-33+F2-36.
- [ ] Step 4 — `producer-dialog.md`: the question-tools section notes `important` on `reschedule_send` and the ❓ display-strip fact (detection at `text_input_cli.py:369`, icon hidden from the manager).
- [ ] Step 5 — case bank: append a `## fix-6 applied (2026-07-XX)` section: one line per bank entry with its disposition from this plan's MAP (applied-at-fix-6 / polygon-only / already-fixed `c3dd49d1` (selfheal 78) / superseded (donor_answer teach cancelled) / resolved-by-code (seed 8)). Entries are never rewritten — the bank stays append-only.
- [ ] Step 6 — `potential-llm-normalization/SKILL.md`: lines 92–103 SHOW the ❓ as manager-visible («starts with ❓», the worked example, «To answer the ❓ the manager simply WRITES») — sync to the hidden-icon reality per `user-template.md` (bilingual RU/UZ verbatim rules apply there; verified by grep 2026-07-28).
- [ ] Step 7 — run each template's self-review gate; commit `fix-6 T7: knowledge sync — specs, manager skill, case-bank dispositions`.

**DoD:** zero spec sentences contradicting shipped fix-5/fix-6 behaviour in the touched files; the bank carries the disposition table. **Risk:** none beyond doc drift; rollback = revert.

---

## Run-proof protocol (shared by T1–T3, closed by T6)

- Harness: `others/acceptance/conveyor-2/{observer,verdict}/probes/probe_lib.py` (+ new drivers copied from that shape), `MODEL_OPUS`, fresh epoch-based tid per run (`probe_lib.py:147-157` — the 2026-07-17 session-resume trap), real Redis session store where multi-turn memory IS the subject (T0 Step 3), test-PG scratch DB for fate rows, `ENV=test`.
- 2–3 runs per case (nondeterminism law — bank seed 4). A case is GREEN when every run passes its mechanical oracle; a 1-of-N red is recorded honestly (the polygon owns incidence statistics — never iterate wording against the probes here).
- Oracles are BEHAVIOUR: a tool call recorded by the harness container, a fate row's kind/fate in SQL, the engine splitter's `is_confirm`, a marker's presence/absence, a forbidden substring's absence. Wording quality is NOT graded here (polygon).
- Batch the runs (claude-budget: shared Max 20x) — one probe session per task, one final sweep in T6.

## Spec-coverage map

| Requirement (design §4.5b / hand-off) | Task |
|---|---|
| donor-try dialog REMOVED (role separation) | T1 (§TEXTS-T1 7/9) |
| «предварительно подходит» + «Досдать» composition, two situations | T1 (§TEXTS-T1 6) |
| scout-ask answering over the full package | T1 (§TEXTS-T1 10) |
| accumulated doctor cases (fabrications, resurrections, taxonomy, marker order, nurse, re-judge, excuse) | T1 (map C1–C7, C19, C21) |
| producer case-3 transition-gate dialog + scout-ask flow | T3 (§TEXTS-T3 6–7) |
| lab-operator accumulated + engine-contract entries | T2 (map C13–C15, C27–C28) |
| potential-normalizer conveyor-1 findings (selfheal 78 …) | already fixed `c3dd49d1` — T7 records it |
| fix-5 duties 1–5 (case bank tail) | T1 · T3 · T3 · T3 · T3+T5 |
| whole-brain contradiction sweep per brain (R2 extended) | Step 1 of T1–T4 |
| every edit proven by a RUN (2–3, behaviour-judged) | per-task Step 4 + T6 Step 4 |
| reuse proven formulations | §TEXTS reuse the live-proven shapes: the a1-run-2 reject-confirm order, the F2-31 owner-approved tone sample (ledger), the worked-example anchoring style (F2-15/F2-20 lesson) — stated per text block above |
| ledger-delta sweep opens the Plan | §Ledger-delta (zero new entries) |
| texts land for the OWNER before Execute (R1) | §TEXTS blocks + the hand-off gate line |
| case→brain→probe map | §Case→brain→probe MAP |
| knowledge-sync gate | T7 |
| F2-36 reason belt (owner «добавь», 2026-07-28) | T5 Step 4b + the two R3 belt-map rows |
| `donor_answer` residue deletion (owner clean-slate ruling, 2026-07-28) | T5b |
| lab never learns the program / service-info audit (owner 2026-07-28) | T2b (3 leak sites pinned + audit ledger) |
| brains: English prose, principles not phrase-templates (owner 2026-07-28) | T3b (31 Cyrillic lines + example policy + extended drift-lock) |
| doctor names from the registry into producer STATE (owner 2026-07-28) | T5c (port + adapter + STATE line + §TEXTS-T5c) |
| no code beyond what texts + the owner's 2026-07-28 words require | T0 (harness, gitignored) + T5/T5b + pin-test edits inside T1–T3 — each grounded above |

No orphan requirement; no orphan task (T6 serves the proof duty; T4 serves C10/C15/C24 shared halves).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design-§4.5b decision maps to a task (spec-coverage map); terminology matches the design + code (kind/tool/marker names copied from schemas and engine constants, cited file:line at each use).
- [x] COMPLETENESS: PASS — the Case→brain→probe MAP dispositions EVERY bank entry (S1–S11, C1–C30) + every per-phase case-bank duty; superseded/polygon/already-fixed rows carry their citation; Clarify log ends with nothing open.
- [x] GRANULARITY: PASS — 12 tasks, each independently testable and rejectable (per-brain bundles, privacy strip, language sweep, shared rules, carriers, names port, residue deletion, sweep, sync); no placeholder text (grep for TBD/TODO/etc. clean; every §TEXTS block is full verbatim wording).
- [x] DEPENDENCY: PASS — T0 first; T1–T3 `[P]`-independent after T0 (different files, different probe sets); T4 after the per-brain drafts (its sweep reads them); T5 `[P]` with T4 (no shared file); T5b after T1 (both edit `test_brain_contract.py`), `[P]` with T4/T5; T6 after all; T7 last. No migration, so no two-deploy split owed.
- [x] TESTABILITY: PASS — every task names its exact tests/probes, run commands (`.venv/bin/pytest …`, `ENV=test uv run python …`) and expected outcomes; brain edits are graded by drift-locks + behavioural probe oracles (2–3 runs).
- [x] SAFETY: PASS — every task is a plain git revert (brain files & additive JSONB key); the R1 owner gate stands BETWEEN this plan and Execute (irreversible-ish `ai/**` edits flagged for the human checkpoint by design).
- [x] FRESH-EXECUTOR: PASS — a zero-context executor gets exact old→new text pairs, file:line anchors, grep commands, run commands, oracles; the only judgment left is typo-level.
- [N/A] RELOCATIONS: N/A — no file is moved or renamed in this phase.
- [x] OBSERVABILITY: PASS — the two new code paths log structured events (`reason_importance_judged` INFO with tid+contact_id+important beside the existing untruncated result logging; `normalizer_important_facts_invalid` WARNING). The ❓ display strip adds no event by decision: it is a pure render transform of an already-fully-logged reply (raw prompt+reply logged untruncated per logging.md §2) — nothing new to reconstruct. Probe runs persist full transcripts as artifacts.
- [x] ERROR-SURFACING: PASS — no new prod-reachable ERROR path is created; the one new failure shape (malformed importance FACTS) degrades to the legacy fallback and logs WARNING deliberately (cosmetic display flag, no user-facing silence — logging.md §5 untouched); every existing error route (tool refusals, claim-guard pages) is unchanged and re-proven by the probe sweep.
- [x] GROUND-TRUTH: PASS — every internal fact a task depends on carries file:line read this session: 4-kind schema + invariant 4b + `_composed_summary` (`apps/doctor/mcp_tools.py`, verdict.md §invariants), `_BRAIN_PENDING_ARGS`/`_VERDICT_KIND_PENDING` (`tests/apps/doctor/test_brain_contract.py:81,201`), `mark_collected` refusal (`apps/lab/mcp_tools.py:297-317`), `UZI_VIDEO_SLOT_ID` (`apps/lab/features/board/panels.py:28`), lab `[#id]` lines (`apps/lab/features/dialog/runner.py:105-107`), ❓ detection (`apps/potential/flows/text_input_cli.py:369`), `CliSaveContext` (`text_input_cli.py:133`), `extend_action_payload` (`apps/potential/common/action_payload.py`), `_RESCHEDULE_SCHEMA`/`_CLOSE_SCHEMA`/`_ASK_LAB_SCHEMA` (`apps/potential/mcp_producer_tools.py:170-196,1562-1586`), per-performer belts (questions.md §Invariants), probe model pin + tid law (`observer/probes/probe_lib.py:147-157,194-205`), Opus-everywhere (`77a5e772`), selfheal-78 already fixed (`c3dd49d1`). External-API ledger N/A (no new external surface).
- [x] CROSS-REFS: PASS — §TEXTS-T3 renumbered 1–8 after the gap was caught; the coverage map's §TEXTS refs re-checked against final numbering (T1 6/7/9/10; T3 6–7); probe ids 18–22/30–33 match their defining tasks; no stale `Task N` refs (tasks are T0–T7, referenced by those names only).
- [x] RED-FIXTURES: PASS — the one fixture claimed red against EXISTING behaviour was RUN at Plan time: `extend_action_payload(..., important=False)` → `TypeError: unexpected keyword argument 'important'` (probe run 2026-07-28, in-session). The remaining new tests are new-file/new-needle class (trivially red: absent tokens, absent schema key); pin-test RED steps are ordered before their GREEN edits inside each task.
- [x] PATH-PIN: PASS — every cited path verified this session (`ls`/`grep`): brain bundles, probe files (probe_01…17, probe_t_claimguard, t3_rebuilt, anchors, f9_probes, sweep/tools listings), specs, tests (`tests/apps/potential/flows/` exists; `tests/apps/potential/common/test_action_payload.py` EXISTS → extend); created-by-task paths are explicitly marked (probes 18–22/30–33, `test_text_input_cli_important.py`, `others/acceptance/conveyor-2/normalizer/`).
- [x] BLAST-GREP: PASS — no DI/container change (no provider touched; no `container.get` added); no migration (additive JSONB key only — fresh-DB count untouched); ratchets respected (no new noqa; `important` params stay under arg caps: `extend_action_payload` goes 4→5 kw-only args, below PLR0913=8); boundary guards enumerated per task (brain-contract needles table in §Norms; lab/normalizer pin tests extended IN the same tasks; `test_brain_dialog` marker pin + fragment-content needles run in T4 Step 3; ast-grep `use-extend-action-payload` re-run in T5 Step 5; `4-actions.md` untouched so `test_advisor_wiring_drift` unaffected).
- [x] REUSE-CATALOG: PASS — ledger in §Reuse-catalog: all 7 card shards read + registry + targeted symbols-shard greps (hits confirmed for `extend_action_payload`/`reason_is_important`/`parse_reply_markers`); nearest components named with the reuse decision each; no new component invented.
- [x] AMENDMENT RE-CHECK (2026-07-28, second pass — owner-ordered fresh-eyes read + three owner words): fresh-eyes findings fixed (the «Собдать» typo; C20's accordion-voice attribution moved to T3; the broken line inside §TEXTS-T3 item 4 rejoined); owner words folded in as T5 Step 4b (reason belt, refusal shape cited `apps/lab/mcp_tools.py:309-317`), T5b (`donor_answer` deletion — five code sites + four test files enumerated with line pins read this session), and the names decision recorded closed (clarify 3). Task count, graph, coverage map, needle note and DEPENDENCY updated together — cross-refs re-checked after the insertion.
- [x] AMENDMENT RE-CHECK 2 (2026-07-28, third owner message): (1) my §TEXTS-T3 blocks purged of Russian (5 blocks rewritten English — the approval artifact itself now obeys the order); (2) T2b lab-privacy task added on three live-proven leak sites (`runner.py:360`, `lab_intake_service.py:1619`, `render.py:93`+`board_service.py:235` — grep-read this session) with the wider service-info audit step; (3) T3b English+principles sweep added on the exact Cyrillic inventory (31 prose lines in 4 files; 2 data exemptions) + the drift-lock extension so the order is enforced, not remembered; (4) T5c names-from-registry task added through the one legal `doctor_link` crossing (port-boundary drift-lock named). Graph (12 tasks), coverage (+3 rows), clarify log (9–11) updated together.




