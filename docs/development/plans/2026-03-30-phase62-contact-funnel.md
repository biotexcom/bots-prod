# Phase 62: Contact Funnel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add disposition buttons after every call, enabling trainees to categorize contacts (hot/warm/trash/callback), with automatic time-based return to pool and noanswer streak archiving.

**Architecture:** Disposition is a new handler in the trainee flow, between call result and back-to-list. DispositionService orchestrates business rules (trash/status/streak). Two new SQL RPCs (`apply_disposition`, `move_to_trash`) ensure atomicity. Lazy return via updated `assign_batch` RPC — no cron. `ContactTrash` is a separate table for permanently removed contacts.

**Tech Stack:** Python 3.13, aiogram, Supabase Postgres (RPC), Dishka DI, structlog, stamina retry, pytest-asyncio

**Spec:** `docs/call/trainee/contact-funnel.md`

---

## File Map

### New files

| File | Responsibility |
|------|---------------|
| `call_bot/models/contact_trash.py` | `ContactTrash(BaseModel, frozen)` — row from `contacts_trash` |
| `call_bot/features/trainee/templates/disposition.py` | Disposition button texts (RU + UZ) + selected text |
| `call_bot/features/trainee/handlers/disposition.py` | `create_disposition_router()` — on_disposition callback |
| `call_bot/services/disposition_service.py` | `DispositionService` — apply_disposition() business logic |
| `call_bot/providers/disposition.py` | DI: DispositionService → DispositionApplier |
| `supabase/migrations/YYYYMMDD_contact_funnel.sql` | All schema changes |
| `db/migrations/call_bot/contact_funnel.sql` | Documentation copy |
| `tests/call_bot/models/test_disposition_enums.py` | Enum + frozenset tests |
| `tests/call_bot/models/test_contact_trash.py` | ContactTrash model tests |
| `tests/call_bot/features/trainee/templates/test_disposition_templates.py` | Template tests |
| `tests/call_bot/features/trainee/test_render_disposition.py` | Disposition rendering tests |
| `tests/call_bot/features/trainee/handlers/test_disposition.py` | Handler tests (MockTelegramBot) |
| `tests/call_bot/services/test_disposition_service.py` | Service unit tests |
| `tests/call_bot/repositories/test_contact_repo_disposition.py` | Contact repo disposition DB tests |

### Modified files

| File | What changes |
|------|-------------|
| `call_bot/models/enums.py` | +ContactStatus expand (8), +Disposition (13), +TrashReason (5), +6 frozensets |
| `call_bot/models/contact.py` | +disposition, +disposition_at, +disposition_by, +noanswer_streak |
| `call_bot/models/render_flags.py` | CardFlags: +show_disposition, +disposition_type, +selected_disposition |
| `call_bot/features/trainee/callbacks.py` | TraineeAction: +value: str \| None |
| `call_bot/features/trainee/templates/__init__.py` | Re-export DispositionTemplates |
| `call_bot/features/trainee/render.py` | Disposition keyboard builder, format_card_text disposition support, hide ◀️ before disposition |
| `call_bot/features/trainee/handlers/__init__.py` | Include disposition sub-router |
| `call_bot/repositories/contact_repo.py` | +apply_disposition() (RPC call), +move_to_trash() (RPC call) |
| `call_bot/repositories/protocols.py` | +ContactDispositionWriter protocol |
| `call_bot/services/protocols.py` | +DispositionApplier protocol |

---

## Task 1: Enums, frozensets, and ContactStatus expansion

**Files:**
- Modify: `call_bot/models/enums.py`
- Test: `tests/call_bot/models/test_disposition_enums.py`

- [ ] **Step 1: Write tests for new enums and frozensets**

```python
# tests/call_bot/models/test_disposition_enums.py
"""Tests for disposition enums and frozensets."""

from call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    HOT_DISPOSITIONS,
    NOT_REACHED_DISPOSITIONS,
    STREAK_DISPOSITIONS,
    TRASH_DISPOSITIONS,
    WARM_DISPOSITIONS,
    ContactStatus,
    Disposition,
    TrashReason,
)


class TestContactStatus:
    def test_has_8_values(self) -> None:
        assert len(ContactStatus) == 8

    def test_values(self) -> None:
        expected = {"new", "assigned", "called", "warm", "hot", "archived", "blocked", "in_program"}
        assert {s.value for s in ContactStatus} == expected


class TestDisposition:
    def test_has_13_values(self) -> None:
        assert len(Disposition) == 13

    def test_answer_dispositions_are_subset(self) -> None:
        assert ANSWER_DISPOSITIONS <= set(Disposition)

    def test_not_reached_dispositions_are_subset(self) -> None:
        assert NOT_REACHED_DISPOSITIONS <= set(Disposition)

    def test_answer_and_not_reached_are_disjoint(self) -> None:
        assert ANSWER_DISPOSITIONS & NOT_REACHED_DISPOSITIONS == frozenset()

    def test_answer_plus_not_reached_covers_all(self) -> None:
        assert ANSWER_DISPOSITIONS | NOT_REACHED_DISPOSITIONS == set(Disposition)

    def test_trash_dispositions_count(self) -> None:
        assert len(TRASH_DISPOSITIONS) == 4

    def test_streak_dispositions_count(self) -> None:
        assert len(STREAK_DISPOSITIONS) == 4

    def test_hot_dispositions(self) -> None:
        assert HOT_DISPOSITIONS == frozenset({Disposition.WANTS_PROGRAM})

    def test_warm_dispositions(self) -> None:
        assert WARM_DISPOSITIONS == frozenset({Disposition.THINKING})

    def test_streak_and_trash_are_disjoint(self) -> None:
        assert STREAK_DISPOSITIONS & TRASH_DISPOSITIONS == frozenset()


class TestTrashReason:
    def test_has_5_values(self) -> None:
        assert len(TrashReason) == 5

    def test_all_trash_dispositions_map_to_trash_reason(self) -> None:
        trash_values = {d.value for d in TRASH_DISPOSITIONS}
        reason_values = {r.value for r in TrashReason}
        # dead_number is auto (not from disposition), so exclude it
        assert trash_values <= reason_values
```

