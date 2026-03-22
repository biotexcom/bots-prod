# Phase 49: Test Reorganization — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split flat `tests/` into `tests/call_bot/` and `tests/libs/` to mirror source structure, preparing for monorepo with visa_bot.

**Architecture:** Pure file-move refactoring via `git mv`. Shared infrastructure (`conftest.py`, `strategies.py`, `mock_server/`) stays at root. No test content changes — only locations, conftest splits, and one enum test file split. Since all `from tests.*` imports reference root-level modules that don't move, no import updates are needed.

**Tech Stack:** pytest, pytest-asyncio, pytest-xdist, git

---

## File Structure

### Stays at root (shared)

| File | Reason |
|------|--------|
| `tests/conftest.py` | Shared fixtures: env loading, stamina, supabase, cleanup, helpers |
| `tests/strategies.py` | Shared Hypothesis strategies (4 files import it) |
| `tests/mock_server/` | Shared test infra (15 files import it) |

### Moves to `tests/call_bot/`

| From | To | Tests |
|------|----|-------|
| `tests/features/test_discovery.py` | `tests/call_bot/features/` | `call_bot.features.auto_discover` |
| `tests/features/test_start.py` | `tests/call_bot/features/` | `/start` handler |
| `tests/features/trainee/` (4 files) | `tests/call_bot/features/trainee/` | trainee handlers + render |
| `tests/features/topic/` (full dir) | `tests/call_bot/features/topic/` | topic handlers |
| `tests/features/manager/test_templates.py` | `tests/call_bot/features/trainee/test_templates.py` | `call_bot.features.trainee.templates` |
| `tests/features/manager/test_templates_hypothesis.py` | `tests/call_bot/features/trainee/test_templates_hypothesis.py` | `call_bot.features.trainee.templates` |
| `tests/services/` (9 files) | `tests/call_bot/services/` | call_bot services |
| `tests/api/` (2 files) | `tests/call_bot/api/` | FastAPI webhook |
| `tests/common/test_active_pollers.py` | `tests/call_bot/common/` | `call_bot.common.active_pollers` |
| `tests/scenarios/` (2 files) | `tests/call_bot/scenarios/` | multi-step flows |
| `tests/repositories/test_contact_repo.py` | `tests/call_bot/repositories/` | contact repo (DB) |
| `tests/repositories/test_contact_repo_unit.py` | `tests/call_bot/repositories/` | contact repo (unit) |
| `tests/repositories/test_redis_session.py` | `tests/call_bot/repositories/` | Redis session |
| `tests/repositories/test_redis_call_state.py` | `tests/call_bot/repositories/` | Redis call state |
| `tests/models/test_contact.py` | `tests/call_bot/models/` | Contact model |
| `tests/models/test_contact_hypothesis.py` | `tests/call_bot/models/` | Contact property tests |
| `tests/models/test_unitalk_models.py` | `tests/call_bot/models/` | Unitalk models |
| `tests/models/test_call_state.py` | `tests/call_bot/models/` | ContactState dataclass |
| `tests/providers/test_providers.py` | `tests/call_bot/providers/` | call_bot provider discovery |
| `tests/providers/test_unitalk_provider.py` | `tests/call_bot/providers/` | unitalk provider |
| `tests/templates/test_bot_description.py` | `tests/call_bot/templates/` | bot description templates |
| `tests/templates/test_manager_templates.py` | `tests/call_bot/templates/` | trainee card templates |
| `tests/test_main.py` | `tests/call_bot/` | main.py bootstrap |
| `tests/test_constants.py` | `tests/call_bot/` | call_bot constants |
| `tests/test_errors_hypothesis.py` | `tests/call_bot/` | call_bot error hierarchy |
| `tests/test_db_smoke.py` | `tests/call_bot/` | DB connectivity (call_bot schema) |
| `tests/test_integration_smoke.py` | `tests/call_bot/` | full bot wiring smoke |

### Moves to `tests/libs/`

