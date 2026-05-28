# Phase S64 — Deploy preparation + module log tagging

## Goal
1. Clean dead code from CI/CD, config, dependencies (Part 1 — already done)
2. Add `module` tag to every structlog line: `obzvon` / `potential` / `assistant` (Part 2)
3. Deploy master → main (Part 3 — manual, checklist only)

Execution order: Part 1 (done) → Part 2 (implement) → commit → Part 3 (deploy).

---

## Part 1: Dead code cleanup (DONE — in git diff, not committed)

Changes already applied in the working tree (visible via `git diff`), awaiting commit.
**Do NOT redo these changes** — verify via `git diff` that they're present.

| What removed | From where |
|---|---|
| `GEMINI_API_KEY` | `.github/workflows/deploy.yml:122`, `libs/config.py:60-63`, `.env.example:25-26`, `.env.test:25-26`, `tests/libs/test_config.py:144-150`, `tests/potential/providers/test_other_service_provider.py:85`, `tests/potential/providers/test_providers.py:88` |
| `google-genai` dep | `pyproject.toml:21` + `uv lock` updated |
| `service_account.json` volume | `deployment/compose.yaml:130` |
| `CALL__SIP_LINE` | `.env.example:44` |
| `ANTHROPIC_API_KEY` | `.env.example:28-29` |

---

## Part 2: Module log tagging (TO DO)

### What
Add a structlog processor that reads logger name and sets `module` field on each log event.

### Mapping table
| Logger name starts with | `module` value |
|---|---|
| `call_bot` | `obzvon` |
| `potential` | `potential` |
| `qa` OR name contains `claude` | `assistant` |
| anything else | no `module` field |

### File: `libs/logging_config.py`

**BEFORE** (lines 46-53):
```python
    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
        foreign_pre_chain=shared_processors,
    )
```

**AFTER**:
```python
    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            _add_module,
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
        foreign_pre_chain=shared_processors,
    )
```

**New function** (add before `setup_logging`, after line 15):
```python
def _add_module(
    logger: object,
    method_name: str,
    event_dict: structlog.types.EventDict,
) -> structlog.types.EventDict:
    record = event_dict.get("_record")
    name: str = record.name if record and hasattr(record, "name") else ""
    if name.startswith("call_bot"):
        event_dict["module"] = "obzvon"
    elif name.startswith("potential"):
        event_dict["module"] = "potential"
    elif name.startswith("qa") or "claude" in name:
        event_dict["module"] = "assistant"
    return event_dict
```

No new imports needed — `structlog` already imported at line 7.

### Why `_add_module` goes in ProcessorFormatter.processors, NOT in shared_processors
`_record` (stdlib `LogRecord` with `.name`) only exists after `wrap_for_formatter` bridges structlog → stdlib. In `shared_processors` the `_record` field is absent — tested and confirmed.

### File: `tests/libs/test_logging_config.py`

Existing file (93 lines, 12 tests). Add 4 tests to the `TestSetupLogging` class:

```python
def test_add_module_obzvon(self) -> None:
    setup_logging(json_logs=False)
    event_dict = _add_module(None, "", {"_record": _fake_record("call_bot.features.trainee")})
    assert event_dict["module"] == "obzvon"

def test_add_module_potential(self) -> None:
    setup_logging(json_logs=False)
    event_dict = _add_module(None, "", {"_record": _fake_record("potential.services.card")})
    assert event_dict["module"] == "potential"

def test_add_module_assistant(self) -> None:
    setup_logging(json_logs=False)
    event_dict = _add_module(None, "", {"_record": _fake_record("libs.services.claude_process_manager")})
    assert event_dict["module"] == "assistant"

def test_add_module_no_tag_for_libs(self) -> None:
    setup_logging(json_logs=False)
    event_dict = _add_module(None, "", {"_record": _fake_record("libs.middleware.dispatcher")})
    assert "module" not in event_dict
```

Add import at top of test file:
```python
from libs.logging_config import _add_module
```