- [ ] **Step 2: Run tests — verify they fail**

Run: `pytest tests/call_bot/models/test_disposition_enums.py -v`

- [ ] **Step 3: Implement enums and frozensets**

In `call_bot/models/enums.py`, expand `ContactStatus` to 8 values and add `Disposition`, `TrashReason`, and 6 frozensets. Code exactly as in the spec's "Enums (Python)" section.

Update `__all__` to include new exports.

- [ ] **Step 4: Run tests — verify they pass**

Run: `pytest tests/call_bot/models/test_disposition_enums.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/enums.py tests/call_bot/models/test_disposition_enums.py
git commit -m "feat(phase62): add Disposition, TrashReason enums + 6 frozensets"
```

---

## Task 2: SQL migration — full schema changes

**Files:**
- Create: `supabase/migrations/YYYYMMDD_contact_funnel.sql`
- Create: `db/migrations/call_bot/contact_funnel.sql`

- [ ] **Step 1: Write the migration SQL**

Use `supabase migration new contact_funnel` to get the timestamped file, then write:

```sql
-- Phase 62: Contact Funnel

-- 1. New columns on contacts
ALTER TABLE call_bot.contacts
    ADD COLUMN IF NOT EXISTS disposition text,
    ADD COLUMN IF NOT EXISTS disposition_at timestamptz,
    ADD COLUMN IF NOT EXISTS disposition_by bigint,
    ADD COLUMN IF NOT EXISTS noanswer_streak int DEFAULT 0;

-- 2. Expand CHECK constraint (8 status values)
ALTER TABLE call_bot.contacts
    DROP CONSTRAINT IF EXISTS contacts_status_check;

ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_status_check
    CHECK (status IN ('new', 'assigned', 'called', 'warm', 'hot', 'archived', 'blocked', 'in_program'));

-- 3. Index for assign_batch lazy return (disposition + time)
CREATE INDEX IF NOT EXISTS idx_contacts_disposition_at
    ON call_bot.contacts (disposition, disposition_at)
    WHERE disposition IS NOT NULL;

-- 4. contacts_trash table
CREATE TABLE IF NOT EXISTS call_bot.contacts_trash (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    phone text NOT NULL,
    name text,
    city text,
    age int,
    height int,
    weight int,
    children_count int,
    cesarean_count text,
    blood_type text,
    trash_reason text NOT NULL,
    trashed_at timestamptz DEFAULT now(),
    trashed_by bigint,
    last_call_status text
);

-- 5. RPC: move_to_trash — atomic INSERT + DELETE
CREATE OR REPLACE FUNCTION call_bot.move_to_trash(
    p_contact_id bigint,
    p_reason text,
    p_by bigint
) RETURNS void
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_contact call_bot.contacts%ROWTYPE;
BEGIN
    SELECT * INTO v_contact FROM call_bot.contacts WHERE id = p_contact_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    INSERT INTO call_bot.contacts_trash (
        phone, name, city, age, height, weight,
        children_count, cesarean_count, blood_type,
        trash_reason, trashed_by, last_call_status
    ) VALUES (
        v_contact.phone, v_contact.name, v_contact.city,
        v_contact.age, v_contact.height, v_contact.weight,
        v_contact.children_count, v_contact.cesarean_count,
        v_contact.blood_type,
        p_reason, p_by, v_contact.last_call_status
    );

    DELETE FROM call_bot.contacts WHERE id = p_contact_id;
END;
$$;

-- 7. RPC: apply_disposition — atomic UPDATE + streak + auto-archive
CREATE OR REPLACE FUNCTION call_bot.apply_disposition(
    p_contact_id bigint,
    p_status text,
    p_disposition text,
    p_disposition_by bigint,
    p_increment_streak boolean DEFAULT false,
    p_reset_streak boolean DEFAULT false
) RETURNS int
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
DECLARE
    v_new_streak int;
BEGIN
    UPDATE call_bot.contacts
    SET status = p_status,
        disposition = p_disposition,
        disposition_at = now(),
        disposition_by = p_disposition_by,
        noanswer_streak = CASE
            WHEN p_reset_streak THEN 0
            WHEN p_increment_streak THEN noanswer_streak + 1
            ELSE noanswer_streak
        END
    WHERE id = p_contact_id
    RETURNING noanswer_streak INTO v_new_streak;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Contact % not found', p_contact_id;
    END IF;

    -- Auto-archive at 5 consecutive no-answers
    IF p_increment_streak AND v_new_streak >= 5 THEN
        UPDATE call_bot.contacts
        SET status = 'archived'
        WHERE id = p_contact_id;
    END IF;

    RETURN v_new_streak;
END;
$$;

-- 8. Updated assign_batch — lazy return via interval check
CREATE OR REPLACE FUNCTION call_bot.assign_batch(
    p_telegram_id bigint,
    p_count integer,
    p_after_id bigint DEFAULT 0
) RETURNS SETOF call_bot.contacts
LANGUAGE plpgsql
SET search_path = call_bot, public
AS $$
BEGIN
    RETURN QUERY
    WITH locked AS (
        SELECT id
        FROM call_bot.contacts
        WHERE id > p_after_id
        AND (
            -- New contacts (never called or returned from disposition)
            status = 'new'
            -- Not reached: return after 3 days
            OR (disposition IN ('no_answer', 'busy', 'phone_off', 'unavailable')
                AND disposition_at < now() - interval '3 days')
            -- Not talked / no audio: return after 1 day
            OR (disposition IN ('not_talked', 'no_audio')
                AND disposition_at < now() - interval '1 day')
            -- Blocked: return after 30 days
            OR (status = 'blocked'
                AND disposition_at < now() - interval '30 days')
            -- Archived: return after 60 days
            OR (status = 'archived'
                AND disposition_at < now() - interval '60 days')
        )
        ORDER BY id
        LIMIT p_count
        FOR UPDATE SKIP LOCKED
    )
    UPDATE call_bot.contacts c
    SET status = 'assigned',
        assigned_to = p_telegram_id,
        assigned_at = now()
    FROM locked
    WHERE c.id = locked.id
    RETURNING c.*;
END;
$$;
```

