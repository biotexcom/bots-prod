Full-flow scenario tests for all features. Verify every feature has end-to-end coverage.

## Scope

$ARGUMENTS — one `<project>/<feature>` (e.g. `call_bot/trainee`, `lab/board`). If no argument — check ALL projects under `apps/`.

## Preparation

Read `.claude/skills/writing-python/testing.md` (plus the `testing-*` parts beside it) and the testing rule `.claude/rules/testing.md`.

## Steps

### 1. Inventory features and existing E2E tests — sweep, never a fixed list

The monorepo holds SIX projects under `apps/`, each with its own features and its own
E2E suite; the suite dir name is NOT uniform (`tests/apps/<proj>/scenarios/` for most,
`tests/apps/lab/e2e/` for one). So discover both sides mechanically — an enumerated list
rots the moment a project lands:

```bash
# Every feature of every project
ls -d apps/*/features/*/ | grep -v __pycache__

# Every existing e2e / scenario suite, whatever it is called
find tests -path '*scenario*' -o -path '*e2e*' | sort
```

Map each `apps/<proj>/features/<name>/` to the suite that covers it. A project whose
features appear on the left with NO suite on the right is the first gap to report.

### 2. For each feature — define full flow

Read the feature's handlers, dialogs, middleware to understand the complete user flow:

**`apps/call_bot/features/trainee/`** (обзвон, private DM):
- `/start` (`handlers/start.py`) → `ManagerAccessMiddleware` checks DB → onboarding + batch render
- Batch list (`render_batch.py`) → trainee clicks a contact → `handlers/card.py::on_contact` renders the card
- Card → 📞 `on_call` → Unitalk call → 🔄 `on_refresh` picks up the result
- Disposition (`handlers/disposition.py::on_disposition`) → contact patched → card re-rendered
- Add contact (`handlers/add_contact.py`) → FSM `AddContactSG.waiting_phone` → phone entered → saved
- Junk message in a `waiting_*` state → global `ContentFilterMiddleware` blocks → auto-delete

**`apps/lab/features/board/`** (lab, supergroup topics):
- Board card posted by `SendService.create_send` → `TopicGroupGuard` gates the group
- Operator clicks Keldi (`handlers.py::on_arrive`) → confirm (`on_arrive_confirm`) → card repaint
- No-show / cancel (`on_no_show` → `on_no_show_confirm`, `on_cancel`) → send closed, dates in the header
- Mavzu (`on_topic`) → personal topic created lazily and bound to the send
- File sent before the topic exists (`on_premature_file`) → rejected, not swallowed

### 3. Check coverage gaps

For each flow step:
- Does a scenario test exist that covers this step?
- Are edge cases covered (access denied, invalid input, empty batch)?
- Are middleware interactions tested (AccessMW → handler → ContentFilterMW)?

### 4. Write missing scenario tests

Write it into the project's OWN suite (the one step 1 found — e.g.
`tests/apps/call_bot/scenarios/`) and drive it through that suite's `e2e_bot` fixture
(defined in the suite's `conftest.py`): real services + real repos + real middleware,
only the external boundaries mocked (`testing.md` §18). Live model:
`tests/apps/call_bot/scenarios/test_pipeline_entry_e2e.py`.

```python
pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]


async def test_trainee_full_flow(e2e_bot: MockTelegramBot, seeded_trainee: None):
    # 1. /start as a registered trainee
    await e2e_bot.send_message("/start")
    # 2. Verify the batch list rendered
    # 3. Open a contact card
    await e2e_bot.click_button(TraineeAction(action="contact", contact_id=cid).pack())
    # 4. Verify the card is displayed
    # 5. Press a disposition button
    # 6. Verify it landed in the DB and the card was re-rendered
```

Each scenario test = one complete user journey, multiple assertions along the way.

### 5. Run the suites you touched

Feed step 1's sweep straight into pytest — no hardcoded dir:

```bash
pytest $(find tests -type d \( -name scenarios -o -name e2e \) | sort) -x -v
```

DB tests run fully parallel — per-worker Postgres databases (`testing.md` §1); no grouping markers.

### 6. Run the full suite

```bash
pytest tests/
```

The whole suite is the ONE canonical command (`testing.md` §1) — handler-integration tests
live beside their feature under `tests/apps/<proj>/features/`, not in a separate dir.
Verify nothing broke.

## Report Format

```
## E2E Coverage

One section per `apps/<proj>/features/<name>/` the step-1 sweep found, e.g.

### `apps/call_bot/features/trainee/` → `tests/apps/call_bot/scenarios/`
- /start → batch rendered: ✅ covered / ❌ missing
- Card open + call: ✅ covered / ❌ missing
- Disposition recorded: ✅ covered / ❌ missing
- Access denied flow: ✅ covered / ❌ missing
- Junk message blocking: ✅ covered / ❌ missing

### `apps/lab/features/board/` → `tests/apps/lab/scenarios/` + `tests/apps/lab/e2e/`
- Keldi → confirm → repaint: ✅ covered / ❌ missing
- No-show / cancel close: ✅ covered / ❌ missing
- Mavzu topic creation: ✅ covered / ❌ missing
- Access denied (TopicGroupGuard): ✅ covered / ❌ missing

## Written: N new scenario tests
## Result: all green / N failed
```

## Rules

1. Use `MockTelegramBot` for all E2E tests — never real Telegram API
2. The project's own `e2e_bot` fixture — real services + real repos, only external boundaries mocked
3. One test = one complete user journey (multiple steps, multiple assertions OK)
4. Test both happy path AND error paths (access denied, invalid input, empty data)
5. E2E modules carry `pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]` — NO `xdist_group` (per-worker DBs, `testing.md` §1/§19)
6. If a flow step can't be tested due to missing mock_server support — flag it, don't skip
7. After writing tests, run them and fix failures before reporting