| From | To | Tests |
|------|----|-------|
| `tests/middleware/test_logging_context.py` | `tests/libs/middleware/` | LoggingContextMiddleware |
| `tests/middleware/test_content_filter.py` | `tests/libs/middleware/` | ContentFilterMiddleware (FSM rules) |
| `tests/middleware/test_error_handler.py` | `tests/libs/middleware/` | TelegramErrorMiddleware |
| `tests/middleware/test_lang.py` | `tests/libs/middleware/` | LangMiddleware |
| `tests/middleware/test_middleware_discovery.py` | `tests/libs/middleware/` | `get_global_middleware()` |
| `tests/features/manager/test_access_middleware.py` | `tests/libs/middleware/test_manager_access.py` | ManagerAccessMiddleware |
| `tests/features/manager/test_content_filter.py` | `tests/libs/middleware/test_content_filter_block_all.py` | ContentFilterMiddleware (block-all) |
| `tests/ocr/` (5 files) | `tests/libs/ocr/` | OCR pipeline |
| `tests/models/test_manager.py` | `tests/libs/models/` | Manager model |
| `tests/models/test_manager_hypothesis.py` | `tests/libs/models/` | Manager property tests |
| `tests/models/test_protocols.py` | `tests/libs/models/` | libs repo protocols |
| `tests/repositories/test_manager_repo.py` | `tests/libs/repositories/` | manager repo (DB) |
| `tests/providers/test_infra_provider.py` | `tests/libs/providers/` | InfraProvider |
| `tests/providers/test_manager_provider.py` | `tests/libs/providers/` | ManagerProvider |
| `tests/test_config.py` | `tests/libs/` | libs.config |
| `tests/test_i18n.py` | `tests/libs/` | libs.i18n |

### Special: split `tests/models/test_enums.py`

File contains both `libs.models.enums.ManagerRole` and `call_bot.models.enums.*` tests. Split into:
- `tests/libs/models/test_enums.py` — `TestManagerRole` class
- `tests/call_bot/models/test_enums.py` — `TestCallResult`, `TestBloodType`, `TestCity`, `TestCesareanCount`

### Delete

| File | Reason |
|------|--------|
| `tests/features/test_call_result.py` | Empty stub (single docstring) |
| `tests/states/` | Empty dir (only `__init__.py`) |
| `tests/app/` | Empty dir (only `__pycache__`) |

---

### Task 1: Create directory structure

**Files:**
- Create: `tests/call_bot/features/__init__.py`
- Create: `tests/call_bot/features/trainee/__init__.py` (handled by git mv)
- Create: `tests/call_bot/features/topic/__init__.py` (handled by git mv)
- Create: `tests/call_bot/services/__init__.py` (handled by git mv)
- Create: `tests/call_bot/api/__init__.py` (handled by git mv)
- Create: `tests/call_bot/common/__init__.py`
- Create: `tests/call_bot/scenarios/__init__.py` (handled by git mv)
- Create: `tests/call_bot/repositories/__init__.py`
- Create: `tests/call_bot/models/__init__.py`
- Create: `tests/call_bot/providers/__init__.py`
- Create: `tests/call_bot/templates/__init__.py`
- Create: `tests/libs/middleware/__init__.py`
- Create: `tests/libs/repositories/__init__.py`

- [ ] **Step 1: Create directories that won't be auto-created by git mv**

Some directories are created implicitly when `git mv` moves entire subdirectories. Others need manual creation because only individual files are moved into them.

```bash
mkdir -p tests/call_bot/{common,repositories,models,providers,templates}
mkdir -p tests/libs/{middleware,repositories}

# __init__.py for new leaf dirs (dirs not created by git mv of whole subdirectory)
touch tests/call_bot/common/__init__.py
touch tests/call_bot/repositories/__init__.py
touch tests/call_bot/models/__init__.py
touch tests/call_bot/providers/__init__.py
touch tests/call_bot/templates/__init__.py
touch tests/libs/middleware/__init__.py
touch tests/libs/repositories/__init__.py
```

Note: `tests/call_bot/__init__.py` and `tests/libs/__init__.py` already exist.

- [ ] **Step 2: Verify**

```bash
find tests/call_bot tests/libs -name "__init__.py" | sort
```

Expected: all new `__init__.py` files exist.

- [ ] **Step 3: Commit**

