# Hand-off — conveyor-1-fix-2a (voice + board polish)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-2a".
**Design:** `docs/development/plans/2026-07-08-conveyor-1-fix-2a-design.md` (the full spec).
**Plan:** `docs/development/plans/2026-07-08-conveyor-1-fix-2a-plan.md` (15-task graph + the
**«Execute divergences»** section — READ IT).

## Checklist
- [x] Design · commit `4ba870ae`
- [x] Plan · commit `8fec61ce` (+ `1918e950`)
- [x] Execute · commit `1b3f4651` (final of 15 task commits `93830442`→`1b3f4651`)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Round-2 of the Конвейер-1 live-acceptance fixes — the **voice + board-polish** slice. 13
render/brain/UX items on the shipped round-1. No migration, no new service. SHIPPED.

## LOCKED decisions (all shipped as designed)
- Two-phase split; fix-2b = items 7/8/9 only (NOT designed).
- Item 5 collapsed topic card · Item 6 eager topic (green now, honest "topic exists", REUSE cleanup)
  · Item 14 card→HTML by dropping `parse_mode=None` + escape · Item 15 REROUTE (feature stays) ·
  colours 🟢 exists / 🔵 press-creates.

## SCOPE of next step (Post-work)
Run the pre-deploy quality gate over the phase diff (`git diff 1918e950..HEAD`): `/lint` →
`/test-quality` → `/audit` → `/pr-review-toolkit:review-pr`. Fix every finding. Then the Post-work
hand-off/backlog delete + next-phase seed. **NO deploy** — conduit is pre-big-bang (see OUT).

## READ-FIRST (Post-work session)
1. The plan's **«Execute divergences»** section — 5 recorded deviations (esp. the T8 descope flag +
   the C9 guard change the plan under-specified). The reviewer must weigh these, not re-flag them.
2. `docs/development/ledger.md` — the Execute step ledger (evidence + shas).
3. This file's GOTCHAS.

## GOTCHAS (learned this session)
- **Eager topic is a BEHAVIOUR CHANGE (item 6):** every `create_send` now emits `topic_created` at
  send time + greens the ANNOUNCED card's `📂`. This forced 4 scenario-test rewrites
  (`tests/apps/lab/scenarios/test_lab_board_e2e.py`) — event order `[announced,topic_created,came]`,
  4-button ANNOUNCED card, rebuild-after-sweep. Expected, not a regression.
- **Double-`topic_created` was a PLAN FLAW, fixed:** the plan had both `create_send` AND
  `post_topic_anchor` call `set_topic_thread`. Fixed by moving the bind OUT of the anchor into the
  callers (open_topic binds AFTER; eager binds BEFORE its f&f anchor). `topic_created` fires once.
- **C9 guard change the plan MISSED:** `TopicGroupGuard` DELETES every non-bot message on the board
  thread. Pointing it at General (thread 1) would delete general Q&A text. Fixed: the guard now
  PASSES an allowed operator's TEXT on the General thread (→ dialog) while deleting stray FILES.
- **`_CARD_PARSE_MODE` drift-lock** (`test_card_parse_mode_boundary.py`) freezes 5 HTML card sites
  vs 6 plain sites — a new lab card/text send must respect it (the lock greps for `parse_mode=None`
  in code AND comments, so don't write that literal token in a card_ops comment).
- **Bootstrap runs on EVERY startup** (`board/_bootstrap_boards`): renames General + re-posts the
  header each boot (idempotent, failure-isolated). Accepted (low-restart lab).
- **`GENERAL_THREAD_ID = 1`** lives in `libs/topics/topic_service.py`; the mock mirror is in
  `tests/mock_server/chat_state.py`.
- **`bootstrap_board` was orphaned** (obs 3233) — now wired into `board/setup()`.

## NOT DONE / residual (mandatory)
- **T8 per-file received-ack suppression DESCOPED** — owner-review flag (plan «Execute divergences»).
  The core (per-send lock + album `batch_ack` + ordered dispatch) meets the success criterion; full
  received→verdict collapse needs risky surgery on the critical intake reply lifecycle. Owner decides
  a follow-up.
- **T14 seed** (`others/acceptance/seed_lab.py` `"ACC Ruslan"`→`"Ruslan"`) — edited but GITIGNORED
  (`others/`), so NOT committed; anyone re-running the acceptance seed picks it up automatically.
- **1 pre-existing test failure — NOT this phase:** `test_normalizer_surface.py::…_shape_manager`
  fails `assert cfg.model=='opus'` because the owner's UNTOUCHED working-tree edit
  `libs/llm/engine/normalizer_surface.py` sets `MODEL_SONNET` (fix-2b item 7). Plan said leave it;
  left it. Post-work must NOT "fix" it — it's fix-2b's TEMP.
- **process-observations.md: 0 lines this session** — the two plan gaps (double-event, C9 guard) were
  plan-detail misses I handled in-flight + recorded as Execute divergences, not rule/skill defects.
- An unrelated owner commit `cd7768ec` (Конвейер-1-fix-3 backlog) landed on master mid-session — not
  ours, harmless.

## ⚠️ Owner — proposals
- **T8 received-ack suppression** — want the full «1 batch ack + N verdicts» (suppress per-file 📥)?
  It needs an intake reply-lifecycle change (reply_id None across download-fail/poller/verdict).
  · re-run: a fix-2b-adjacent task · harden: none (deliberate scope call).

## NEXT
Post-work — invoke `dev-post-work`. Run the quality gate over `git diff 1918e950..HEAD`; then the
Post-work delete + next-phase seed. Test cmd: `pytest tests/apps/lab/ tests/libs/ tests/mock_server/`.

## OUT of scope
- fix-2b items 7 (Sonnet 5) / 8 (vision routing) / 9 (duplicate guard) — separate Design.
- Any deploy (conduit pre-big-bang; not this phase's concern).
- The owner's `normalizer_surface.py` MODEL_SONNET edit — leave untouched.