Add helper before the class:
```python
class _FakeRecord:
    def __init__(self, name: str) -> None:
        self.name = name

def _fake_record(name: str) -> _FakeRecord:
    return _FakeRecord(name)
```

### Output examples

**Dev (ConsoleRenderer):**
```
2026-05-28 16:00:00 [info] card_rendered  module=obzvon    user_id=123 contact_id=456
2026-05-28 16:00:01 [info] list_loaded    module=potential  user_id=123 count=12
2026-05-28 16:00:02 [info] claude_stream  module=assistant  user_id=123
2026-05-28 16:00:03 [info] request_started                  user_id=123
```

**Prod (JSON):**
```json
{"event": "card_rendered", "module": "obzvon", "user_id": 123, "contact_id": 456}
{"event": "list_loaded", "module": "potential", "user_id": 123, "count": 12}
{"event": "claude_stream", "module": "assistant", "user_id": 123}
{"event": "request_started", "user_id": 123}
```

---

## Part 3: Deploy checklist (manual steps after commit)

### Step 0. DB Backup
```bash
ssh bots-prod
cd /opt/bots-prod
docker compose exec postgres pg_dump -U bots bots > ~/backup_$(date +%Y%m%d_%H%M).sql
```

### Step 1. GitHub Secrets
CI/CD generates `.env` from GitHub Secrets (`.github/workflows/deploy.yml:114-132`).
`.env` on server is **overwritten on every deploy** — never edit manually.

**Hardcoded in deploy.yml (no secrets needed):**
- `QA_PROJECT_PATH=/app/qa-assistant`
- `POTENTIAL_NORMALIZER_PROJECT_PATH=/app/potential-normalizer`

**Required GitHub Secrets (verify all exist):**
| Secret | Purpose |
|---|---|
| `EC2_HOST` | SSH access |
| `EC2_USER` | SSH user |
| `EC2_SSH_KEY` | SSH key |
| `BOT_TOKEN` | Telegram bot |
| `POSTGRES_PASSWORD` | Postgres |
| `ERROR_TOPIC_GROUP_ID` | Error alerts |
| `ERROR_TOPIC_ID` | Error alerts |
| `UNITALK_API_URL` | Telephony API |
| `UNITALK_API_TOKEN` | Telephony API |
| `UNITALK_WEBHOOK_SECRET` | Telephony webhook auth |
| `DOMAIN` | SSL / webhook URL |
| `DUCKDNS_API_TOKEN` | DNS |
| `TELEGRAM_WEBHOOK_SECRET` | Webhook endpoint auth |

**Can delete from GitHub Secrets (dead — CI doesn't reference them):**
- `GEMINI_API_KEY`, `SUPABASE_*`, `SHEETS_*`, `AWS_TEXTRACT_*`, `VISA__*`, `CALL__TOPIC_*`, `CALL__SSE_SECRET`, `CALL__OWNER_TELEGRAM_ID`, `CALL__TRAINEE_TELEGRAM_ID`

### Step 2. Merge + push
```bash
git checkout main
git merge master
git push origin main
```
CI: build Docker image → push GHCR → deploy to EC2 → healthcheck.

### Step 3. Claude CLI authorization (ONE TIME)
```bash
ssh bots-prod
cd /opt/bots-prod
docker compose exec api claude auth login
```
Volume `claude-auth:/app/.claude` persists token across restarts.

### Step 4. Verify migrations
```bash
docker compose logs api | grep -i "migration\|applied"
```
Expected: `003_applied_migrations_namespace`, `004_rename_selection_namespace`, `005_archive_preserve_id`, `006_callback_recycle`, `potential/001_init`.

### Step 5. Verify functionality
- `/start` → obzvon works
- "Потенциальные" → list and card render
- `docker compose logs -f api` → no errors, `module` tags visible

### Dead code on production (harmless)
- `spreadsheet_id` column in `managers` table — remains (001_init.sql already applied, runner won't re-run)
- `anthropic` pip dependency — installed but not imported at runtime (drift test guards it)
