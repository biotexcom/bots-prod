# Phase 63: Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Three cleanup fixes after Phase 62 — remove dead `source` field, fix unknown_call_result log spam, remove useless mismatch check.

**Architecture:** Minimal changes, no new files. Remove code + migration.

**Tech Stack:** Python 3.13, Supabase Postgres (migration), pytest

**Spec:** N/A (cleanup, not feature)

---

## Task 1: Remove `source` field

**Files:**
- Modify: `call_bot/models/contact.py` — remove `source: str | None = None`
- Modify: `call_bot/services/import_service.py` — remove `"source"` from `_VALID_COLUMNS`, remove `"source": 20` from `_STR_MAX_LEN`
- Modify: `tests/call_bot/services/test_import_service.py` — remove `test_source_too_long`, remove `"source"` from valid columns test
- Modify: `tests/call_bot/models/test_contact.py` — remove `source` from test data
- Modify: `tests/call_bot/models/test_contact_hypothesis.py` — remove `source` from strategy + test
- Modify: `tests/strategies.py` — remove `sources` strategy
- Create: `supabase/migrations/YYYYMMDD_drop_source.sql` — `ALTER TABLE call_bot.contacts DROP COLUMN IF EXISTS source;`
- Create: `db/migrations/call_bot/drop_source.sql` — documentation copy

- [ ] **Step 1: Remove `source` from Contact model**

In `call_bot/models/contact.py`, delete line:
```python
    source: str | None = None
```

- [ ] **Step 2: Remove `source` from import_service.py**

In `call_bot/services/import_service.py`:
- Remove `"source"` from `_VALID_COLUMNS` frozenset
- Remove `"source": 20` from `_STR_MAX_LEN` dict

- [ ] **Step 3: Fix tests**

In `tests/call_bot/services/test_import_service.py`:
- Remove `test_source_too_long` test
- Remove `"source"` from any valid columns parametrize

In `tests/call_bot/models/test_contact.py`:
- Remove `"source": None` and `source="manual"` from test data
- Remove assertion `contact.source == "manual"` and `contact.source is None`

In `tests/call_bot/models/test_contact_hypothesis.py`:
- Remove `source` param from strategy and test function

In `tests/strategies.py`:
- Remove `sources` strategy

- [ ] **Step 4: Write migration**

```bash
supabase migration new drop_source
```

SQL:
```sql
ALTER TABLE call_bot.contacts DROP COLUMN IF EXISTS source;
```

Copy to `db/migrations/call_bot/drop_source.sql`.

- [ ] **Step 5: Run tests**

Run: `pytest tests/ -x -q`

- [ ] **Step 6: Apply migration to test + prod**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
supabase link --project-ref fwpjgiqcytjurpjjhdzx
supabase db push --linked
```

- [ ] **Step 7: Commit**

```
feat(phase63): remove source field from Contact + CSV import + migration
```

---

## Task 2: Fix unknown_call_result log spam

**Files:**
- Modify: `call_bot/repositories/redis_call_state.py` line 32

- [ ] **Step 1: Change logger.error → logger.warning**

In `call_bot/repositories/redis_call_state.py:32`:

```python
# Before:
logger.error("unknown_call_result", raw_result=raw)

# After:
logger.warning("unknown_call_result", raw_result=raw)
```

Reason: `unknown_call_combo` in webhook already sends error to topic once. `_parse_call_result` is called on every card render — spams the same error repeatedly.

- [ ] **Step 2: Run tests**

Run: `pytest tests/call_bot/repositories/test_redis_call_state.py -x -v`

- [ ] **Step 3: Commit**

```
fix(phase63): unknown_call_result error → warning (stop log spam on every render)
```

---

## Task 3: Remove useless mismatch check

**Files:**
- Modify: `call_bot/services/disposition_service.py` — remove mismatch block (lines 55-67)
- Modify: `call_bot/services/protocols.py` — remove `unitalk_state`, `seconds_talk`, `cause` params from DispositionApplier
- Modify: `call_bot/features/trainee/handlers/disposition.py` — simplify apply_disposition call
- Modify: `tests/call_bot/services/test_disposition_service.py` — remove mismatch tests, update call signatures

- [ ] **Step 1: Remove mismatch block from DispositionService**

In `call_bot/services/disposition_service.py`, delete lines 55-67 (the mismatch detection block):

```python
        # 2. Mismatch detection
        is_answer_result = unitalk_state == "ANSWER"
        is_answer_disposition = disp in ANSWER_DISPOSITIONS
        if is_answer_result != is_answer_disposition:
            logger.error(
                "disposition_mismatch",
                contact_id=contact_id,
                telegram_id=telegram_id,
                unitalk_state=unitalk_state,
                unitalk_cause=cause,
                trainee_disposition=disposition,
                seconds_talk=seconds_talk,
            )
```

Also remove `ANSWER_DISPOSITIONS` from imports (only used by mismatch check). Keep `unitalk_state`, `seconds_talk`, `cause` params in the method — they're used by the `disposition_selected` info log.

Actually — check if `ANSWER_DISPOSITIONS` is used elsewhere in the file. It's used for `reset = disp in ANSWER_DISPOSITIONS` on line 80. So keep the import.

- [ ] **Step 2: Update tests**

In `tests/call_bot/services/test_disposition_service.py`:
- Remove `test_mismatch_logs_error`
- Remove `test_no_mismatch_for_matching_category`

- [ ] **Step 3: Run tests**

Run: `pytest tests/call_bot/services/test_disposition_service.py -x -v`
Run: `pytest tests/ -x -q`

- [ ] **Step 4: Commit**

```
refactor(phase63): remove useless category mismatch check — info log has all data for manual analysis
```

---

## Task 4: Post-implementation cycle

- [ ] **Step 1: /lint**
- [ ] **Step 2: /test** — full suite
- [ ] **Step 3: /commit** — final commit if needed
- [ ] **Step 4: /progress** — update PROGRESS.md
- [ ] **Step 5: Update rules** — `project-structure.md` (remove source from Contact description)
