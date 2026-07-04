Full-flow scenario tests for all features. Verify every feature has end-to-end coverage.

## Scope

$ARGUMENTS — specific feature name (e.g., "manager", "topic"). If no argument — check ALL features.

## Preparation

Read skill `~/.claude/skills/python-testing-strategies/SKILL.md` and the testing rule `.claude/rules/testing.md`.

## Steps

### 1. Inventory features and existing E2E tests

```bash
# List all features
ls apps/call_bot/features/

# List existing scenario tests
ls tests/scenarios/ 2>/dev/null || echo "No scenarios dir"
```

Map each feature to its expected scenario test file.

### 2. For each feature — define full flow

Read the feature's handlers, dialogs, middleware to understand the complete user flow:

**`features/manager/`:**
- /start → ManagerAccessMiddleware checks DB → dialog opens
- Batch list window → getter loads contacts → user clicks contact
- Contact card window → user sees details → clicks call result button
- Call result → service records result → next contact or back to list
- Junk message → ContentFilterMiddleware blocks → auto-delete

**`features/topic/`:**
- Menu appears in topic → owner clicks button
- Upload CSV → TopicAccessMiddleware checks → FSM waiting_csv → file received → ImportService → result
- Clear → confirmation → bulk delete
- Add manager → FSM waiting_manager_id → ID entered → saved

### 3. Check coverage gaps

For each flow step:
- Does a scenario test exist that covers this step?
- Are edge cases covered (access denied, invalid input, empty batch)?
- Are middleware interactions tested (AccessMW → handler → ContentFilterMW)?

### 4. Write missing scenario tests

Use `MockTelegramBot` + `ScenarioProvider` (real services + real repos + mocked external APIs):

```python
@pytest.mark.asyncio
async def test_manager_full_flow(mock_bot: MockTelegramBot):
    # 1. Send /start as registered trainee
    await mock_bot.send("/start", chat_id=MANAGER_CHAT_ID)
    # 2. Verify dialog opened with batch list
    # 3. Click on first contact
    # 4. Verify contact card displayed
    # 5. Click call result
    # 6. Verify result recorded and next contact shown
```

Each scenario test = one complete user journey, multiple assertions along the way.

### 5. Run all scenario tests

```bash
pytest tests/scenarios/ -x -v
```

DB tests run fully parallel — per-worker Postgres databases (`testing.md` §1); no grouping markers.

### 6. Run all handler integration tests

```bash
pytest tests/handlers/ -x -v
```

Verify nothing broke.

## Report Format

```
## E2E Coverage

### `features/manager/`
- /start → dialog open: ✅ covered / ❌ missing
- Batch navigation: ✅ covered / ❌ missing
- Call result recording: ✅ covered / ❌ missing
- Access denied flow: ✅ covered / ❌ missing
- Junk message blocking: ✅ covered / ❌ missing

### `features/topic/`
- Upload CSV flow: ✅ covered / ❌ missing
- Clear flow: ✅ covered / ❌ missing
- Add manager flow: ✅ covered / ❌ missing
- Access denied flow: ✅ covered / ❌ missing

## Written: N new scenario tests
## Result: all green / N failed
```

## Rules

1. Use `MockTelegramBot` for all E2E tests — never real Telegram API
2. `ScenarioProvider` with real services + real repos for realistic flows
3. One test = one complete user journey (multiple steps, multiple assertions OK)
4. Test both happy path AND error paths (access denied, invalid input, empty data)
5. E2E modules carry `pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]` — NO `xdist_group` (per-worker DBs, `testing.md` §1/§19)
6. If a flow step can't be tested due to missing mock_server support — flag it, don't skip
7. After writing tests, run them and fix failures before reporting
