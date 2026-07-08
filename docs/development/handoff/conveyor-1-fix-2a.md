# Hand-off — conveyor-1-fix-2a (voice + board polish)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-2a".
**Design:** `docs/development/plans/2026-07-08-conveyor-1-fix-2a-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-08-conveyor-1-fix-2a-plan.md` (READ SECOND — the 15-task TDD graph).

## Checklist
- [x] Design · commit `4ba870ae`
- [x] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Round-2 of the Конвейер-1 live-acceptance fixes — the **voice + board-polish** slice
(fix-2a). 13 render/brain/UX items on top of the SHIPPED round-1 (`lab-fix1`/`lab-fix2`,
`4f8aab87`→`cd8281ec`). No new package/service, **no migration**. The engine/anti-fraud
slice (Sonnet 5, per-category vision, cross-contact duplicate guard) is deferred to
**fix-2b** (separate Design).

## LOCKED decisions (owner-confirmed this session — do NOT re-litigate)
- **Two-phase split, fix-2a first.** fix-2b = items 7/8/9 only.
- **Item 5** = girl-topic card opens with the analyses list **collapsed** (`expanded=False`);
  the `[📋]` toggle is UNCHANGED. No accordion, no HTML for this item.
- **Item 6 = 6-fast eager topic.** At `create_send`: fast `createForumTopic` on the
  critical path → paint the board card's `📂` as a **🟢 URL button immediately**; the heavy
  body (pinned passport card + pin + `header_message_id`) runs in a **supervised
  fire-and-forget task**. Green = "topic EXISTS" (honest — the thread is created before the
  green paint); a first-second tap lands in a momentarily-empty-but-real topic (no 404).
- **Item 6 cleanup = REUSE only.** Terminal-delete (`mark_no_show`/`cancel_send`) + 12h
  idle-sweep already cover eager topics; an unopened eager topic self-heals to lazy
  rebuild-on-press. No new deletion mechanism.
- **Item 14 = card → HTML** by DROPPING the card's `parse_mode=None` override (global default
  is already HTML) and escaping embedded fields via `md_to_telegram_html`. Topic TITLES stay
  plain (Telegram titles have no HTML).
- **Item 15 = REROUTE, not remove.** Girl-less general questions now go INTO the General
  «Анализы» topic (item 13), not a separate «❓ Общие вопросы». The FEATURE stays; the
  Конвейер-2 "girl-less message route" backlog input is **NOT** struck.
- Colour semantics: 🟢 = topic exists (jump); 🔵 = no topic yet (press creates). "Opened"
  (operator visited) is not a button state.

## SCOPE of next step (Plan)
Turn the design's §4.1–§4.16 into a zero-context TDD plan. Item groups + their touch-points:
- **Brain (1–4, 15-brain):** `ai/common/rules/dialog-output.md`, `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`, `6-pipeline-knowledge.md:5` (the `+`).
- **Lab render/topic (5,6,10,14):** `apps/lab/features/board/render.py` (`STATUS_GLYPH`, `topic_title`, `card_keyboard` ANNOUNCED-gains-Mavzu), `intake_render.py` (card→HTML + escape), `board_service.py` (`open_topic` `expanded=False`, extract `_post_topic_anchor`), `send_service.py` (eager create + deferred body).
- **Intake UX (11,12):** `templates.py` (`BoardTemplates` pools), `board/handlers.py` (`on_premature_file` per-send lock + `media_group_id`/debounce batch ack).
- **Topic consolidation (13,15):** `libs/topics/topic_service.py` (`bootstrap_board` rename General→«Анализы», wire it in — currently orphaned), `board_service.py`/`send_service.py`/`apps/lab/config.py` (`board_topic_id` → General thread; `_ensure_general_topic` dropped, general delivery → General), `apps/lab/features/dialog/handlers.py`, `apps/potential/mcp_producer_tools.py`.
- **TTL (16):** `apps/lab/services/topic_sweep_source.py` (`_IDLE_HOURS` 24→12) + `topic_service.py:121` comment.
- **Seed:** `others/acceptance/seed_lab.py` (drop "ACC …", clean pseudonym).

## READ-FIRST (Plan session)
1. `docs/development/plans/2026-07-08-conveyor-1-fix-2a-design.md` — the spec; §5 Grill lists the 7 risks Plan must task tests for.
2. `libs/telegram/markdown_html.py` + `libs/providers/infra.py` — why the card can just DROP `parse_mode=None` (global HTML) and how to escape (item 14).
3. `apps/lab/services/board_service.py::open_topic` + `send_service.py::create_send` — the eager-topic extraction point (`_post_topic_anchor`) and where the green button is painted (item 6).
4. `telegram-features` skill — General topic `message_thread_id` semantics + `editGeneralForumTopic`/`pinChatMessage` (item 13) BEFORE coding; check `tests/mock_server/` coverage for the General-rename route (`testing.md` Mock-parity).
5. `.claude/rules/handlers.md` (§13 background render, §18 edit-only) + `async-python-patterns` — the per-send lock + supervised f&f (items 6, 12).

