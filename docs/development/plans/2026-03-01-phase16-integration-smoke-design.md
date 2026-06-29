# Phase 16 — Integration + Smoke Tests: Design

## Problem
MVP code is complete (Phases 1–15), but:
1. `admin_upload` feature + `filters/roles.py` deleted in Phase 14 (replaced by `topic`), but orphaned tests remain — 4 tests fail at collection
2. Topic flow never tested through full wiring (`create_dp()`)
3. Access control (non-manager, non-owner, deactivated) not tested through assembled app
4. No cross-flow test proving topic + manager coexist in one Dispatcher
5. `architecture.md` outdated — doesn't reflect final project structure

## Solution
Four work blocks:

### Block 1: Delete orphaned tests + references
`admin_upload` replaced by `topic/handlers/upload.py`. `OwnerFilter` replaced by `TopicAccessMiddleware` + `ManagerAccessMiddleware`. Delete:
- `tests/features/test_admin_upload.py`
- `tests/features/admin_upload/` (entire dir)
- `tests/filters/test_roles.py`
- `admin_upload` references in `tests/features/test_discovery.py`
- `test_includes_admin_router` in `tests/test_main.py`

### Block 2: Full-wiring smoke tests
Expand `tests/test_integration_smoke.py` to test ALL features through `create_dp()`:
- Topic flow: owner clicks upload, sends CSV, gets result
- Manager access denied: unknown user sends /start → no dialog
- Manager deactivated: deactivated user → one-time reply
- /help command works
- ContentFilterMiddleware: manager sends junk → blocked

### Block 3: Cross-flow coexistence
One test proving both flows work in same Dispatcher with shared MockHolder:
- Owner uploads CSV via topic callback → import_service called
- Manager sends /start → batch_service called
- No routing conflicts between features

### Block 4: Architecture update
Update `.claude/rules/architecture.md` project structure to match actual codebase (no `admin_upload`, no `filters/`).

## What NOT to do
- No real DB tests (already covered in repos/)
- No new unit tests (sufficient coverage from Phases 1–15)
- No refactoring of existing code
- No new features
