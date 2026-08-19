# Test Quality — Code Examples

## Contents

- [1. Central Strategies File (`tests/strategies.py`)](#1-central-strategies-file-testsstrategiespy)
- [2. Hypothesis Test: Service Validation](#2-hypothesis-test-service-validation)
- [3. Hypothesis Test: Roundtrip (Serialize/Deserialize)](#3-hypothesis-test-roundtrip-serializedeserialize)
- [4. Mutmut Configuration (`pyproject.toml`)](#4-mutmut-configuration-pyprojecttoml)

## 1. Central Strategies File (`tests/strategies.py`)

```python
"""Hypothesis strategies for call-bot domain types."""

from datetime import datetime, timezone

from hypothesis import strategies as st

from models.contact import Contact
from models.call_result import CallResult

# --- Primitive strategies ---

phone_numbers = st.from_regex(r"\+7\d{10}", fullmatch=True)

contact_names = st.text(
    alphabet=st.characters(categories=("L", "Zs")),
    min_size=1,
    max_size=100,
).map(str.strip).filter(len)

manager_ids = st.integers(min_value=1, max_value=10_000)

# --- Domain object strategies ---

contacts = st.builds(
    Contact,
    id=st.integers(min_value=1),
    name=contact_names,
    phone=phone_numbers,
    manager_id=manager_ids,
    status=st.sampled_from(["active", "archived", "blocked"]),
)

active_contacts = contacts.filter(lambda c: c.status == "active")
blocked_contacts = contacts.filter(lambda c: c.status == "blocked")


@st.composite
def call_results(draw: st.DrawFn) -> CallResult:
    """CallResult with consistent started_at / duration."""
    started = draw(st.datetimes(
        min_value=datetime(2020, 1, 1, tzinfo=timezone.utc),
        max_value=datetime(2030, 1, 1, tzinfo=timezone.utc),
    ))
    duration = draw(st.integers(min_value=0, max_value=7200))
    return CallResult(
        contact_id=draw(st.integers(min_value=1)),
        started_at=started,
        duration_seconds=duration,
        status=draw(st.sampled_from(["answered", "no_answer", "busy", "failed"])),
    )
```

## 2. Hypothesis Test: Service Validation

```python
"""Property-based tests for ContactService validation."""

import pytest
from hypothesis import given, settings, HealthCheck
from unittest.mock import AsyncMock

from tests.strategies import contact_names, phone_numbers, blocked_contacts


@pytest.mark.asyncio
@given(name=contact_names, phone=phone_numbers)
@settings(
    max_examples=50,
    suppress_health_check=[HealthCheck.too_slow],
)
async def test_create_contact_preserves_name(name, phone):
    """Any valid name passed to create_contact appears in the result."""
    mock_repo = AsyncMock()
    mock_repo.create.return_value = Contact(
        id=1, name=name, phone=phone, manager_id=1, status="active",
    )
    service = ContactService(repo=mock_repo)

    result = await service.create_contact(name=name, phone=phone, manager_id=1)

    assert result.name == name
    mock_repo.create.assert_called_once()


@pytest.mark.asyncio
@given(contact=blocked_contacts)
@settings(max_examples=30)
async def test_assign_manager_always_rejects_blocked(contact):
    """No blocked contact can ever be assigned a manager."""
    mock_repo = AsyncMock()
    mock_repo.get_by_id.return_value = contact
    service = ContactService(repo=mock_repo)

    with pytest.raises(ValidationError, match="blocked"):
        await service.assign_manager(
            contact_id=contact.id, manager_id=999,
        )
```

## 3. Hypothesis Test: Roundtrip (Serialize/Deserialize)

```python
"""Roundtrip property: serialize then deserialize = original."""

from hypothesis import given

from tests.strategies import contacts, call_results


@given(contact=contacts)
def test_contact_roundtrip_json(contact):
    """Contact survives JSON serialization roundtrip."""
    json_str = contact.model_dump_json()
    restored = Contact.model_validate_json(json_str)
    assert restored == contact


@given(result=call_results())
def test_call_result_roundtrip_dict(result):
    """CallResult survives dict serialization roundtrip."""
    data = result.model_dump()
    restored = CallResult.model_validate(data)
    assert restored == result
```

## 4. Mutmut Configuration (`pyproject.toml`)

```toml
[tool.mutmut]
source_paths = ["src/services/"]
# tests_dir is deprecated; use pytest_add_cli_args_test_selection instead
# runner has had no effect since 3.0.0 (mutmut is pytest-only now)
```

Run for a specific service — mutmut's positional argument is a Unix-glob-style pattern over mutant/module/function names, not a file path; file-level scoping comes from source_paths / only_mutate / do_not_mutate:
```bash
mutmut run "contact_service*"
```