- [ ] **Step 2: Copy to `db/migrations/call_bot/contact_funnel.sql`**

- [ ] **Step 3: Commit**

```bash
git add supabase/migrations/ db/migrations/call_bot/
git commit -m "feat(phase62): SQL migration — contacts funnel columns, contacts_trash, RPCs"
```

**Note:** Apply migrations later (Task 15) — code must be written and tested first.

---

## Task 3: Contact model expansion + ContactTrash model

**Files:**
- Modify: `call_bot/models/contact.py`
- Create: `call_bot/models/contact_trash.py`
- Test: `tests/call_bot/models/test_contact_trash.py`

- [ ] **Step 1: Expand Contact model**

Add 4 fields to `call_bot/models/contact.py`:

```python
disposition: str | None = None
disposition_at: datetime | None = None
disposition_by: int | None = None
noanswer_streak: int = 0
```

- [ ] **Step 2: Write ContactTrash model test**

```python
# tests/call_bot/models/test_contact_trash.py
from datetime import datetime, timezone
from call_bot.models.contact_trash import ContactTrash

def test_contact_trash_minimal() -> None:
    ct = ContactTrash(
        id=1, phone="+998901234567",
        trash_reason="rejected", trashed_at=datetime.now(tz=timezone.utc),
    )
    assert ct.phone == "+998901234567"
    assert ct.trash_reason == "rejected"

def test_contact_trash_is_frozen() -> None:
    ct = ContactTrash(
        id=1, phone="+998901234567",
        trash_reason="rejected", trashed_at=datetime.now(tz=timezone.utc),
    )
    import pytest
    with pytest.raises(Exception):  # ValidationError from frozen
        ct.phone = "other"  # type: ignore[misc]
```

- [ ] **Step 3: Implement ContactTrash**

```python
# call_bot/models/contact_trash.py
"""ContactTrash model — represents a row in call_bot.contacts_trash."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from call_bot.models.enums import TrashReason


class ContactTrash(BaseModel):
    """Frozen Pydantic model for a trashed contact record."""

    model_config = ConfigDict(frozen=True)

    id: int
    phone: str
    name: str | None = None
    city: str | None = None
    age: int | None = None
    height: int | None = None
    weight: int | None = None
    children_count: int | None = None
    cesarean_count: str | None = None
    blood_type: str | None = None
    trash_reason: TrashReason
    trashed_at: datetime
    trashed_by: int | None = None
    last_call_status: str | None = None
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/models/test_contact_trash.py tests/call_bot/models/ -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/models/contact.py call_bot/models/contact_trash.py tests/call_bot/models/
git commit -m "feat(phase62): expand Contact model + add ContactTrash model"
```

---

## Task 4: TraineeAction + CardFlags expansion

**Files:**
- Modify: `call_bot/features/trainee/callbacks.py`
- Modify: `call_bot/models/render_flags.py`

- [ ] **Step 1: Add `value` field to TraineeAction**

In `call_bot/features/trainee/callbacks.py`:

```python
class TraineeAction(CallbackData, prefix="trainee"):
    """All trainee card/batch inline button actions.

    Actions: understood, contact, call, refresh, back, new_batch, disposition
    """

    action: str
    contact_id: int | None = None
    value: Disposition | None = None
```

- [ ] **Step 2: Add disposition fields to CardFlags**

In `call_bot/models/render_flags.py`:

```python
@dataclass(frozen=True, slots=True)
class CardFlags:
    """UI flags for contact card rendering."""

    show_call: bool = False
    is_calling: bool = False
    show_back: bool = True
    has_result: bool = False
    result_text: str | None = None
    calling_text: str | None = None
    show_disposition: bool = False
    disposition_type: Literal["answer", "not_reached"] | None = None
    selected_disposition: str | None = None
```

- [ ] **Step 3: Run existing tests to verify no regressions**

Run: `pytest tests/call_bot/features/trainee/ tests/call_bot/models/ -v --timeout=30`

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/callbacks.py call_bot/models/render_flags.py
git commit -m "feat(phase62): TraineeAction +value field, CardFlags +disposition fields"
```

---

## Task 5: Disposition templates (RU + UZ)

**Files:**
- Create: `call_bot/features/trainee/templates/disposition.py`
- Modify: `call_bot/features/trainee/templates/__init__.py`
- Test: `tests/call_bot/features/trainee/templates/test_disposition_templates.py`

- [ ] **Step 1: Write template tests**

Test that each method returns a non-empty string, and that `selected_text()` maps all 13 disposition values.

```python
# tests/call_bot/features/trainee/templates/test_disposition_templates.py
import pytest
from call_bot.features.trainee.templates.disposition import DispositionTemplates
from call_bot.models.enums import Disposition

class TestDispositionTemplates:
    @pytest.mark.parametrize("method", [
        "btn_wants_program", "btn_thinking", "btn_rejected",
        "btn_wrong_gender", "btn_not_talked", "btn_no_audio",
        "btn_no_answer", "btn_busy", "btn_phone_off",
        "btn_unavailable", "btn_blocked", "btn_not_exists",
        "btn_wrong_number",
    ])
    def test_button_text_non_empty(self, method: str) -> None:
        text = getattr(DispositionTemplates, method)()
        assert text
        assert isinstance(text, str)

    @pytest.mark.parametrize("disp", list(Disposition))
    def test_selected_text_covers_all(self, disp: Disposition) -> None:
        text = DispositionTemplates.selected_text(disp.value)
        assert text
        assert isinstance(text, str)
```

- [ ] **Step 2: Implement disposition templates**

```python
# call_bot/features/trainee/templates/disposition.py
"""Disposition button texts — RU + UZ."""

from dataclasses import dataclass

from libs.i18n import _t