```bash
git add tests/call_bot/ tests/libs/
git commit -m "chore: create test directory structure for call_bot/ + libs/ split"
```

---

### Task 2: Move libs tests

**Files:** 17 test files → `tests/libs/`

- [ ] **Step 1: Move middleware tests**

```bash
# Existing middleware dir → libs/middleware
git mv tests/middleware/test_logging_context.py tests/libs/middleware/
git mv tests/middleware/test_content_filter.py tests/libs/middleware/
git mv tests/middleware/test_error_handler.py tests/libs/middleware/
git mv tests/middleware/test_lang.py tests/libs/middleware/
git mv tests/middleware/test_middleware_discovery.py tests/libs/middleware/

# features/manager middleware tests → libs/middleware (renamed for clarity)
git mv tests/features/manager/test_access_middleware.py tests/libs/middleware/test_manager_access.py
git mv tests/features/manager/test_content_filter.py tests/libs/middleware/test_content_filter_block_all.py
```

- [ ] **Step 2: Move model tests**

```bash
git mv tests/models/test_manager.py tests/libs/models/
git mv tests/models/test_manager_hypothesis.py tests/libs/models/
git mv tests/models/test_protocols.py tests/libs/models/
```

- [ ] **Step 3: Move repository + provider tests**

```bash
git mv tests/repositories/test_manager_repo.py tests/libs/repositories/
git mv tests/providers/test_infra_provider.py tests/libs/providers/
git mv tests/providers/test_manager_provider.py tests/libs/providers/
```

- [ ] **Step 4: Move OCR tests**

```bash
git mv tests/ocr/test_ocr_models.py tests/libs/ocr/
git mv tests/ocr/test_textract_service.py tests/libs/ocr/
git mv tests/ocr/test_ocr_models_hypothesis.py tests/libs/ocr/
git mv tests/ocr/test_ocr_pipeline.py tests/libs/ocr/
git mv tests/ocr/test_gemini_service.py tests/libs/ocr/
```

- [ ] **Step 5: Move root-level libs tests**

```bash
git mv tests/test_config.py tests/libs/
git mv tests/test_i18n.py tests/libs/
```

- [ ] **Step 6: Run libs tests**

Run: `pytest tests/libs/ -q`
Expected: all pass (same count as before move)

- [ ] **Step 7: Commit**

```bash
git commit -m "refactor: move libs tests to tests/libs/"
```

---

### Task 3: Move call_bot tests

**Files:** ~30 test files → `tests/call_bot/`

- [ ] **Step 1: Move feature tests (entire subdirs)**

```bash
# Trainee + topic — move entire directories
git mv tests/features/trainee/* tests/call_bot/features/trainee/
git mv tests/features/topic/* tests/call_bot/features/topic/

# Manager template tests → trainee (they test call_bot.features.trainee.templates)
git mv tests/features/manager/test_templates.py tests/call_bot/features/trainee/test_templates.py
git mv tests/features/manager/test_templates_hypothesis.py tests/call_bot/features/trainee/test_templates_hypothesis.py

# Root feature tests
git mv tests/features/test_discovery.py tests/call_bot/features/
git mv tests/features/test_start.py tests/call_bot/features/
```

- [ ] **Step 2: Move services, api, scenarios (entire dirs)**

```bash
git mv tests/services/* tests/call_bot/services/
git mv tests/api/* tests/call_bot/api/
git mv tests/scenarios/* tests/call_bot/scenarios/
```

- [ ] **Step 3: Move individual call_bot test files**

```bash
# Repositories
git mv tests/repositories/test_contact_repo.py tests/call_bot/repositories/
git mv tests/repositories/test_contact_repo_unit.py tests/call_bot/repositories/
git mv tests/repositories/test_redis_session.py tests/call_bot/repositories/
git mv tests/repositories/test_redis_call_state.py tests/call_bot/repositories/

# Models
git mv tests/models/test_contact.py tests/call_bot/models/
git mv tests/models/test_contact_hypothesis.py tests/call_bot/models/
git mv tests/models/test_unitalk_models.py tests/call_bot/models/
git mv tests/models/test_call_state.py tests/call_bot/models/

# Providers
git mv tests/providers/test_providers.py tests/call_bot/providers/
git mv tests/providers/test_unitalk_provider.py tests/call_bot/providers/

# Templates
git mv tests/templates/test_bot_description.py tests/call_bot/templates/
git mv tests/templates/test_manager_templates.py tests/call_bot/templates/

# Common
git mv tests/common/test_active_pollers.py tests/call_bot/common/
```

