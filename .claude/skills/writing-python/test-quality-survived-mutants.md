# Analyzing a survived mutant

## Contents

- [Step 1: Find survived mutants](#step-1-find-survived-mutants)
- [Step 2: Inspect mutant 42](#step-2-inspect-mutant-42)
- [Step 3: Write the missing test](#step-3-write-the-missing-test)
- [Step 4: Re-run, verify mutant 42 is killed](#step-4-re-run-verify-mutant-42-is-killed)
- [Step 5: Inspect mutant 57 (`>` → `>=`)](#step-5-inspect-mutant-57)

## 5. Analyzing a Survived Mutant

### Step 1: Find survived mutants

```bash
$ mutmut browse
<survived>
  42: src/services/contact_service.py:15 — replaced == with !=
  57: src/services/contact_service.py:32 — replaced > with >=
```

### Step 2: Inspect mutant 42

```bash
$ mutmut browse   # select mutant 42 in the TUI to view its diff
```

```diff
--- src/services/contact_service.py
+++ src/services/contact_service.py (mutant 42)
@@ -15,7 +15,7 @@
     async def assign_manager(self, contact_id: int, manager_id: int):
         contact = await self.repo.get_by_id(contact_id)
-        if contact.status == "blocked":
+        if contact.status != "blocked":
             raise ValidationError("Cannot assign blocked contact")
```

**Diagnosis:** No test exercises the case where `status == "blocked"` leads to rejection. The `!=` mutation inverts the guard, but tests never pass a blocked contact.

### Step 3: Write the missing test

```python
@pytest.mark.asyncio
async def test_assign_manager_rejects_blocked_contact(
    contact_service, mock_repo,
):
    mock_repo.get_by_id.return_value = Contact(
        id=1, name="Test", phone="+71234567890",
        status="blocked", manager_id=None,
    )

    with pytest.raises(ValidationError, match="blocked"):
        await contact_service.assign_manager(contact_id=1, manager_id=5)


@pytest.mark.asyncio
async def test_assign_manager_accepts_active_contact(
    contact_service, mock_repo,
):
    mock_repo.get_by_id.return_value = Contact(
        id=1, name="Test", phone="+71234567890",
        status="active", manager_id=None,
    )
    mock_repo.update.return_value = Contact(
        id=1, name="Test", phone="+71234567890",
        status="active", manager_id=5,
    )

    result = await contact_service.assign_manager(contact_id=1, manager_id=5)

    assert result.manager_id == 5
```

### Step 4: Re-run, verify mutant 42 is killed

```bash
$ mutmut run src/services/contact_service.py
# Mutant 42: killed ✓
```

### Step 5: Inspect mutant 57 (`>` → `>=`)

```bash
$ mutmut browse   # select mutant 57 in the TUI to view its diff
```

```diff
-        if len(contacts) > max_batch_size:
+        if len(contacts) >= max_batch_size:
```

**Diagnosis:** No test checks exact boundary (`len == max_batch_size`). Write a parametrized test:

```python
@pytest.mark.parametrize(
    "count, should_raise",
    [
        (99, False),   # under limit
        (100, False),  # exactly at limit — should be OK
        (101, True),   # over limit — should raise
    ],
)
@pytest.mark.asyncio
async def test_batch_size_boundary(
    contact_service, mock_repo, count, should_raise,
):
    mock_repo.list_all.return_value = [
        Contact(id=i, name=f"C{i}", phone="+71234567890",
                status="active", manager_id=1)
        for i in range(count)
    ]
    if should_raise:
        with pytest.raises(ValidationError, match="batch size"):
            await contact_service.process_batch()
    else:
        await contact_service.process_batch()  # no error
```