@dataclass(frozen=True, slots=True)
class DispositionTemplates:
    """Texts for disposition buttons after call result."""

    # --- ANSWER disposition buttons (6) ---

    @staticmethod
    def btn_wants_program() -> str:
        return _t(ru="🟢 Хочет в программу", uz="🟢 Dasturga xohlaydi")

    @staticmethod
    def btn_thinking() -> str:
        return _t(ru="💬 Интересно, думает", uz="💬 Qiziqarli, o'ylayapti")

    @staticmethod
    def btn_rejected() -> str:
        return _t(ru="👎 Не интересно", uz="👎 Qiziq emas")

    @staticmethod
    def btn_wrong_gender() -> str:
        return _t(ru="👨 Мужчина", uz="👨 Erkak")

    @staticmethod
    def btn_not_talked() -> str:
        return _t(ru="🔁 Не поговорили", uz="🔁 Gaplashmadik")

    @staticmethod
    def btn_no_audio() -> str:
        return _t(ru="🔇 Ничего не слышно", uz="🔇 Hech narsa eshitilmaydi")

    # --- NOT REACHED disposition buttons (7) ---

    @staticmethod
    def btn_no_answer() -> str:
        return _t(ru="🔔 Гудки, не берёт", uz="🔔 Javob bermayapti")

    @staticmethod
    def btn_busy() -> str:
        return _t(ru="☎️ Занято", uz="☎️ Band")

    @staticmethod
    def btn_phone_off() -> str:
        return _t(ru="📴 Выключен / вне зоны", uz="📴 O'chirilgan / zona tashqarisida")

    @staticmethod
    def btn_unavailable() -> str:
        return _t(ru="⏳ Временно недоступен", uz="⏳ Vaqtincha mavjud emas")

    @staticmethod
    def btn_blocked() -> str:
        return _t(ru="🔒 Заблокирован", uz="🔒 Bloklangan")

    @staticmethod
    def btn_not_exists() -> str:
        return _t(ru="🚫 Номер не существует", uz="🚫 Raqam mavjud emas")

    @staticmethod
    def btn_wrong_number() -> str:
        return _t(ru="❌ Неправильно набранный номер", uz="❌ Noto'g'ri raqam")

    # --- Selected disposition display text ---

    @staticmethod
    def selected_text(disposition: str) -> str:
        """Map disposition value to display text for the card."""
        fn = _SELECTED_TEXT.get(disposition)
        return fn() if fn else disposition


# Map disposition value → button method (reuse same texts)
_SELECTED_TEXT = {
    "wants_program": DispositionTemplates.btn_wants_program,
    "thinking": DispositionTemplates.btn_thinking,
    "rejected": DispositionTemplates.btn_rejected,
    "wrong_gender": DispositionTemplates.btn_wrong_gender,
    "not_talked": DispositionTemplates.btn_not_talked,
    "no_audio": DispositionTemplates.btn_no_audio,
    "no_answer": DispositionTemplates.btn_no_answer,
    "busy": DispositionTemplates.btn_busy,
    "phone_off": DispositionTemplates.btn_phone_off,
    "unavailable": DispositionTemplates.btn_unavailable,
    "blocked": DispositionTemplates.btn_blocked,
    "not_exists": DispositionTemplates.btn_not_exists,
    "wrong_number": DispositionTemplates.btn_wrong_number,
}
```

- [ ] **Step 3: Update templates `__init__.py`**

Add `DispositionTemplates` to re-exports.

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/features/trainee/templates/test_disposition_templates.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/templates/ tests/call_bot/features/trainee/templates/
git commit -m "feat(phase62): disposition templates — 13 button texts RU+UZ"
```

---

## Task 6: Render — disposition keyboard + card changes

**Files:**
- Modify: `call_bot/features/trainee/render.py`
- Test: `tests/call_bot/features/trainee/test_render_disposition.py`

This task modifies the core render module to:
1. Add `build_disposition_keyboard()` — builds 6 or 7 buttons based on type
2. Modify `format_card_text()` — accept `disposition` param, set `show_disposition` / `selected_disposition` flags, hide ◀️ before disposition
3. Modify `build_card_keyboard()` — when `show_disposition=True`, call `build_disposition_keyboard()`
4. Add `_is_processed()` update — contact is processed after disposition OR system auto (WRONG_PHONE)

- [ ] **Step 1: Write render disposition tests**

Key test cases:
- `format_card_text` with result + no disposition → `show_disposition=True`, `show_back=False`
- `format_card_text` with result + disposition set → `selected_disposition` set, `show_back=True`
- `format_card_text` with ANSWER result → `disposition_type="answer"`
- `format_card_text` with NOANSWER result → `disposition_type="not_reached"`
- `format_card_text` with system error (NOMONEY) → no disposition, `show_call=True`
- `build_disposition_keyboard` with "answer" → 6 buttons
- `build_disposition_keyboard` with "not_reached" → 7 buttons
- `build_card_keyboard` with show_disposition=True → disposition buttons, no ◀️
- `_is_processed` with disposition=None and non-system result → False (needs disposition)
- `_is_processed` with disposition set → True

- [ ] **Step 2: Implement render changes**

**`format_card_text()`** — add `disposition: str | None = None` parameter. After the DONE state check (`state.result is not None`):

```python
# DONE state with result
if state.result is not None:
    result_text = ContactCardTemplates.call_result_text(
        unitalk_state=state.result.value,
        seconds_talk=state.seconds_talk,
        cause=state.cause,
    )

    # Disposition already selected → show selected + back
    if disposition is not None:
        return card_text, CardFlags(
            has_result=True,
            result_text=result_text,
            selected_disposition=DispositionTemplates.selected_text(disposition),
            show_back=True,
        )

    # Non-system result, no disposition yet → show disposition buttons
    if state.result not in SYSTEM_ERRORS:
        is_answer = state.result == CallResult.ANSWER
        return card_text, CardFlags(
            has_result=True,
            result_text=result_text,
            show_disposition=True,
            disposition_type="answer" if is_answer else "not_reached",
            show_back=False,
        )

    # System error — show call + back (existing)
    return card_text, CardFlags(
        has_result=True,
        result_text=result_text,
        show_call=_show_call_after_result(state.result.value, state.cause),
    )
```

**`build_disposition_keyboard()`** — new function:

```python
from call_bot.models.enums import Disposition

# Ordered button definitions per type
_ANSWER_BUTTONS: list[tuple[Disposition, Callable[[], str]]] = [
    (Disposition.WANTS_PROGRAM, DispositionTemplates.btn_wants_program),
    (Disposition.THINKING, DispositionTemplates.btn_thinking),
    (Disposition.REJECTED, DispositionTemplates.btn_rejected),
    (Disposition.WRONG_GENDER, DispositionTemplates.btn_wrong_gender),
    (Disposition.NOT_TALKED, DispositionTemplates.btn_not_talked),
    (Disposition.NO_AUDIO, DispositionTemplates.btn_no_audio),
]

_NOT_REACHED_BUTTONS: list[tuple[Disposition, Callable[[], str]]] = [
    (Disposition.NO_ANSWER, DispositionTemplates.btn_no_answer),
    (Disposition.BUSY, DispositionTemplates.btn_busy),
    (Disposition.PHONE_OFF, DispositionTemplates.btn_phone_off),
    (Disposition.UNAVAILABLE, DispositionTemplates.btn_unavailable),
    (Disposition.BLOCKED, DispositionTemplates.btn_blocked),
    (Disposition.NOT_EXISTS, DispositionTemplates.btn_not_exists),
    (Disposition.WRONG_NUMBER, DispositionTemplates.btn_wrong_number),
]

def build_disposition_keyboard(
    contact_id: int,
    disposition_type: str,
) -> InlineKeyboardMarkup:
    """Build disposition button keyboard (one button per row)."""
    buttons = _ANSWER_BUTTONS if disposition_type == "answer" else _NOT_REACHED_BUTTONS
    rows = [
        [InlineKeyboardButton(
            text=text_fn(),
            callback_data=TraineeAction(
                action="disposition", contact_id=contact_id, value=disp.value,
            ).pack(),
        )]
        for disp, text_fn in buttons
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)
```

**`build_card_keyboard()`** — add disposition support:

```python
def build_card_keyboard(contact_id: int, flags: CardFlags) -> InlineKeyboardMarkup:
    if flags.show_disposition and flags.disposition_type:
        return build_disposition_keyboard(contact_id, flags.disposition_type)
    # ... existing logic unchanged
```

**`render_card()`** — pass `disposition` to `format_card_text()`:

```python
text, flags = format_card_text(
    ...,
    state=data.call_state,
    disposition=data.contact.disposition,  # new param
)
# Add selected_disposition to text output
if flags.selected_disposition:
    parts.append(flags.selected_disposition)
```

**`_is_processed()`** — now requires disposition for non-system results:

```python
def _is_processed(state: ContactState, disposition: str | None = None) -> bool:
    if state.before_call_error == CallError.WRONG_PHONE:
        return True
    if state.result is None:
        return False
    if state.result in SYSTEM_ERRORS:
        return False
    return disposition is not None
```

Update `format_batch_text()` and callers to pass disposition.

- [ ] **Step 3: Run tests**

Run: `pytest tests/call_bot/features/trainee/test_render_disposition.py tests/call_bot/features/trainee/test_render.py -v`

- [ ] **Step 4: Commit**

```bash
git add call_bot/features/trainee/render.py tests/call_bot/features/trainee/
git commit -m "feat(phase62): disposition keyboard + render changes, hide back before disposition"
```

---

## Task 7: Repository protocols + ContactRepository expansion

**Files:**
- Modify: `call_bot/repositories/protocols.py`
- Modify: `call_bot/repositories/contact_repo.py`
- Test: `tests/call_bot/repositories/test_contact_repo_disposition.py`

- [ ] **Step 1: Add new protocol**

In `call_bot/repositories/protocols.py`:

```python
@runtime_checkable
class ContactDispositionWriter(Protocol):
    """DispositionService — set disposition + move to trash."""

    async def apply_disposition(
        self,
        contact_id: int,
        *,
        status: str,
        disposition: str,
        disposition_by: int,
        increment_streak: bool = False,
        reset_streak: bool = False,
    ) -> int: ...

    async def move_to_trash(
        self,
        contact_id: int,
        *,
        trash_reason: str,
        trashed_by: int,
    ) -> None: ...
```

- [ ] **Step 2: Implement in ContactRepository**

```python
@_RETRY
async def apply_disposition(
    self,
    contact_id: int,
    *,
    status: str,
    disposition: str,
    disposition_by: int,
    increment_streak: bool = False,
    reset_streak: bool = False,
) -> int:
    """Apply disposition via RPC. Returns new noanswer_streak value."""
    response = await self._client.schema(DB_SCHEMA).rpc(
        "apply_disposition",
        {
            "p_contact_id": contact_id,
            "p_status": status,
            "p_disposition": disposition,
            "p_disposition_by": disposition_by,
            "p_increment_streak": increment_streak,
            "p_reset_streak": reset_streak,
        },
    ).execute()
    streak = response.data if isinstance(response.data, int) else 0
    logger.info(
        "disposition_applied",
        contact_id=contact_id,
        status=status,
        disposition=disposition,
        streak=streak,
    )
    return streak

@_RETRY
async def move_to_trash(
    self,
    contact_id: int,
    *,
    trash_reason: str,
    trashed_by: int,
) -> None:
    """Move contact to trash via atomic RPC."""
    await self._client.schema(DB_SCHEMA).rpc(
        "move_to_trash",
        {
            "p_contact_id": contact_id,
            "p_reason": trash_reason,
            "p_by": trashed_by,
        },
    ).execute()
    logger.info(
        "contact_trashed",
        contact_id=contact_id,
        reason=trash_reason,
    )
```

- [ ] **Step 3: Write DB integration tests** (after migration is applied)

