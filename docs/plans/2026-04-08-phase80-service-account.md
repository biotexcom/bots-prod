# Phase 80: Google Sheets — Service Account Migration

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace OAuth2 authentication (`gspread.oauth()`) with service account (`gspread.service_account()`) to eliminate 7-day token expiry.

**Architecture:** Single constructor parameter change in `GoogleSheetsClient` (two paths → one path), propagated through config, DI provider, Docker volumes, and CI/CD. No new modules, no business logic changes.

**Tech Stack:** gspread, Pydantic-settings, Dishka DI, Docker Compose, GitHub Actions

---

## File Map

| Action | File | What changes |
|--------|------|-------------|
| Modify | `libs/google_sheets/client.py` | `gspread.oauth(cred, auth)` → `gspread.service_account(filename)`. Constructor: two params → one |
| Modify | `libs/config.py` | Remove `google_oauth_credentials_path` + `google_authorized_user_path`, add `google_service_account_path`. Add to prod validator |
| Modify | `libs/providers/google_sheets.py` | Pass `settings.google_service_account_path` (one arg instead of two) |
| Modify | `deployment/call-bot/compose.yaml` | Replace two volume mounts with one `service_account.json` mount |
| Modify | `.github/workflows/deploy.yml` | Replace two secrets/files with one `GOOGLE_SERVICE_ACCOUNT_JSON`. Add old file cleanup |
| Modify | `.env.example` | Update Google Sheets section |
| Modify | `.dockerignore` | Add credential JSON patterns (defense-in-depth) |
| Modify | `.gitignore` | Add `**/gen-lang-client*.json` pattern |
| Modify | `tests/libs/google_sheets/test_client.py` | Patch `gspread.service_account` instead of `gspread.oauth`, add constructor wiring assertion |
| Modify | `docs/call/trainee/sheets-sync.md` | Update OAuth path reference to service account |

---

### Task 1: Update GoogleSheetsClient constructor and tests

**Files:**
- Modify: `libs/google_sheets/client.py:25-41`
- Modify: `tests/libs/google_sheets/test_client.py:11-19`

- [ ] **Step 1: Update test fixture and add constructor wiring test**

In `tests/libs/google_sheets/test_client.py`, change the `client` fixture and add a constructor test:

```python
@pytest.fixture
def client(mock_gc: MagicMock) -> GoogleSheetsClient:
    with patch("libs.google_sheets.client.gspread") as mock_gspread:
        mock_gspread.service_account.return_value = mock_gc
        return GoogleSheetsClient("/fake/service_account.json")


class TestGoogleSheetsClient:
    def test_constructor_calls_service_account(self) -> None:
        with patch("libs.google_sheets.client.gspread") as mock_gspread:
            mock_gspread.service_account.return_value = MagicMock()
            GoogleSheetsClient("/path/to/key.json")
            mock_gspread.service_account.assert_called_once_with(
                filename="/path/to/key.json",
            )

    async def test_create_spreadsheet(
    ...
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/libs/google_sheets/test_client.py -v`
Expected: FAIL — `GoogleSheetsClient` still takes two args

- [ ] **Step 3: Update GoogleSheetsClient constructor**

In `libs/google_sheets/client.py`, replace the constructor:

```python
def __init__(self, service_account_path: str) -> None:
    self._gc = gspread.service_account(filename=service_account_path)
    self._spreadsheets: dict[str, gspread.Spreadsheet] = {}
    logger.info("google_sheets_client_initialized")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/libs/google_sheets/test_client.py -v`
Expected: all 17 tests PASS (16 existing + 1 new constructor test)

- [ ] **Step 5: Commit**

```bash
git add libs/google_sheets/client.py tests/libs/google_sheets/test_client.py
git commit -m "refactor: GoogleSheetsClient — gspread.oauth → gspread.service_account"
```

---

### Task 2: Update Settings and DI provider

**Files:**
- Modify: `libs/config.py:77-79, 99-114`
- Modify: `libs/providers/google_sheets.py:13-18`

- [ ] **Step 1: Update Settings in config.py**

In `libs/config.py`, replace lines 77-79:

```python
# Google Sheets (Service Account) — shared by all bots
google_service_account_path: str = ""
sheets_manager_email: str = ""
sheets_folder_id: str = ""
```

Remove: `google_oauth_credentials_path`, `google_authorized_user_path`.

