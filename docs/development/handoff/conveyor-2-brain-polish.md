# Hand-off — conveyor-2-brain-polish (ф10)

**Backlog row:** `docs/development/backlog.md` → conveyor-2 section → "ф10 conveyor-2-brain-polish".
**Design:** — none by owner order (2026-07-17: NOT a Design→Plan cycle — a RUN-AND-TUNE phase,
his word «прогонка»). The decisions live in project memory
`project_conveyor2_f10_brain_polish.md` (verbatims + case-bank seeds + model bake-off gate).
**Plan:** — not written, not owed.

## Checklist
- [ ] Owner LIVE acceptance of f7..f9 (BLOCKS everything below)
- [ ] Prep: freeze the judge + hold-out split (a page in the polygon folder, not a design doc)
- [ ] Night hard-case loop + morning owner review (repeat until owner closes)
- [ ] Model bake-off Sonnet 5 vs Opus 4.8 (frozen judge; latency + $200/mo-pool burn gate)

## WHAT this phase is
Run-and-tune over ALL conveyor-2 brains (doctor operator + lab operator + manager assistant)
once every build phase is closed (they are — ф1..f9 all shipped, f9 closed 2026-07-21).
Three owner-ordered bundles: (a) the night hard-case loop with a FROZEN judge + hold-out split,
morning = brain diff + per-case was/now table for owner review, NEVER auto-deploy; (b)
human-toned SHORT replies on every surface (the confirm screen = the executable instruction
verbatim, `instruction_result_tail` = «и прислать результат», no labels/jargon/decision meta);
(c) the universal executability law (record only steps a non-medic manager can relay VERBATIM,
plus the manager-comprehension re-check). Full verbatims: the memory file.

## LOCKED decisions
- Big-bang: NEVER merge to `main` (`feedback_conveyor_no_interim_stubs`); NO interim stubs.
- Brains: English-only, zero Cyrillic in the operator bundles; interface tokens byte-identical
  (enum-driven contract tests pin them).
- NO Design→Plan→Execute ceremony for ф10 (owner 2026-07-17) — only the judge-freeze prep page.
- The f8 «single-tier Sonnet 5 observer» lock is REOPENED here by the owner himself,
  evidence-gated: switch to Opus 4.8 ONLY if measurably better on the frozen judge AND latency
  (~43 s cold / ~10 s warm Sonnet baseline) + pool burn stay acceptable.
- Reward-hacking guard (SELFOPT prior-art): frozen judge + hold-out cases + 2–3 runs per case;
  the judge grades OUTCOMES (e.g. "RELAY_OUT row exists" — code-check), never wording.

## SCOPE of next step
1. **Owner live acceptance FIRST** — f7+f8a+f8b+f8c+f9 all carry it as owed: no question was
   ever asked end-to-end against a real doctor group. Restart the dev bot after any merge
   (acceptance METHOD trap 1; entry = `others/acceptance/METHOD.md`).
2. Then the prep page: freeze the judge + hold-out split in the polygon folder
   (`others/acceptance/conveyor-2/observer/` — the belt harness; fresh-session tid fix is in
   `probe_lib.py`, mandatory for brain-edit evals).