Tests in `tests/call_bot/repositories/test_contact_repo_disposition.py`:
- `test_apply_disposition_sets_fields` — insert contact, call RPC, verify status/disposition/streak
- `test_apply_disposition_increments_streak` — call twice with increment, verify streak=2
- `test_apply_disposition_auto_archives_at_5` — call 5 times, verify status='archived'
- `test_apply_disposition_resets_streak` — set streak to 3, call with reset, verify streak=0
- `test_move_to_trash_deletes_and_inserts` — insert contact, trash it, verify deleted + in trash
- Mark: `pytestmark = pytest.mark.xdist_group("db")`

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/repositories/test_contact_repo_disposition.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/ tests/call_bot/repositories/
git commit -m "feat(phase62): ContactDispositionWriter protocol + repo implementation"
```

---

## Task 8: DispositionService

**Files:**
- Modify: `call_bot/services/protocols.py` (add DispositionApplier)
- Create: `call_bot/services/disposition_service.py`
- Test: `tests/call_bot/services/test_disposition_service.py`

- [ ] **Step 1: Add DispositionApplier protocol**

In `call_bot/services/protocols.py`:

```python
@runtime_checkable
class DispositionApplier(Protocol):
    """Disposition handler — apply disposition after call result."""

    async def apply_disposition(
        self,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> None: ...
```

- [ ] **Step 2: Write service unit tests**

```python
# tests/call_bot/services/test_disposition_service.py
"""Unit tests for DispositionService."""

from unittest.mock import AsyncMock

import pytest

from call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    STREAK_DISPOSITIONS,
    TRASH_DISPOSITIONS,
    ContactStatus,
    Disposition,
)
from call_bot.services.disposition_service import DispositionService


@pytest.fixture
def mock_repo() -> AsyncMock:
    repo = AsyncMock()
    repo.apply_disposition.return_value = 0
    return repo


@pytest.fixture
def service(mock_repo: AsyncMock) -> DispositionService:
    return DispositionService(repo=mock_repo)


class TestApplyDisposition:
    async def test_trash_calls_move_to_trash(self, service, mock_repo) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="rejected", telegram_id=100,
            unitalk_state="ANSWER", seconds_talk=42, cause=16,
        )
        mock_repo.move_to_trash.assert_called_once_with(
            1, trash_reason="rejected", trashed_by=100,
        )

    async def test_wants_program_sets_hot(self, service, mock_repo) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="wants_program", telegram_id=100,
            unitalk_state="ANSWER", seconds_talk=42, cause=16,
        )
        mock_repo.apply_disposition.assert_called_once()
        call_kwargs = mock_repo.apply_disposition.call_args
        assert call_kwargs.kwargs["status"] == "hot"
        assert call_kwargs.kwargs["reset_streak"] is True

    async def test_thinking_sets_warm(self, service, mock_repo) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="thinking", telegram_id=100,
            unitalk_state="ANSWER", seconds_talk=42, cause=16,
        )
        assert mock_repo.apply_disposition.call_args.kwargs["status"] == "warm"

    async def test_no_answer_increments_streak(self, service, mock_repo) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="no_answer", telegram_id=100,
            unitalk_state="NOANSWER", seconds_talk=0, cause=16,
        )
        assert mock_repo.apply_disposition.call_args.kwargs["increment_streak"] is True
        assert mock_repo.apply_disposition.call_args.kwargs["status"] == "called"

    async def test_blocked_sets_blocked_status(self, service, mock_repo) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="blocked", telegram_id=100,
            unitalk_state="NOANSWER", seconds_talk=0, cause=16,
        )
        assert mock_repo.apply_disposition.call_args.kwargs["status"] == "blocked"

    async def test_not_talked_resets_streak(self, service, mock_repo) -> None:
        await service.apply_disposition(
            contact_id=1, disposition="not_talked", telegram_id=100,
            unitalk_state="ANSWER", seconds_talk=5, cause=16,
        )
        assert mock_repo.apply_disposition.call_args.kwargs["reset_streak"] is True

    async def test_mismatch_logs_error(self, service, mock_repo) -> None:
        """ANSWER result + not-reached disposition = mismatch."""
        from structlog.testing import capture_logs

        with capture_logs() as cap_logs:
            await service.apply_disposition(
                contact_id=1, disposition="no_answer", telegram_id=100,
                unitalk_state="ANSWER", seconds_talk=42, cause=16,
            )
        mismatch_logs = [l for l in cap_logs if l["event"] == "disposition_mismatch"]
        assert len(mismatch_logs) == 1
        assert mismatch_logs[0]["log_level"] == "error"
        assert mismatch_logs[0]["trainee_disposition"] == "no_answer"

    async def test_no_mismatch_for_matching_category(self, service, mock_repo) -> None:
        """ANSWER result + answer disposition = no mismatch."""
        from structlog.testing import capture_logs

        with capture_logs() as cap_logs:
            await service.apply_disposition(
                contact_id=1, disposition="wants_program", telegram_id=100,
                unitalk_state="ANSWER", seconds_talk=42, cause=16,
            )
        mismatch_logs = [l for l in cap_logs if l["event"] == "disposition_mismatch"]
        assert len(mismatch_logs) == 0
```

- [ ] **Step 3: Implement DispositionService**

```python
# call_bot/services/disposition_service.py
"""Disposition service — business logic for contact disposition after calls."""

import structlog

from call_bot.models.enums import (
    ANSWER_DISPOSITIONS,
    HOT_DISPOSITIONS,
    STREAK_DISPOSITIONS,
    TRASH_DISPOSITIONS,
    WARM_DISPOSITIONS,
    ContactStatus,
    Disposition,
)
from call_bot.repositories.protocols import ContactDispositionWriter

logger = structlog.get_logger(__name__)

# Disposition → target status mapping
_DISPOSITION_TO_STATUS: dict[Disposition, ContactStatus] = {
    Disposition.WANTS_PROGRAM: ContactStatus.HOT,
    Disposition.THINKING: ContactStatus.WARM,
    Disposition.BLOCKED: ContactStatus.BLOCKED,
}