- [ ] **Step 2: Add `google_service_account_path` to prod validator**

In `libs/config.py`, add to the `_check_prod_required` validator's `required` dict:

```python
required = {
    "redis_url": self.redis_url,
    "domain": self.domain,
    "telegram_webhook_secret": self.telegram_webhook_secret,
    "call.unitalk_api_token": self.call.unitalk_api_token,
    "call.unitalk_webhook_secret": self.call.unitalk_webhook_secret,
    "google_service_account_path": self.google_service_account_path,
}
```

This ensures a clear error at startup instead of a cryptic `FileNotFoundError` from gspread if the path is missing.

- [ ] **Step 3: Update GoogleSheetsProvider**

In `libs/providers/google_sheets.py`, change the provider method:

```python
@provide(scope=Scope.APP)
def google_sheets_client(self, settings: Settings) -> Iterator[GoogleSheetsClient]:
    """Create GoogleSheetsClient. Yield for APP scope convention."""
    yield GoogleSheetsClient(settings.google_service_account_path)
```

- [ ] **Step 4: Fix any tests that construct Settings with old fields**

Run: `grep -rn "google_oauth_credentials_path\|google_authorized_user_path" tests/`

For each match, replace:
- `google_oauth_credentials_path="..."` → `google_service_account_path="..."`
- Remove `google_authorized_user_path="..."`

- [ ] **Step 5: Run full call_bot test suite**

Run: `pytest tests/call_bot/ tests/libs/ -v`
Expected: all tests PASS

- [ ] **Step 6: Commit**

```bash
git add libs/config.py libs/providers/google_sheets.py
git add -u tests/  # any test fixes
git commit -m "refactor: Settings + Provider — two OAuth paths → one service account path"
```

---

### Task 3: Update Docker Compose and CI/CD

**Files:**
- Modify: `deployment/call-bot/compose.yaml:130-131`
- Modify: `.github/workflows/deploy.yml`
- Modify: `.env.example:29-33`
- Modify: `.dockerignore`
- Modify: `.gitignore`

- [ ] **Step 1: Update compose.yaml volume mounts**

In `deployment/call-bot/compose.yaml`, replace the api service volumes:

```yaml
    volumes:
      - ./service_account.json:/app/service_account.json:ro
```

Remove: `oauth_credentials.json` and `authorized_user.json` mounts.

- [ ] **Step 2: Update deploy.yml — secrets header comment**

In `.github/workflows/deploy.yml`, replace lines 20-21:

```yaml
#   GOOGLE_SERVICE_ACCOUNT_JSON       — Google Sheets service account key JSON
```

Remove: `GOOGLE_OAUTH_CREDENTIALS_JSON` and `GOOGLE_AUTHORIZED_USER_JSON` lines.

- [ ] **Step 3: Update deploy.yml — .env generation**

In the `Generate .env` block, replace lines 130-131:

```yaml
            GOOGLE_SERVICE_ACCOUNT_PATH=/app/service_account.json
```

Remove: `GOOGLE_OAUTH_CREDENTIALS_PATH` and `GOOGLE_AUTHORIZED_USER_PATH` lines.

- [ ] **Step 4: Update deploy.yml — write JSON file + cleanup old files**

Replace the two `cat > oauth_credentials.json` / `cat > authorized_user.json` blocks with:

```yaml
            # Write Google Sheets service account key
            cat > service_account.json << 'SAEOF'
            ${{ secrets.GOOGLE_SERVICE_ACCOUNT_JSON }}
            SAEOF

            # Remove old OAuth credential files (one-time cleanup)
            rm -f oauth_credentials.json authorized_user.json
```

Remove: the `oauth_credentials.json` and `authorized_user.json` write blocks.

- [ ] **Step 5: Update .env.example**

Replace the Google Sheets section:

```
# Google Sheets (Service Account)
# GOOGLE_SERVICE_ACCOUNT_PATH=/path/to/service_account.json
# SHEETS_MANAGER_EMAIL=manager@gmail.com
# SHEETS_FOLDER_ID=your-google-drive-folder-id
```

- [ ] **Step 6: Add credential files to .dockerignore**

In `.dockerignore`, add after the `# Environment & secrets` section:

```
**/service_account.json
**/oauth_credentials.json
**/authorized_user.json
**/gen-lang-client*.json
```