- [ ] **Step 4: Move root-level call_bot tests**

```bash
git mv tests/test_main.py tests/call_bot/
git mv tests/test_constants.py tests/call_bot/
git mv tests/test_errors_hypothesis.py tests/call_bot/
git mv tests/test_db_smoke.py tests/call_bot/
git mv tests/test_integration_smoke.py tests/call_bot/
```

- [ ] **Step 5: Run call_bot tests**

Run: `pytest tests/call_bot/ -q --ignore=tests/call_bot/providers/test_providers.py`
Expected: all pass

- [ ] **Step 6: Commit**

```bash
git commit -m "refactor: move call_bot tests to tests/call_bot/"
```

---

### Task 4: Split test_enums.py + create conftest files

**Files:**
- Split: `tests/models/test_enums.py` → two files
- Create: `tests/call_bot/repositories/conftest.py`
- Create: `tests/libs/repositories/conftest.py`
- Move: `tests/repositories/conftest.py` content → split to new locations

- [ ] **Step 1: Create call_bot enums test**

Write `tests/call_bot/models/test_enums.py`:

```python
"""Tests for call_bot StrEnum models."""

import pytest

from call_bot.models.enums import BloodType, CallResult, CesareanCount, City


class TestCallResult:
    def test_values(self) -> None:
        assert CallResult.ANSWER.value == "ANSWER"
        assert CallResult.NOANSWER.value == "NOANSWER"
        assert CallResult.BUSY.value == "BUSY"
        assert CallResult.FAIL.value == "FAIL"

    def test_is_str(self) -> None:
        assert isinstance(CallResult.ANSWER, str)

    def test_from_string(self) -> None:
        assert CallResult("ANSWER") is CallResult.ANSWER

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            CallResult("invalid")

    def test_has_exactly_four_members(self) -> None:
        assert len(CallResult) == 4


class TestBloodType:
    def test_all_values(self) -> None:
        values = set(BloodType)
        assert values == {
            "I+",
            "I-",
            "II+",
            "II-",
            "III+",
            "III-",
            "IV+",
            "IV-",
            "bilmayman",
        }

    def test_membership(self) -> None:
        assert "I+" in set(BloodType)
        assert "V+" not in set(BloodType)


class TestCity:
    def test_count(self) -> None:
        assert len(City) == 14

    def test_tashkent(self) -> None:
        assert City.TASHKENT.value == "Toshkent"

    def test_karakalpakstan(self) -> None:
        assert City.KARAKALPAKSTAN.value == "Qoraqalpog'iston"


class TestCesareanCount:
    def test_all_values(self) -> None:
        values = set(CesareanCount)
        assert values == {"0", "1", "2", "ko'proq"}
```

- [ ] **Step 2: Create libs enums test**

Write `tests/libs/models/test_enums.py`:

```python
"""Tests for libs StrEnum models."""

import pytest

from libs.models.enums import ManagerRole


class TestManagerRole:
    def test_values(self) -> None:
        assert ManagerRole.OWNER.value == "owner"
        assert ManagerRole.MANAGER.value == "manager"
        assert ManagerRole.TRAINEE.value == "trainee"
        assert ManagerRole.ACCOUNTANT.value == "accountant"

    def test_is_str(self) -> None:
        assert isinstance(ManagerRole.OWNER, str)

    def test_from_string(self) -> None:
        assert ManagerRole("manager") is ManagerRole.MANAGER

    def test_invalid_raises(self) -> None:
        with pytest.raises(ValueError, match="invalid"):
            ManagerRole("invalid")

    def test_has_exactly_four_members(self) -> None:
        assert len(ManagerRole) == 4
```

- [ ] **Step 3: Delete original enums test**

```bash
git rm tests/models/test_enums.py
```