3. Then night 1 of the loop (case bank picked WITH the owner: seed #1 = corpus 704287
   do-X-then-decide; seed #2 = RELAY SILENT-DROP, probes 06/15/16a red).

## READ-FIRST
1. `project_conveyor2_f10_brain_polish.md` (memory) — the single durable home of every ф10
   decision + the relay silent-drop diagnostic (failing phrasings = frozen hold-out inputs).
2. `others/acceptance/METHOD.md` — the acceptance method (ШАГ0 «understand code+brains+DB
   100%», categories, oracles, toolkit).
3. `docs/system/apps/doctor/questions.md` + `observer.md` — the shipped f9 behaviour the
   brains drive; the fastest ground truth before touching brain text.
4. `git show 77cf3559` — the f9 post-work fix commit (the repeat-entry ruling cascade was
   structurally unreachable); make the polygon exercise repeat-entry-with-question so the
   repaired path gets live coverage too.

## GOTCHAS
- **The observer does NOT reliably turn an imperative "send this to…" into a `propose_relay`
  call** (probes 06/15/16a red; probe_16b combined-ask passes). The one-shot wording pass
  `eb0c5bff` did not cure it and was deliberately not iterated — that wording is the ф10
  starting base. Candidate angle: tool-first sequencing few-shot in `<example>` tags.
- **Belt probe_14 supersede-strip is red for a STRUCTURAL reason** (f8b removed the
  `pending_proposal_id` FSM key) — pre-existing debt, not a brain failure; do not burn night
  cycles on it.
- **The belt rots silently when a shared signature changes** (f8c lesson): before the first
  night run, re-run the FULL belt once and fix mechanical breaks first.
- **Brain contract tests are enum-driven** (`test_brain_contract.py::
  test_decision_kind_vocabulary_pinned`) — a brain edit that renames an interface token goes
  red in pytest, not in the polygon; run `pytest tests/apps/doctor tests/apps/potential -q`
  after every brain text change.
- **4 dry cards are stale** (report-only): `libs.flows.topic_turns` / `delivered_refs` /
  `bare_capture` / `libs.telegram.dm_files` — pre-f9 debt; restamp on the next touch.
- **A bare `MagicMock` card attribute is TRUTHY** — any new test building a mock card that
  touches gates must set `card.question = QuestionState()` (five f9 modules prove it).
- **PARALLEL-SESSION COMMIT SWEEP:** stage with explicit pathspecs; stage and commit in
  SEPARATE Bash calls (hook-enforced); never stage a directory blindly. sed with `#`
  delimiters mangles lines containing `###` — use the Edit tool on backlog rows.

## NOT DONE / residual (mandatory, carried from f9 close 2026-07-21)
- **Owner LIVE acceptance of f7..f9 on the real dev bot** — everything is automated-suite-proven
  only (f9 close: `pytest tests/` → 7375 passed / 1 xfailed after the post-work fixes
  `77cf3559`).
- **Brain behaviour is NOT eval-guarded** — contract tests pin tokens only; no golden-task eval
  proves `ask_doctor` / `pre_entry` classification in a live run. ф10's polygon owns it.
- **No f9 acceptance-belt probes exist** (a question-flow probe scene 1 → ✅ → repaint).
- **Voice transcription never exercised against a real Telegram voice file** — carried.
- **The 6 corpus-anchored probes (f8c T15 Step 1)** incl. the Dusbaeva Dilshoda 3-turn anchor —
  owner/ф10 own them.
- **The two f9 popups' UZ halves are standard mirrors** of the owner-approved RU, not
  separately owner-reviewed — falls under live acceptance.
- **Review-fan-out RECORD-tier findings** (f9 post-work, deliberately not fixed): widen
  `doctor_message`'s `doctor_id`/`topic_message_id` to `int | None` and drop the `0` sentinels
  (`apps/potential/adapters/doctor_sink.py:161,166`, seam `libs/doctor_link/__init__.py`) ·
  `_QuestionAnswer.clinician_kind: str` → `ClinicianKind` · `QuestionState` illegal-combo
  representability (house fold pattern, act only on a real bug) · `question_board_mid/card_mid/
  glyph` no cross-field invariant (mirrors the `CaseRound` triple) · `_render_generic` still
  serves doctor-DIRECTION advisor HISTORY messages (bare «doctor message») · `pre_entry_stop`
  popup says «до анализов» even when the donor half was closed by a REAL d2 reject (edge-mix
  wording nuance).
- **Pre-existing lint debt:** `test_s23a_button_system.py:50` PLR0913 (9>8) — same class as the
  two f8c factories.
- STILL OPEN from the f8c fix pass, unchanged: `DeliveredRef.ref` per-kind models ·
  `GateCause` / `ProposalPressSide` splits (condition-gated) · f8a cosmetic function splits ·
  two over-cap test factories · `GENERAL_THREAD_ID==1` defensive branch untested ·
  pr-test-analyzer f7 coverage gaps · `action_blocked_popup` unregistered · repo-wide ~41
  E501/B008/F401 · the f6/f8a applied-sync rows.
- **`docs/development/plans/2026-07-10-dry-4-research-brief.md` dirty in the working tree since
  before f9** — untouched by every f9 + post-work commit; left exactly as found.
- process-observations appended by the f9 Post-work session: **2** (stale /e2e inventory paths;
  /commit format contradicts the live conventional style).

## ⚠️ Owner — proposals
- **f9 build_idle_line grew F(41)→F(44)** (`render/idle_line.py`) and `handle_pot_card_action`
  stays E(35) — each phase adds an arm; a split is owner-sized work, flagged, not applied.
- Worktree branch `worktree-selfopt-bootstrap-design` is LIVE (another session, locked
  worktree) — not touched by this close.
- STILL OPEN proposals carried from f9: the f6/f8a applied-sync rows (see the f8c list above).

## NEXT
Owner LIVE acceptance of f7..f9 (the carried residual — nothing in ф10 starts before it), then
the ф10 prep page (freeze judge + hold-out) and night 1. No `dev-*` stage skill applies (owner
order); the memory file + `others/acceptance/METHOD.md` are the route.

## OUT of scope
- Conveyor-3 treatment execution; Конвейер-4; lab-access-mcp (queued LAST).
- Deployment (owner big-bang). Do NOT merge to `main`.
- Iterating relay wording outside the frozen-judge polygon (anti-reward-hack).