Defense-in-depth: prevents credential JSON files in `libs/google_sheets/` from leaking into Docker build context via `COPY . .`.

- [ ] **Step 7: Add GCP key pattern to .gitignore**

In `.gitignore`, add after the existing `**/*-service-account*.json` line:

```
**/gen-lang-client*.json
```

Covers the original GCP key filename pattern (`gen-lang-client-0292811484-dc845029a7de.json`) which is currently untracked and unprotected.

- [ ] **Step 8: Commit**

```bash
git add deployment/call-bot/compose.yaml .github/workflows/deploy.yml .env.example .dockerignore .gitignore
git commit -m "deploy: service account — compose volume, deploy.yml secrets, .dockerignore, .gitignore"
```

---

### Task 4: Update rules and documentation

**Files:**
- Modify: `.claude/rules/development-plan.md` — mark Phase 80 completed
- Modify: `.claude/rules/dependency-injection.md` — update GoogleSheetsProvider description if needed
- Modify: `.claude/rules/project-structure.md` — update google_sheets description
- Modify: `docs/call/trainee/sheets-sync.md` — update OAuth path reference

- [ ] **Step 1: Update project-structure.md**

In `.claude/rules/project-structure.md`, update the `google_sheets/` description:

```
  google_sheets/                   # Google Sheets integration
    __init__.py                    # Re-export GoogleSheetsClient
    client.py                      # GoogleSheetsClient — gspread service_account + asyncio.to_thread, stamina retry. APP scope
    call_report.py                 # build_row(), build_potential_row(), headers(), potential_headers(), RESULTS_SHEET_TITLE, POTENTIAL_SHEET_TITLE
```

- [ ] **Step 2: Update dependency-injection.md if needed**

Check if `dependency-injection.md` mentions OAuth paths — if so, update to service account.

- [ ] **Step 3: Update sheets-sync.md spec**

In `docs/call/trainee/sheets-sync.md`, replace line 117:
- `GOOGLE_OAUTH_CREDENTIALS_PATH — путь к OAuth credentials JSON` → `GOOGLE_SERVICE_ACCOUNT_PATH — путь к Service Account JSON ключу`

Per development-plan.md rule 1.1: specs must match implementation after every phase.

- [ ] **Step 4: Mark Phase 80 completed in development-plan.md**

Add `✅` marker and commit hash to Phase 80 header.

- [ ] **Step 5: Commit**

```bash
git add .claude/rules/ docs/call/trainee/sheets-sync.md
git commit -m "docs: Phase 80 — update rules and specs for service account migration"
```

---

## Pre-deploy checklist (MUST complete BEFORE merging to main)

Order matters — complete top-to-bottom:

1. **Rename key file:** `mv libs/google_sheets/gen-lang-client-0292811484-dc845029a7de.json libs/google_sheets/service_account.json`
2. **Update `.env`:** replace `GOOGLE_OAUTH_CREDENTIALS_PATH` + `GOOGLE_AUTHORIZED_USER_PATH` with `GOOGLE_SERVICE_ACCOUNT_PATH=<absolute-path>/libs/google_sheets/service_account.json`
3. **Update `.env.test`:** same change
4. **Delete old files:** `rm libs/google_sheets/oauth_credentials.json libs/google_sheets/authorized_user.json`
5. **GitHub secrets:**
   - `gh secret set GOOGLE_SERVICE_ACCOUNT_JSON < libs/google_sheets/service_account.json`
   - `gh secret delete GOOGLE_OAUTH_CREDENTIALS_JSON`
   - `gh secret delete GOOGLE_AUTHORIZED_USER_JSON`
   - Verify: `gh secret list | grep GOOGLE` — should show only `GOOGLE_SERVICE_ACCOUNT_JSON`
6. **Share Drive folder:** share the Google Drive folder (from `SHEETS_FOLDER_ID`) with `call-bot-sheets@gen-lang-client-0292811484.iam.gserviceaccount.com` (Editor). Without this, NEW spreadsheet creation for new trainees fails with 403
7. **Share existing spreadsheets:** share 5 existing trainee spreadsheets with `call-bot-sheets@gen-lang-client-0292811484.iam.gserviceaccount.com` (Editor). Without this, appending rows to existing sheets fails silently (logged, data lost)
8. **Only AFTER steps 5-7 are done:** merge to `main` and deploy