- [ ] **Step 4: Create call_bot repositories conftest**

Move the contact repo fixture from old `tests/repositories/conftest.py`.

Write `tests/call_bot/repositories/conftest.py`:

```python
"""call_bot repository test fixtures — uses real test Supabase."""

import pytest
import pytest_asyncio

from call_bot.repositories.contact_repo import ContactRepository
from supabase import AsyncClient

# All DB tests run in one xdist worker to avoid parallel cleanup conflicts
pytestmark = pytest.mark.xdist_group("db")


@pytest_asyncio.fixture
async def repo(supabase: AsyncClient) -> ContactRepository:
    """Contact repository backed by test Supabase."""
    return ContactRepository(supabase)


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_db: None) -> None:
    """Auto-apply cleanup_db to all repo tests."""
```

- [ ] **Step 5: Create libs repositories conftest**

Write `tests/libs/repositories/conftest.py`:

```python
"""libs repository test fixtures — uses real test Supabase."""

import pytest

# All DB tests run in one xdist worker to avoid parallel cleanup conflicts
pytestmark = pytest.mark.xdist_group("db")


@pytest.fixture(autouse=True)
def _with_clean_db(cleanup_db: None) -> None:
    """Auto-apply cleanup_db to all repo tests."""
```

- [ ] **Step 6: Delete old repositories conftest**

```bash
git rm tests/repositories/conftest.py
```

- [ ] **Step 7: Run split tests**

```bash
pytest tests/libs/models/test_enums.py tests/call_bot/models/test_enums.py -v
pytest tests/call_bot/repositories/ tests/libs/repositories/ -q
```

Expected: all pass, same test count as before

- [ ] **Step 8: Commit**

```bash
git commit -m "refactor: split test_enums.py + conftest files for call_bot/libs repos"
```

---

### Task 5: Clean up empty directories + verify

**Files:**
- Delete: empty dirs, stubs, leftover `__init__.py`

- [ ] **Step 1: Delete empty stub files**

```bash
git rm tests/features/test_call_result.py
```

- [ ] **Step 2: Remove old __init__.py and empty directories**

After all moves, these directories should be empty (only `__init__.py` / `__pycache__` left):

```bash
# Remove leftover __init__.py files from emptied dirs
git rm tests/middleware/__init__.py
git rm tests/models/__init__.py
git rm tests/repositories/__init__.py
git rm tests/providers/__init__.py
git rm tests/services/__init__.py
git rm tests/features/__init__.py
git rm tests/features/manager/__init__.py
git rm tests/features/trainee/__init__.py
git rm tests/features/topic/__init__.py
git rm tests/api/__init__.py
git rm tests/common/__init__.py
git rm tests/scenarios/__init__.py
git rm tests/templates/__init__.py
git rm tests/ocr/__init__.py
git rm tests/states/__init__.py
git rm tests/services/conftest.py
```

Remove `__pycache__` dirs (not tracked by git, clean manually):

```bash
find tests/ -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
```