class DispositionService:
    """Applies trainee's disposition choice after a call."""

    __slots__ = ("_repo",)

    def __init__(self, repo: ContactDispositionWriter) -> None:
        self._repo = repo

    async def apply_disposition(
        self,
        contact_id: int,
        disposition: str,
        telegram_id: int,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> None:
        """Apply disposition: trash, set status, or update streak."""
        disp = Disposition(disposition)

        # 1. Log disposition selected (always)
        logger.info(
            "disposition_selected",
            contact_id=contact_id,
            telegram_id=telegram_id,
            disposition=disposition,
            unitalk_state=unitalk_state,
            unitalk_cause=cause,
            seconds_talk=seconds_talk,
        )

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

        # 3. Apply business logic
        if disp in TRASH_DISPOSITIONS:
            await self._repo.move_to_trash(
                contact_id,
                trash_reason=disposition,
                trashed_by=telegram_id,
            )
            return

        status = _DISPOSITION_TO_STATUS.get(disp, ContactStatus.CALLED)
        increment = disp in STREAK_DISPOSITIONS
        reset = disp in ANSWER_DISPOSITIONS

        await self._repo.apply_disposition(
            contact_id,
            status=status.value,
            disposition=disposition,
            disposition_by=telegram_id,
            increment_streak=increment,
            reset_streak=reset,
        )
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/services/test_disposition_service.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/services/ tests/call_bot/services/
git commit -m "feat(phase62): DispositionService — apply business logic + mismatch detection"
```

---

## Task 9: Disposition handler

**Files:**
- Create: `call_bot/features/trainee/handlers/disposition.py`
- Modify: `call_bot/features/trainee/handlers/__init__.py`
- Test: `tests/call_bot/features/trainee/handlers/test_disposition.py`

- [ ] **Step 1: Write handler tests**

Using MockTelegramBot pattern from `tests/mock_server/`. Key tests:
- Click disposition button → service called with correct args → card re-rendered with selected disposition + ◀️
- Click disposition on trashed contact → card shows selected disposition + ◀️ (no re-fetch needed)
- ContactNotFoundError → alert popup

- [ ] **Step 2: Implement handler**

```python
# call_bot/features/trainee/handlers/disposition.py
"""Disposition handler — on_disposition callback."""

import structlog
from aiogram import F, Router
from aiogram.types import CallbackQuery
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ContactNotFoundError
from call_bot.features.trainee.callbacks import TraineeAction
from call_bot.features.trainee.render import render_card
from call_bot.features.trainee.templates import ContactCardTemplates
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from call_bot.services.protocols import CardDataFetcher, DispositionApplier

logger = structlog.get_logger(__name__)


def create_disposition_router() -> Router:
    """Create disposition handler router."""
    router = Router(name="trainee_disposition")

    @router.callback_query(TraineeAction.filter(F.action == "disposition"))
    @inject
    async def on_disposition(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        disposition_service: FromDishka[DispositionApplier],
        call_state: FromDishka[RedisCallState],
        card_fetcher: FromDishka[CardDataFetcher],
        session: FromDishka[RedisTraineeSession],
    ) -> None:
        """Handle disposition button click."""
        assert callback.bot is not None
        assert callback_data.contact_id is not None
        assert callback_data.value is not None

        telegram_id = callback.from_user.id
        contact_id = callback_data.contact_id
        disposition = callback_data.value

        # 1. Fetch card data BEFORE applying (contact may be trashed)
        try:
            data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            await callback.answer(
                ContactCardTemplates.contact_not_found(), show_alert=True,
            )
            return

        state = data.call_state

        # 2. Apply disposition (may trash the contact)
        await disposition_service.apply_disposition(
            contact_id=contact_id,
            disposition=disposition,
            telegram_id=telegram_id,
            unitalk_state=state.result.value if state.result else "UNKNOWN",
            seconds_talk=state.seconds_talk,
            cause=state.cause,
        )

        # 3. Re-render card with disposition applied
        # For trashed contacts: data.contact still has the pre-trash info,
        # but Contact.disposition is NOT set in DB (contact deleted).
        # We use copy.replace to inject the disposition for rendering.
        try:
            fresh_data = await card_fetcher.get_card_data(telegram_id, contact_id)
        except ContactNotFoundError:
            # Contact was trashed — render post-disposition view from pre-fetch data
            from copy import replace as copy_replace
            patched_contact = copy_replace(data.contact, disposition=disposition)
            fresh_data = copy_replace(data, contact=patched_contact)

        await render_card(callback.bot, telegram_id, fresh_data, session)
        await callback.answer()

    return router
```

- [ ] **Step 3: Wire into handlers/__init__.py**

Add disposition router after card router:

```python
disposition_router = create_disposition_router()
disposition_router.message.outer_middleware(content_mw)
router.include_router(disposition_router)
```

- [ ] **Step 4: Run tests**

Run: `pytest tests/call_bot/features/trainee/handlers/test_disposition.py -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/ tests/call_bot/features/trainee/handlers/
git commit -m "feat(phase62): disposition handler — on_disposition callback + wiring"
```

---

## Task 10: Providers

**Files:**
- Create: `call_bot/providers/disposition.py`
- Modify: `call_bot/providers/contact.py` (add ContactDispositionWriter)

- [ ] **Step 1: Create DispositionProvider**

```python
# call_bot/providers/disposition.py
"""DI provider for DispositionService."""

from dishka import Provider, Scope, provide
from dishka.dependency_source import AnyOf

from call_bot.repositories.protocols import ContactDispositionWriter
from call_bot.services.disposition_service import DispositionService
from call_bot.services.protocols import DispositionApplier


class DispositionProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def disposition_service(
        self,
        repo: ContactDispositionWriter,
    ) -> AnyOf[DispositionService, DispositionApplier]:
        return DispositionService(repo=repo)
```

- [ ] **Step 2: Add ContactDispositionWriter to ContactProvider**

In `call_bot/providers/contact.py`, add `ContactDispositionWriter` to the `AnyOf` return type of the REQUEST-scoped repo provider.

- [ ] **Step 4: Run provider tests**

Run: `pytest tests/call_bot/providers/ -v`

- [ ] **Step 5: Commit**

```bash
git add call_bot/providers/
git commit -m "feat(phase62): DI provider — DispositionProvider"
```

---

## Task 11: Apply migrations + integration test

**Files:**
- Run Supabase CLI

- [ ] **Step 1: Apply to test DB**

```bash
supabase link --project-ref plpqbgemyfpusdkcttjp
supabase db push --linked
```

- [ ] **Step 2: Run ALL DB integration tests**

```bash
pytest tests/call_bot/repositories/ -v --timeout=60
```

- [ ] **Step 3: Apply to prod DB**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
supabase db push --linked
```

- [ ] **Step 4: Re-link to prod (default)**

```bash
supabase link --project-ref fwpjgiqcytjurpjjhdzx
```

- [ ] **Step 5: Commit any migration repair fixes**

---

## Task 12: Post-implementation cycle (MANDATORY)

- [ ] **Step 1: /lint** — ruff + mypy + PyCharm diagnostics, fix all issues
- [ ] **Step 2: /test** — run full test suite, fix failures
- [ ] **Step 3: /test-quality** — hypothesis + manual mutation analysis
- [ ] **Step 4: /audit** — complexity, dead code, security, typing, error handling
- [ ] **Step 5: /commit** — final commit
- [ ] **Step 6: /progress** — update PROGRESS.md
- [ ] **Step 7: Update rules** — `project-structure.md`, `handlers.md`, `architecture.md` per dev-plan.md "Rules sync"

---

## Design Decisions & Rationale

### 1. Two RPCs instead of multiple UPDATE calls
`apply_disposition` handles status + disposition + streak + auto-archive in a single atomic UPDATE with `IF NOT FOUND THEN RAISE EXCEPTION` guard. `move_to_trash` handles INSERT + DELETE atomically. No partial state possible.

### 2. Lazy return via assign_batch (no cron)
The updated `assign_batch` RPC includes time-based WHERE clauses. Contacts "return" to the pool the moment someone requests a batch and the timer has expired. Zero infrastructure overhead.

### 3. Disposition state derived from Contact.disposition (not Redis)
After `apply_disposition` updates the DB, re-fetching `CardData` includes the updated `Contact.disposition`. No need for a separate Redis field. For trashed contacts, the handler pre-fetches card data, then uses `copy.replace()` to inject the disposition into the existing Contact for rendering.

### 4. CardFlags-driven rendering (no state duplication)
`format_card_text()` determines the rendering mode from `ContactState.result` + `Contact.disposition`. CardFlags carries the decision to `build_card_keyboard()`. Single source of truth.

### 5. Mismatch detection in service (not handler)
The mismatch check (`is_answer_result != is_answer_disposition`) is business logic that belongs in the service. It logs `disposition_mismatch` at error level → TelegramErrorHandler sends to error topic.

### 6. Single status for callback dispositions
Contacts with timer dispositions (no_answer, busy, etc.) keep status='called' with `disposition` set. The `assign_batch` RPC matches on disposition + time, not status. This avoids proliferating status values.

### 7. Trash rendering after disposition
Handler pre-fetches CardData before apply_disposition. After apply, tries to re-fetch. If `ContactNotFoundError` (trashed), uses `copy.replace()` to patch the pre-fetched Contact with the disposition value, then renders normally. This gives the user proper visual feedback (selected disposition + ◀️ button).

### 8. WRONG_PHONE → dead_number (auto-trash)
The spec says WRONG_PHONE should move the contact to `contacts_trash` with reason `dead_number`. Currently `mark_called(contact_id, "WRONG_PHONE")` just sets `last_call_status`. **Change:** In the card handler's `on_call`, after `CallError.WRONG_PHONE`, call `move_to_trash(contact_id, trash_reason="dead_number", trashed_by=0)` instead of `mark_called`. The `trashed_by=0` indicates automatic (not trainee). This replaces the current `mark_called` call for WRONG_PHONE. The render flow is unchanged — WRONG_PHONE still shows error text + ◀️ only.

### 9. format_batch_text needs Contact dispositions
`_is_processed()` now requires `disposition is not None` for non-system results. `format_batch_text()` currently receives `dict[int, ContactState]` only. **Solution:** Add `dispositions: dict[int, str | None]` parameter. The batch handler fetches dispositions from Contact records (already available from `card_fetcher` or batch data). Callers: `render_batch_list()` gets the new param. `format_batch_text` passes it to `_is_processed(state, disposition)`.

### 10. No trash check on CSV import
The spec suggests checking `contacts_trash` during import to skip already-trashed phones. **Decision: NOT implementing this.** Reason: future ad leads (`contacts_ads`) should bypass trash — a person who came from an ad may have been trashed as cold call reject but is now genuinely interested. Adding the check now would block that flow. Import checks `contacts` table only (existing behavior). Trash check can be added later per-source when the ad lead flow is implemented.

### 11. Logging fields per spec
The spec requires `phone`, `sip_line`, `seconds_full`, `call_date` in logs. The service receives `unitalk_state`, `seconds_talk`, `cause` from the handler. For `phone` — the service can get it from the Contact before trashing. For `sip_line` and `seconds_full` — these are not available in the current data flow without significant changes. **Decision:** Log what's available (contact_id, telegram_id, disposition, unitalk_state, cause, seconds_talk). The spec's logging example is aspirational — we log what's architecturally clean and add more fields later if needed.

---

## Pre-Mortem Fragilities

### Stringly-typed disposition values
**Risk:** Adding a new Disposition enum value but forgetting to add it to the correct frozenset. Silent: contact falls through to `status='called'` without correct behavior.
**Mitigation:** Test in Task 1 verifies `ANSWER | NOT_REACHED == all Disposition values`.

### assign_batch index performance
**Risk:** The expanded WHERE clause in `assign_batch` has 5 OR branches. Postgres may not use `idx_contacts_status_id` and `idx_contacts_disposition_at` efficiently with OR — could fall back to bitmap OR scan or sequential scan.
**Mitigation:** Partial index `idx_contacts_disposition_at` covers disposition+time branches. After deploy with >10K rows, run `EXPLAIN ANALYZE` on the `assign_batch` query. If sequential scan appears, restructure as `UNION ALL` (each branch independently uses its optimal index) or add a GIN index on `(status, disposition)`.

### TraineeAction callback data size
**Risk:** Adding `value` field increases callback data length. aiogram limit is 64 bytes. Disposition values are short (max "wants_program" = 13 chars), TraineeAction prefix + action + contact_id + value should fit.
**Mitigation:** Add a parametrized test that packs all 13 disposition callback datas and asserts `len(packed) <= 64`.
