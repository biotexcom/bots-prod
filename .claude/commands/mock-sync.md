Verify mock_server matches current aiogram version and Telegram Bot API. Fix discrepancies.

## Scope

Always checks:
- `tests/mock_server/` — all mock server code
- `apps/call_bot/` — all production code using Telegram Bot API
- `pyproject.toml` — current aiogram version

## Steps

### 1. Read current aiogram version

```bash
grep "aiogram" pyproject.toml
```

### 2. Fetch latest aiogram documentation

Use Context7: `resolve-library-id` for aiogram → `query-docs` for Bot API methods, types, and response formats.

If Context7 insufficient — web search for:
- Telegram Bot API changelog (latest changes)
- aiogram release notes for current version

### 3. Collect production API usage

Scan all `apps/call_bot/**/*.py` for Telegram Bot API calls:
- `bot.send_message`, `bot.edit_message_text`, `bot.delete_message`
- `bot.answer_callback_query`, `bot.send_document`, `bot.send_photo`
- `bot.set_my_commands`, `bot.set_my_name`, `bot.set_my_description`
- `bot.get_file`, `bot.download_file`
- Any other `bot.*` method calls

### 4. Audit mock_server method coverage

Read `tests/mock_server/methods/` and compare with production usage:
- Every `bot.*` method used in production → must have a handler in mock_server
- Handler response format must match real Telegram API response
- Required fields in response must be present

### 5. Audit UpdateBuilder types

Read `tests/mock_server/updates.py` and compare with aiogram types:
- `Message` fields — does UpdateBuilder create messages with all required fields?
- `CallbackQuery` fields — same check
- `Update` structure — matches aiogram's `Update` type?
- `Chat`, `User` objects — required fields present?

Cross-reference with aiogram source types from Context7 docs.

### 6. Audit ChatState behavior

Read `tests/mock_server/chat_state.py`:
- `StoredMessage` — stores all fields that real Telegram returns?
- Message editing — preserves correct fields?
- Message deletion — correct behavior?
- Forum topics — matches real Telegram forum behavior?

### 7. Report discrepancies

```
## Mock Server Sync Report

### aiogram version: X.Y.Z

### Method Coverage
| Method | Production usage | Mock support | Status |
|--------|-----------------|--------------|--------|
| send_message | file:line | methods/messages.py | ✅ / ❌ missing / ⚠️ incomplete |

### UpdateBuilder Types
| Type | Field | aiogram has | Mock has | Status |
|------|-------|------------|----------|--------|
| Message | forum_topic_created | ✅ | ❌ | missing |

### ChatState Behavior
- issue description

### Response Format Issues
- method: field X missing / wrong type / wrong default
```

### 8. Fix discrepancies

For each issue found:
- Add missing method handlers in `tests/mock_server/methods/`
- Add missing fields to `UpdateBuilder` in `tests/mock_server/updates.py`
- Fix response formats in `tests/mock_server/responses.py`
- Update `ChatState` if needed

### 9. Write tests for all changes

For every fix applied, write a test in `tests/mock_server/tests/`:
- New method handler → test that it returns correct response format
- New UpdateBuilder field → test that built update contains the field
- Changed response format → test that response matches expected structure

```bash
pytest tests/mock_server/tests/ -x -v
```

### 10. Run full test suite

Verify mock_server changes don't break existing tests:

```bash
pytest tests/ -x -v
```

## Rules

1. Context7 FIRST for aiogram docs, web search as fallback
2. Only check methods actually USED in production — don't implement unused API methods
3. Every mock_server change MUST have a test
4. Run full test suite after changes — mock_server is test infrastructure, breaking it breaks everything
5. Show report FIRST, ask "Apply fixes?" before making changes
6. If aiogram version is outdated — flag it but don't upgrade (separate task)
