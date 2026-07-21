# Hand-off — conveyor-2-questions (f9)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "f9 conveyor-2-questions".
**Design:** `docs/development/plans/2026-07-20-conveyor-2-questions-design.md` (the f9 spec;
its §0 carries the five owner clarifications of 2026-07-20 as LOCKED). Parent:
`2026-07-09-conveyor-2-doctor-design.md` §4.23-A row ф9 — the parent is deleted at THIS
phase's Post-work (f9 is its last phase).
**Plan:** `docs/development/plans/2026-07-20-conveyor-2-questions-plan.md` (16 tasks, all
shipped; it carries THREE `AMENDED @Execute` blocks — read them before judging any
divergence).

## Checklist
- [x] Design · commit `e72bd032`
- [x] Plan · commit `ddc9675c`
- [x] Execute · commits `197a1675`..`32f49ad8` (16 task commits + 3 plan amendments +
      self-audit `9a0415b3` + ledger `32f49ad8`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The manager can ask the doctor a question about a girl BEFORE any lab workup. Her first
question births her doctor case + topic (❓); the doctor answers in words; the shipped
observer raises a `pre_entry` decision proposal; the duty doctor presses ✅; the ruling
lands as a candidate event, reaches her card inbox, repaints ❓→🟢/🔴 and feeds the card
gates. One fold — `compute_question_state` — is the ONLY question-state source.

## LOCKED decisions (inherited — never re-litigate)
- Big-bang: NEVER merge to `main` (`feedback_conveyor_no_interim_stubs`); NO interim stubs.
- Brains: English-only zero Cyrillic in the operator bundles; interface tokens byte-identical.
- Single-tier Sonnet 5 observer (the f10 bake-off owns any model change).
- Delete-at-press; `write_confirmed_fate` = the one fate writer.
- The girl MUST exist in потенциальные for any doctor-bound question (ONE path only).
- Design-session decisions (owner 2026-07-20, design §0): NO button question-card · NO
  girl-less General ask · the DUTY DOCTOR presses whoever voiced · first-stage card carries
  the passport photo when one exists · owner-FIXED line shapes · cancel = glyph flip ❓→🚫
  with no text tails · the two approved popups · full-stop card = EXACTLY 3 buttons applied
  to the existing reject-stop too (AGE_STOP untouched) · the LAB surface is out of f9.

## LOCKED decisions ADDED this session (Execute)
- **`ask_question` and `pre_entry_decision` take frozen seam PAYLOADS**
  (`QuestionAsk`, `PreEntryRuling` in `libs/doctor_link`), not long kwarg lists — the
  `noqa` ratchet (`tests/tooling/dry/test_size_ratchets.py`) is shrink-only, so the
  plan's kwarg signatures were unshippable. Plan amended before the code.
- **The doctor-brain rule and the enum ship TOGETHER** — `test_brain_contract.py::
  test_decision_kind_vocabulary_pinned` is enum-driven, so a `DecisionKind` member without
  brain text is red by construction. T1 carries both (amendment `c63d4ba4`).
- **The stop popup is routed by the STOP cause, not `dif_cause`** — a program cause
  (surrogate_donor) masks it there. `handlers/card.py::_stop_cause` is the derivation.

## SCOPE of next step (Post-work)
Invoke `dev-post-work` and run its strict sequential gate over the f9 diff
(`197a1675^..HEAD`, 66 changed `.py` files + docs + brains). Nothing is left to IMPLEMENT —
Post-work reviews, audits and closes: `/lint` → `/test-quality` → `/audit` →
`/pr-review-toolkit:review-pr` fan-out → the orphan sweep → delete this hand-off, the f9
plan AND the PARENT `2026-07-09-conveyor-2-doctor-design.md` (f9 is its last phase) →
seed the next phase (f10 brain-polish, see `memory/project_conveyor2_f10_brain_polish.md`).

## READ-FIRST (for Post-work)
1. `docs/development/plans/2026-07-20-conveyor-2-questions-plan.md` — the three
   `AMENDED @Execute` blocks explain every place the shipped code deviates from the
   original plan text. Judge the diff against the AMENDED plan.
2. `docs/development/ledger.md` → `## Step ledger — Execute (f9 …)` — the T16 gate
   evidence is pasted there verbatim (suite count, mypy over the changed set, mock
   parity, drift-locks, dry gate). Re-run rather than trust, but the baseline is recorded.
3. `docs/system/apps/doctor/questions.md` — the new system spec; the fastest way to
   understand the whole feature before reviewing its diff.
4. `docs/development/plans/2026-07-20-conveyor-2-questions-design.md` §5 (grill) — the
   five failure modes the phase was built to prevent; verify each mitigation survived.

## GOTCHAS (Execute additions first, then carried)
- **A bare `MagicMock` card attribute is TRUTHY and trips the new full stop.** Five handler
  test modules had to set `card.question = QuestionState()` (the same class of fixture fix
  the repo already documents for `awaiting_conclusion`). Any NEW test that builds a card as
  a mock and touches gates must do the same, or it will silently render a 3-button card.
- **`_is_doctor_rejected` IS `full_stop`** — so once the 3-button branch returns early, every
  downstream `rejected → danger` paint arm became unreachable. Four were removed
  (`_action_btn_style`, `_compute_other_style`, `_archive_callback_buttons`,
  `compute_track_b_btn_style`'s `is_doctor_rejected` param). If a future phase re-adds a
  full-stop paint, it is dead code unless the early return moves.
- **The plan's DOCTOR_MESSAGE advisor renderer did not exist** (it fell to `_render_generic`).
  One was added whose non-question branch reproduces the old output verbatim, pinned by
  `test_history_renders_a_plain_doctor_message_without_the_question_wording`. A doctor-DIRECTION
  message still renders as bare «doctor message» — pre-existing, deliberately not widened here.
- **The question line uses `format_day_month_short` («20 июл.»)**, like every sibling line;
  the design's «20 июля» is prose illustration. Do not "fix" the tests to the long form.
- **The 🆕 list template ignores `state_lines` by construction** — a NEW girl with an open
  question is routed through the state-lines arm instead (`list_view.py`). Verified, not assumed.
- **The render-icon drift-lock forbids raw glyphs even in DOCSTRINGS**
  (`test_no_hardcoded_action_icons.py`) — `question_line.py`'s examples name
  `ActionIcon.DOCTOR_1ST` instead of the glyph.
- **`tests/boundary_helpers.py::iter_repo_files` is the ONLY sanctioned repo-wide walk** —
  a raw `rglob` in a new drift-lock is caught by `test_tree_walk_helper_drift.py`.
- **`tooling/dry/check.sh` rewrites tracked artifacts** (`FEATURES.md`, `dry-registry.md`,
  the symbol shards, `size-baseline.json`) — they ride along in whatever commit follows.
  Regenerate `tooling.dry.symbols.build_symbols` after any symbol change or the suite reds.
- **The belt is gitignored** (`others/acceptance/conveyor-2/observer/`). Grepped this phase:
  NO probe pins a closed kind LIST, so the additive `pre_entry` member breaks nothing.
- **Relay-reliability (OPEN, routed to f10):** the observer brain does not reliably turn an
  imperative "send this to …" into a `propose_relay` CALL (probes 06/15/16a red). Do NOT
  iterate wording — owner live acceptance + the f10 nightly polygon own it.
- **FSM stash at dialog entry:** `_enter_dialog` re-seeds the topic FSM but MUST carry
  `pending_files` over (post-work bug `904d8ab1`). Any new pre-dialog FSM key needs the same.
- **`delivered_refs` / `observer_proposals` thread queries:** two WHERE variants
  (`IS NULL` vs `= $n`) — `IS NOT DISTINCT FROM` cannot probe the index (EXPLAIN-proven).
- **mypy per-file scope trap:** the FULL changed set found 3 strict errors the per-task runs
  missed (f8c lesson, reproduced exactly). Always run the changed-set command.
- **PARALLEL-SESSION COMMIT SWEEP:** stage with explicit pathspecs; stage and commit in
  SEPARATE Bash calls (a hook enforces it); never stage a directory blindly.

## NOT DONE / residual (mandatory)
- **LIVE acceptance on the real Telegram dev bot is NOT done for f9** — no question was ever
  asked end-to-end against a real doctor group. Everything is proven by the automated suite
  only (`pytest tests/` → 7357 passed). Restart the dev bot after any merge (METHOD trap 1).
  This carries the f7+f8a+f8b+f8c live acceptance that was already owed.
- **No f9 acceptance-belt probes were written.** The belt was only GREPPED for kind-vocabulary
  assumptions (clean). A question-flow probe (scene 1 → ✅ → repaint) does not exist.
- **Brain behaviour is NOT eval-guarded.** The doctor «Pre-entry questions» section and the
  manager sections are pinned by CONTRACT tests (token presence) only — no golden-task eval
  proves the brain actually reaches for `ask_doctor` or classifies a `pre_entry` FACTS kind
  in a live run. `dev-ai-brain`'s eval gate is therefore NOT satisfied; f10's polygon owns it.
- **The two new popups' UZ halves are standard mirrors** of the owner-approved RU (carried
  from Design); not separately owner-reviewed — falls under the carried live acceptance.
- **`ProducerMsg.SURROGATE_DENIED_PRE_ENTRY` / `DONOR_DENIED_PRE_ENTRY` are English brain
  signals shown via `_program_gate`** — they are relayed by the brain, never rendered raw to
  the manager, so they carry no UZ pair by design (the `_t` rule does not apply to
  model-facing strings). Flagged here because it looks like a missing translation.
- **One pre-existing lint error remains in the changed set** —
  `tests/apps/potential/features/potential_pipeline/render/test_s23a_button_system.py:50`
  `PLR0913 (9 > 8)`. PROVEN pre-existing (it fires on the pre-f9 revision of that file);
  same debt class as the two factories named in the f8c residuals.
- **`_render_generic` still serves doctor-DIRECTION messages in advisor HISTORY** (bare
  «doctor message», no text) — pre-existing, out of f9 scope, noted because the new renderer
  sits right beside it.
- process-observations appended by this Execute session: **0** (honest zero — no rule or
  skill defect surfaced; every gate that fired was correct and caught a real problem).

## Residuals carried from f8c close (unchanged, mandatory)
- **Voice transcription never exercised against a real Telegram voice file** — carried.
- **Relay path (belt probes 06/15/16a) still red** — routed to f10, deliberately not iterated.
- **The 6 corpus-anchored probes (f8c T15 Step 1) NOT written** (incl. the Dusbaeva Dilshoda
  3-turn anchor) — need real corpus + owner live acceptance; owner/f10 own them.
- **Belt probe_14 supersede-strip red** — pre-existing f8b structural debt
  (`pending_proposal_id` FSM key gone), not an f9 regression.

## ⚠️ Owner — proposals
- **applied-sync (standing exception 2) — OWNER-APPROVED 2026-07-21:** `.claude/rules/timezone.md`
  gained ONE registry row — «Question line dates + question fold (`question_state.py` /
  `render/question_line.py`) | Asia/Tashkent | `ev.created_at.astimezone(TASHKENT).date()`».
  Required by that rule's own «keep this file in sync» clause; applied in the same change
  (commit `895d9a04`). The owner reviewed and APPROVED it (this chat 2026-07-21) — no longer a
  pending proposal, no change to the row wording requested. No other rule file was touched.
- **`docs/development/plans/2026-07-10-dry-4-research-brief.md` has been dirty in the working
  tree since before this phase** (it predates f9 — untouched by every f9 commit). Left exactly
  as found; it trips the plan-gate hook's "dirty docs" notice on every commit.
- STILL OPEN from the f8c fix pass, unchanged: `DeliveredRef.ref` per-kind models ·
  `GateCause` / `ProposalPressSide` splits (condition-gated) · f8a cosmetic function splits ·
  two over-cap test factories · `GENERAL_THREAD_ID==1` defensive branch untested ·
  pr-test-analyzer f7 coverage gaps · `action_blocked_popup` unregistered · repo-wide ~41
  E501/B008/F401 · the f6/f8a applied-sync rows.

## NEXT
Post-work — invoke `dev-post-work` → run the sequential quality gate over the f9 diff, then
delete this hand-off + the f9 plan + the PARENT conveyor-2 doctor design, and seed f10.

## OUT of scope
- f10 brain-polish (owns relay-reliability, the nightly polygon and the model bake-off).
- Conveyor-3 treatment execution; the manager's potential-pipeline flows/cards UX.
- Deployment (owner big-bang). Do NOT merge to `main`.