## GOTCHAS
- **card→HTML blast radius (item 14):** EVERY lab card send/edit passes `parse_mode=None`
  explicitly today — `create_send`, `open_topic`, the new `_post_topic_anchor`,
  `_edit_board_card`, `toggle_list`, `toggle_topic_card`, `cancel_send`, and the intake sync
  edit. A MISSED site renders raw `<b>` or throws "can't parse entities". Blast-grep + a
  drift-lock that every card caption is escaped. Unescaped `<`/`&` in pseudonym/note/passport
  name = injection/parse risk.
- **`_utf16_len` caption budget** counts tag chars → over-counts → conservative (safe); the
  degrade path must still emit valid escaped HTML.
- **Two "general" concepts (items 13 vs 15) CONVERGE but are different mechanisms:** item 13 =
  Telegram built-in General (`editGeneralForumTopic`); item 15 = the on-demand
  «❓ Общие вопросы» (`general_topic_id`/`lab_general:*`) whose messages now retarget to
  General «Анализы». Don't collapse the code paths blindly.
- **Eager-topic race (item 6):** a file dropped / `📂` tapped BEFORE `_post_topic_anchor` sets
  `header_message_id`. Topic exists (no 404); intake must tolerate a missing header until the
  anchor lands; `open_topic` stays idempotent (touch on exists). **Required E2E:** eager topic
  → immediate file drop before the anchor task completes.
- **`bootstrap_board` is orphaned today** (obs 3233 — never called). Item 13 wires it in; don't
  assume it already runs.
- **Item 11 stage names:** the SHIPPED ladder is `received/waiting/reading/crosscheck` (NOT the
  WIP doc's `received/queued/processing`). Reword those actual stages; leave `_STATUS_LINES`
  (per-verdict) untouched (verdict-coverage test guards them).
- **Per-send lock** is process-local (single uvicorn worker per `main.md`) — correct; do NOT
  reach for Redis here.
- **Naming:** the shipped commit prefix `lab-fix2` is round-1. Use a DISTINCT prefix for this
  phase (e.g. `lab-fix2a`) so history is unambiguous.

## NOT DONE / residual (mandatory)
- Plan not written (this was Design).
- `telegram-features` verification of General `message_thread_id` semantics + mock coverage for
  `editGeneralForumTopic` — flagged, to be done AT Plan (design §5 risk 5), NOT verified this
  session.
- fix-2b (items 7/8/9) NOT designed — separate session; detail still lives in
  `2026-07-07-conveyor-1-fix-2-design.md` §4.7–4.9 (kept as the fix-2b seed, referenced by its
  backlog row → not an orphan).
- The old WIP `2026-07-07-conveyor-1-fix-2-design.md` is NOT deleted (it is the fix-2b seed).
  It still lists the 2a items too — superseded by THIS doc for 2a; ignore its 2a content.
- Uncommitted working-tree edit `libs/llm/engine/normalizer_surface.py` (owner's TEMP
  `MODEL_SONNET`) left untouched — it is fix-2b item 7's territory, not fix-2a.
- process-observations.md: **0 lines appended this session** (nothing broken/stale/contradictory
  noticed in the rules/skills used).

## NEXT
Execute — invoke `dev-execute`. Follow `2026-07-08-conveyor-1-fix-2a-plan.md` task-by-task (TDD,
per-task commit, prefix `lab-fix2a`). Task order: T1 (card_ops merge) → T2/T3/T5 → T6 → parallel
T4/T7/T12/T13/T14; T9 (mock-parity) → T10 → T11; T15 knowledge-sync. Run tests via
`pytest tests/apps/lab/ tests/libs/ tests/mock_server/`.

## PLAN OUTPUTS (key decisions locked at Plan)
- **parse_mode boundary (INVARIANT):** 5 CARD sites → HTML (via the new `card_ops.py` helpers);
  6 PLAIN sites (deliver_message text, not_arrived_yet, dialog body, intake ladder ×3) STAY
  `parse_mode=None`. A T2 drift-lock freezes this.
- **General topic = `message_thread_id=1`** (verified). Board retargets from `board_topic_id` to
  thread 1; `GENERAL_THREAD_ID = 1` constant; guard/`__init__` comparisons updated (5 sites).
- **Mock-parity (T9) BEFORE item 13 (T10):** mock lacks `editGeneralForumTopic` — add it + General
  model + `/mock-sync`, else T10 tests false-green.
- **Two structural refactors are their own tasks:** T1 (merge 3 card-edit dups + 2 card-post blocks
  → `card_ops.py`, behavior-preserving, parse_mode stays None) and the T10 `bootstrap_board` rewrite
  (hide+create → `editGeneralForumTopic` rename; it is orphaned today — T10 wires it in).
- **New f&f task sets** `_ANCHOR_TASKS` (T6) + `_BATCH_TASKS` (T8) MUST be added to the E2E
  `_drain_all_renders` (`testing.md §21`) or renders leak past teardown.

## OUT of scope
- fix-2b items 7 (Sonnet 5), 8 (vision routing), 9 (duplicate guard).
- Identity ladder, vision reading, dispatch mechanics, intake correctness (round-1, verified).
- Any deploy (conduit is pre-big-bang; not this phase's concern).
