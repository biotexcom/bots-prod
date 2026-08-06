# T13 — the rich checklist card, production code DONE, test migration NOT

**Why this exists.** T13's production half was written and is `mypy`-clean; its
TEST half is ~74 assertions that pin the RETIRED caption shape. Each of those
needs a real per-test judgement — «this asserts behaviour we deliberately
removed» versus «this caught a regression I just introduced» — and that
judgement is exactly what degrades at the end of a long session. Landing 74
half-considered test edits is how a real regression ships. So the tree was
restored to green at `6146f0517` and the work parked HERE instead of `others/`,
which is gitignored and would not survive to the next session.

## How to resume (one command, then the real work)

    git apply docs/development/wip/T13-rich-card-production.patch
    cp docs/development/wip/T13-rich_card.py apps/lab/features/board/rich_card.py

The patch does NOT contain `rich_card.py` (it was untracked when the diff was
taken) — that is why it ships beside it.

## What the patch already contains, and what it does NOT

DONE — `uv run mypy apps libs main.py` was **Success, 668 files** with all of it
applied:
- NEW `apps/lab/features/board/rich_card.py` — `build_rich_card`, the accepted
  layout: photo first · header · bar + **bold** counter · dated state line ·
  manager · three COLLAPSED `InputRichBlockDetails` with native checkboxes.
- `intake_render.py` — three NEW shared seams so the rich card and the HTML
  caption cannot drift: `header_line`, `card_state_zone` (returns bar / counter /
  state separately, because the counter is a bold NODE in the rich card), and
  `checklist_groups` (title + rows carrying the FILLED flag instead of a glyph).
- `card_ops.py` — `post_card_photo` / `edit_card_caption` keep their NAMES and
  call sites (the ast-grep rule and every caller keep working); their bodies are
  now `send_rich_message` / `edit_message_text(rich_message=…)`.
  `edit_card_caption_raw` → `edit_card_rich_raw`. `expanded` is gone from every
  signature.
- `libs/telegram/group_sender.py` — a `send_rich_message` method (norm 10: a lab
  group send never reaches for the raw `bot`) and `edit_message_text` learns the
  `rich_message` argument, hashing whichever body arrived so a rich repaint
  coalesces like any other edit.
- `render.py` — `_list_toggle_btn` DELETED, `card_keyboard` lost `expanded`, and
  `[📂 Mavzu]` takes the top row of its own.
- `board_service.py` — `toggle_list` / `toggle_topic_card` replaced by ONE
  `board_keyboard(send_id)`, which is all the confirm back-out still needs.
- `handlers.py` — both toggle handlers and `_edit_card` deleted.
- `callbacks.py` — `LIST_SHOW` / `LIST_HIDE` / `TOPIC_LIST_SHOW` /
  `TOPIC_LIST_HIDE` deleted. `templates.py` — `list_show` / `list_hide` deleted,
  three group titles added (NO counts — the owner's rule).
- `snapshot.py` — `board_expanded` removed. `lab_repo.py` —
  `set_board_expanded` deleted. `card_sync.py` — both copies now render
  identically and differ only by keyboard.
- The mechanical half of the test migration is already in the patch too
  (`expanded=` stripped, `edit_card_caption_raw` renamed in 4 test files).

NOT DONE — this is the actual remaining work:
- **~74 test assertions** still expect `bot.send_photo` + a `caption`. They fall
  into buckets a reader can work through quickly, but each needs the judgement
  above: `test_card_ops` · `test_card_sync` · `test_card_zones` ·
  `test_card_caption` · `test_caption_budget_property` · `test_intake_render` ·
  `test_render` · `test_handlers` · `test_templates` · `test_snapshot` ·
  `test_lab_repo` · `test_board_service` · `test_send_service` ·
  `test_lab_intake_service` · `test_lab_board_e2e` ·
  `test_card_parse_mode_boundary`.
- The plan's OWN test list for T13 (`tests/apps/lab/features/board/test_rich_card.py`
  — three collapsed details, native checkboxes, photo first, bold-not-code
  counter, two groups when there is no anketa slot, the golden wording
  assertion, and the keyboard trio) is NOT written yet.
- `test_card_edit_seam_drift`'s allowlist should SHRINK (the toggle sites are
  gone) and its size assertion move with it.
- **`card_caption` is left alive on purpose** — nothing calls it after the patch,
  but its tests are the golden WORDING reference the rich card's zones must match.
  Decide deliberately: keep it as the reference (and say so in its docstring), or
  delete it and move the golden assertion onto `card_state_zone` / `header_line`.
  Do not let it become silently dead.

## The one live fact that made T13 safe to write at all

T10 ran for real against Telegram (2026-08-06, `others/t10_rich_edit_probe.py`):
ten consecutive edits, every one accepted, and the server returned the full
structure each time. `is_open` turns out to be **input-only** — Telegram accepts
it and never echoes it back — which is why every repaint re-sends the whole
tree instead of trusting stored state.