Remove empty directories (git doesn't track empty dirs, but verify):

```bash
find tests/ -maxdepth 3 -type d -empty -delete 2>/dev/null || true
```

- [ ] **Step 3: Verify final structure**

```bash
find tests/ -name "*.py" -not -path "*__pycache__*" | sort
```

Expected structure:
```
tests/
├── conftest.py              # shared
├── strategies.py            # shared
├── mock_server/             # shared (unchanged)
├── call_bot/
│   ├── __init__.py
│   ├── test_main.py
│   ├── test_constants.py
│   ├── test_errors_hypothesis.py
│   ├── test_db_smoke.py
│   ├── test_integration_smoke.py
│   ├── test_dev_hooks.py
│   ├── api/
│   ├── common/
│   ├── features/
│   │   ├── trainee/
│   │   └── topic/
│   ├── models/
│   ├── providers/
│   ├── repositories/
│   ├── scenarios/
│   ├── services/
│   └── templates/
└── libs/
    ├── __init__.py
    ├── test_config.py
    ├── test_i18n.py
    ├── test_logging_config.py
    ├── test_errors.py
    ├── common/
    ├── middleware/
    ├── models/
    ├── ocr/
    ├── providers/
    └── repositories/
```

- [ ] **Step 4: Run full test suite**

```bash
pytest tests/ --ignore=tests/call_bot/providers/test_providers.py -q
```

Expected: all pass, same total count as before reorganization. If any fail, check:
1. Missing `pytestmark = pytest.mark.xdist_group("db")` on moved DB test modules
2. conftest fixture not found (check pytest auto-discovery path)
3. Leftover imports referencing old paths

- [ ] **Step 5: Commit**

```bash
git commit -m "chore: clean up empty dirs after test reorganization"
```

---

### Task 6: Update rules + progress

**Files:**
- Modify: `.claude/rules/project-structure.md`
- Modify: `.claude/rules/testing.md`
- Modify: `.claude/rules/development-plan.md`
- Modify: `PROGRESS.md`

- [ ] **Step 1: Update project-structure.md**

Add test structure section:
```
tests/
  conftest.py                    # shared: env, stamina, supabase, cleanup, helpers
  strategies.py                  # shared: Hypothesis strategies
  mock_server/                   # shared: FakeTelegramServer + UpdateBuilder + ChatState
  call_bot/
    features/trainee/            # trainee handler + render + template tests
    features/topic/              # topic handler + template tests
    services/                    # call_bot service tests
    repositories/                # contact repo (DB) + Redis session/call_state
    api/                         # FastAPI webhook tests
    models/                      # Contact, ContactState, enums, unitalk models
    providers/                   # call_bot provider tests
    templates/                   # bot_description, card templates
    scenarios/                   # multi-step flow E2E tests
    common/                      # active_pollers
  libs/
    middleware/                   # all middleware tests (error, logging, lang, content_filter, manager_access)
    models/                      # Manager model, enums, protocols
    repositories/                # manager repo (DB)
    providers/                   # InfraProvider, ManagerProvider
    ocr/                         # OCR pipeline tests
    common/                      # schedule_delete, message_tracker
```

- [ ] **Step 2: Update testing.md**

Add rule about test directory mirroring:
```
## Test Structure
- `tests/call_bot/` — tests for `call_bot/` source code
- `tests/libs/` — tests for `libs/` source code
- `tests/conftest.py` + `tests/strategies.py` + `tests/mock_server/` — shared infrastructure at root
- New test files go in the matching domain directory
```

- [ ] **Step 3: Update development-plan.md**

Phase 49 done, advance current phase.

- [ ] **Step 4: Update PROGRESS.md**

- [ ] **Step 5: Commit**

```bash
git commit -m "docs: update rules + progress for Phase 49 test reorganization"
```

---

## Pre-mortem: What Could Go Wrong

| Risk | Mitigation |
|------|------------|
| conftest fixture not found after move | pytest auto-discovers conftest by walking up from test file → root conftest stays, so all shared fixtures propagate |
| `pytestmark = xdist_group("db")` missing on moved DB tests | Old `repositories/conftest.py` had module-level marker → new `call_bot/repositories/conftest.py` and `libs/repositories/conftest.py` have it too |
| `from tests.conftest import create_test_contact` breaks | Root `tests/conftest.py` doesn't move → import path unchanged |
| `from tests.strategies import ...` breaks | Root `tests/strategies.py` doesn't move → import path unchanged |
| `from tests.mock_server...` breaks | `tests/mock_server/` doesn't move → import path unchanged |
| `_with_clean_db` autouse fixture lost in conftest split | Both new repo conftest files include the autouse fixture that delegates to root `cleanup_db` |
| Git history lost for moved files | `git mv` preserves history with `git log --follow` |
| `tests/features/topic/handlers/` and `tests/features/topic/services/` subdirs missed | `git mv tests/features/topic/* ...` handles all contents recursively |

## Post-work

Minimal cycle: `/lint` → `/test` → `/commit`

## Rules to Update (Phase ↔ Rules sync)

| File | What changes |
|------|-------------|
| `.claude/rules/project-structure.md` | Add test directory structure section |
| `.claude/rules/testing.md` | Add test directory mirroring rule |
| `.claude/rules/development-plan.md` | Phase 49 done |
