# Archive-reason Card (expandable) + Badge Two-icon Fix — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show the LATEST archive reason in the обзвон card as a Telegram expandable blockquote (real Потенциальные free-text when present, else a code/disposition label), and drop the doubled 📱 glyph on the fresh-ad badge button so only the custom-emoji icon shows.

**Architecture:** Two independent обзвон-card UX changes bundled per the design. (1) The card-data read path (`ContactPhoneRepository.get_archive_history_by_contact`, run concurrently inside the existing card `TaskGroup`) gains a `LEFT JOIN LATERAL` onto `candidate_events` to surface the latest `contact_archived` payload by phone; `ArchiveHistory` carries the new fields; the render layer resolves a description by priority (free text → reason-code label → disposition fallback) and emits it inside a `<blockquote expandable>` (the bot already runs `parse_mode=HTML` globally). (2) The badge button keeps `icon_custom_emoji_id` but replaces its visible `text="📱"` with a single space so Telegram draws only the custom emoji. No new Telegram API surface, no migration, no Redis change.

**Tech Stack:** Python 3.13, asyncpg (Postgres `call_bot` schema), aiogram 3.x, `libs.i18n._t` bilingual RU/UZ, pytest-asyncio + real local Postgres for repo tests.

---

## Read before executing (audit trail — MANDATORY)

**Skills READ in main context (with why):**
- `postgres-patterns` — repo gains a `LEFT JOIN LATERAL` + `jsonb ->>` text extraction; reuse `$1` params, rely on the existing `idx_unique_contact_archived` partial index and `idx_contact_phones_trash_phone`; keep `count(*) OVER ()` correct.
- `async-python-patterns` — the archive fetch already runs inside the card `TaskGroup` via `_safe_archive`; confirm no blocking call and no change to structured-concurrency / degradation behaviour.
- `telegram-features` — `<blockquote expandable>` is in Telegram's HTML allowlist; `parse_mode=HTML` is global (`libs/providers/infra.py`); `InlineKeyboardButton.text` is required and `icon_custom_emoji_id` is orthogonal to it (badge fix).
- `python-testing-strategies` — repo integration tests against real local Postgres (xdist group + session loop), render unit tests, AAA, factory-style seed helpers.
- `test-quality` — enumerate edge cases: event-present vs no-event, empty free-text → reason-code label, HTML escaping, newest-row-wins, UZ branch.
- `structured-logging` — confirm this phase adds no new flow; the read path keeps the existing `logger.debug("phones_fetched"...)`/`logger.exception("archive_history_lookup_failed"...)`; no new event names required.

**Skills SKIPPED (with proof):**
- `python-design-patterns` — no new abstraction or class hierarchy; only a dataclass field add + one resolution helper.
- `python-performance` — no hot loop or data-structure change; one indexed query, O(1) render.
- `python-layered-architecture` — model/repo/render/template layers already exist; change follows established placement, no boundary moves.
- `python-idioms` — no new idiom surface beyond existing patterns in the touched files.
- `error-handling-patterns` — error path unchanged; `_safe_archive` already degrades to `None` on `asyncpg`/`TimeoutError` (governed).
- `fastapi-patterns` — no API routes touched.
- `docker-patterns` / `docker-networking-images` — no infra/compose change.
- `redis-patterns` — no Redis read/write change.
- **Mock parity** — no NEW Telegram API surface: `icon_custom_emoji_id` is already shipped (AD3); only the button `text` value changes (📱 → single space). `tests/mock_server/validators.py` has no empty-text check and a space passes; `<blockquote>` is already in the HTML allowlist. No `/mock-sync` addition required.

---

## File Structure

| File | Responsibility | Action |
|---|---|---|
| `call_bot/models/archive_history.py` | Archive record DTO | Add `reason_code: str \| None`, `full_ru: str`, `full_uz: str` (all defaulted) |
| `call_bot/repositories/contact_phone_repo.py` | Data access for `contact_phones` + archive lookup | Extend `get_archive_history_by_contact` SQL with `LEFT JOIN LATERAL candidate_events`; populate new fields |
| `call_bot/features/trainee/templates/archive.py` | Bilingual archive-block strings | 🗂→🗑 icon; body becomes `<blockquote expandable>`; add `reason_code_label()` |
| `call_bot/features/trainee/render_card_trash.py` | Description resolution + escaping | New priority resolution (free text → reason-code label → disposition fallback); escape at boundary |
| `call_bot/features/trainee/render_batch.py` | Batch keyboard | Badge button `text="📱"` → `text=" "` |
| `tests/call_bot/repositories/test_archive_history.py` | Repo integration tests | Add event-path tests |
| `tests/call_bot/features/trainee/test_render_card_trash.py` | Render unit tests | Add expandable/free-text/reason-code/escape/icon tests |
| `tests/call_bot/features/trainee/test_badge_keyboard.py` | Badge unit tests | Assert badge text has no 📱 |
| `docs/ad_telegram/ad-intake.md` | Business spec §11.3/§11.4 | Spec-sync: expandable behaviour + description sources + 🗑 icon |

**Spec-sync target decision:** `docs/ad_telegram/ad-intake.md` §11.3 + §11.4 — the "Previously archived note on her card" and the badge are AD3-introduced behaviours and are ALREADY specified there (a `git grep` shows `docs/call/trainee/contact-funnel.md` only mentions the trash table, not the card note). CLAUDE.md mandates a single non-technical spec per project; duplicating into `docs/call/` would create drift. So the обзвон-card archive note is spec-synced in the ad_telegram spec.

---

### Task 1: Extend the `ArchiveHistory` model with event fields

**Files:**
- Modify: `call_bot/models/archive_history.py`
- Test: `tests/call_bot/models/test_archive_history_model.py` (create)

- [ ] **Step 1: Write the failing test**

Create `tests/call_bot/models/test_archive_history_model.py`:

```python
"""ArchiveHistory carries optional candidate_events fields with safe defaults."""

from datetime import UTC, datetime

from call_bot.models.archive_history import ArchiveHistory


def test_defaults_when_only_trash_fields_given() -> None:
    h = ArchiveHistory(
        reason="rejected",
        archived_at=datetime(2026, 5, 28, tzinfo=UTC),
        count=1,
    )
    assert h.reason_code is None
    assert h.full_ru == ""
    assert h.full_uz == ""


def test_event_fields_are_carried() -> None:
    h = ArchiveHistory(
        reason="archived_by_manager",
        archived_at=datetime(2026, 5, 28, tzinfo=UTC),
        count=2,
        reason_code="manager_custom",
        full_ru="камни в почках",
        full_uz="buyrak toshlari",
    )
    assert h.reason_code == "manager_custom"
    assert h.full_ru == "камни в почках"
    assert h.full_uz == "buyrak toshlari"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/call_bot/models/test_archive_history_model.py -v`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'reason_code'`.

- [ ] **Step 3: Add the fields (defaults last, frozen+slots dataclass)**

Replace the body of `call_bot/models/archive_history.py`:

```python
"""ArchiveHistory — latest archive reason + total count for a phone (AD3)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class ArchiveHistory:
    """Newest archive record matching a contact's phone(s), plus total count.

    `reason` is the RAW stored trash_reason (disposition value or 'dead_number');
    it is the обзвон fallback, mapped to a label at render time.

    `reason_code` / `full_ru` / `full_uz` come from the latest `contact_archived`
    event in `candidate_events` for the matched (newest) trash row. `reason_code`
    is None when that row has NO event (i.e. it was archived from обзвон, not from
    the Потенциальные pipeline). The free-text fields default to "".
    """

    reason: str
    archived_at: datetime
    count: int
    reason_code: str | None = None
    full_ru: str = ""
    full_uz: str = ""
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/call_bot/models/test_archive_history_model.py -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Verify existing constructions still type-check**

Run: `pytest tests/call_bot/features/trainee/test_render_card_trash.py tests/call_bot/features/trainee/test_card_archive_block.py -q`
Expected: PASS — existing tests build `ArchiveHistory(reason=, archived_at=, count=)` positionally; trailing defaults keep them valid.

- [ ] **Step 6: Commit**

```bash
git add call_bot/models/archive_history.py tests/call_bot/models/test_archive_history_model.py
git commit -m "feat(card): add event fields to ArchiveHistory model"
```

---

### Task 2: Extend the repo to read the latest `contact_archived` event by phone

**Files:**
- Modify: `call_bot/repositories/contact_phone_repo.py:34-61` (`get_archive_history_by_contact`)
- Test: `tests/call_bot/repositories/test_archive_history.py`

- [ ] **Step 1: Write the failing tests (append to the existing file)**

Add these helpers + tests to `tests/call_bot/repositories/test_archive_history.py` (the file already has `_live_contact_with_phone`, `_trash_record`, `_TRASH_ID_BASE`, the session `_ensure_migrations` fixture, and `pytestmark`):

```python
async def _archive_event(
    pool: asyncpg.Pool,
    contact_id: int,
    *,
    reason_code: str,
    full_ru: str = "",
    full_uz: str = "",
) -> None:
    # contact_id of a contact_archived event == the OLD contact id == the
    # preserved contacts_trash.id (migration 005). payload is jsonb; ->> reads
    # the text values back in the repo query.
    await pool.execute(
        "INSERT INTO call_bot.candidate_events"
        " (contact_id, event_type, payload, created_by)"
        " VALUES ($1, 'contact_archived', $2::jsonb, 1)",
        contact_id,
        {
            "reason_code": reason_code,
            "full_ru": full_ru,
            "full_uz": full_uz,
        },
    )


async def test_potential_archive_returns_event_free_text(
    test_pool: asyncpg.Pool,
) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998905550001"
    cid = await _live_contact_with_phone(test_pool, phone)
    trash_id = _TRASH_ID_BASE + 10
    # Potential archive writes generic trash_reason but a rich event.
    await _trash_record(test_pool, trash_id, phone, "archived_by_manager")
    await _archive_event(
        test_pool, trash_id, reason_code="manager_custom", full_ru="камни в почках"
    )

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.reason_code == "manager_custom"
    assert history.full_ru == "камни в почках"
    assert history.reason == "archived_by_manager"  # trash_reason untouched


async def test_obzvon_archive_has_no_event(test_pool: asyncpg.Pool) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998905550002"
    cid = await _live_contact_with_phone(test_pool, phone)
    await _trash_record(test_pool, _TRASH_ID_BASE + 11, phone, "rejected")

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.reason_code is None  # no candidate_events row → obzvon path
    assert history.reason == "rejected"
    assert history.full_ru == ""


async def test_newest_row_event_wins_over_older_obzvon(
    test_pool: asyncpg.Pool,
) -> None:
    repo = ContactPhoneRepository(test_pool)
    phone = "998905550003"
    cid = await _live_contact_with_phone(test_pool, phone)
    # Older trash row from обзвон (no event).
    older = _TRASH_ID_BASE + 12
    await test_pool.execute(
        "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by, trashed_at)"
        " VALUES ($1, 'Old', 'rejected', 1, '2026-05-01 10:00+00')",
        older,
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones_trash (contact_trash_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        older,
        phone,
    )
    # Newer trash row from Потенциальные (has event).
    newer = _TRASH_ID_BASE + 13
    await test_pool.execute(
        "INSERT INTO call_bot.contacts_trash (id, name, trash_reason, trashed_by, trashed_at)"
        " VALUES ($1, 'New', 'archived_by_manager', 1, '2026-05-20 10:00+00')",
        newer,
    )
    await test_pool.execute(
        "INSERT INTO call_bot.contact_phones_trash (contact_trash_id, phone, country_code, is_primary)"
        " VALUES ($1, $2, 'UZ', true)",
        newer,
        phone,
    )
    await _archive_event(
        test_pool, newer, reason_code="doctor_reject_reused", full_ru="отказ врача"
    )

    history = await repo.get_archive_history_by_contact(cid)
    assert history is not None
    assert history.count == 2  # both trash rows counted
    assert history.reason_code == "doctor_reject_reused"  # newest row's event
    assert history.full_ru == "отказ врача"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/repositories/test_archive_history.py -v`
Expected: the three new tests FAIL — `AttributeError`/keyword errors because `get_archive_history_by_contact` does not yet return `reason_code`/`full_ru`. The two pre-existing tests still PASS.

- [ ] **Step 3: Extend the repo query + model construction**

Replace `get_archive_history_by_contact` in `call_bot/repositories/contact_phone_repo.py` (lines 34-61) with:

```python
    async def get_archive_history_by_contact(
        self, contact_id: int
    ) -> ArchiveHistory | None:
        """Newest archive record matching this contact's phone(s) + total count.

        Self-contained by contact_id so it runs concurrently in the card
        TaskGroup. One query: COUNT(*) OVER() gives the true total; LIMIT 1 the
        newest trash row. A LEFT JOIN LATERAL pulls the latest `contact_archived`
        event for that row (keyed by the preserved trash id == old contact id),
        so Потенциальные free text surfaces; obzvon-archived rows have no event
        (reason_code stays NULL → render uses the trash_reason fallback).
        """
        row = await self._pool.fetchrow(
            """SELECT ct.trash_reason,
                      ct.trashed_at,
                      ce.reason_code,
                      ce.full_ru,
                      ce.full_uz,
                      count(*) OVER () AS total
               FROM call_bot.contact_phones cp
               JOIN call_bot.contact_phones_trash cpt ON cpt.phone = cp.phone
               JOIN call_bot.contacts_trash ct ON ct.id = cpt.contact_trash_id
               LEFT JOIN LATERAL (
                   SELECT e.payload->>'reason_code' AS reason_code,
                          e.payload->>'full_ru'     AS full_ru,
                          e.payload->>'full_uz'     AS full_uz
                   FROM call_bot.candidate_events e
                   WHERE e.contact_id = ct.id
                     AND e.event_type = 'contact_archived'
                   ORDER BY e.created_at DESC
                   LIMIT 1
               ) ce ON true
               WHERE cp.contact_id = $1
               ORDER BY ct.trashed_at DESC
               LIMIT 1""",
            contact_id,
        )
        if row is None:
            return None
        return ArchiveHistory(
            reason=row["trash_reason"] or "",
            archived_at=row["trashed_at"],
            count=int(row["total"]),
            reason_code=row["reason_code"],
            full_ru=row["full_ru"] or "",
            full_uz=row["full_uz"] or "",
        )
```

(`LEFT JOIN LATERAL ... ON true` keeps each trash row even when the subquery returns nothing, so `count(*) OVER ()` stays equal to the number of trash rows. The `idx_unique_contact_archived` partial index already guarantees one event per id; the `LIMIT 1` inside the lateral is belt-and-suspenders.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/call_bot/repositories/test_archive_history.py -v`
Expected: PASS (5 passed — 2 pre-existing + 3 new).

- [ ] **Step 5: Commit**

```bash
git add call_bot/repositories/contact_phone_repo.py tests/call_bot/repositories/test_archive_history.py
git commit -m "feat(card): read latest contact_archived event in archive history query"
```

---

### Task 3: Render the description as an expandable blockquote with 🗑 + reason-code labels

**Files:**
- Modify: `call_bot/features/trainee/templates/archive.py`
- Modify: `call_bot/features/trainee/render_card_trash.py`
- Test: `tests/call_bot/features/trainee/test_render_card_trash.py`

These two files form one rendering unit (the template signature changes, so the render caller changes with it) — keep them in one task so the suite stays green at the task boundary.

- [ ] **Step 1: Write the failing tests (append to the existing render test file)**

Add to `tests/call_bot/features/trainee/test_render_card_trash.py` (it already imports `render_trash_block`, `ArchiveHistory`, `_lang_var` and defines `_hist`):

```python
def test_uses_trash_can_icon_not_folder() -> None:
    block = render_trash_block(_hist("rejected", count=1))
    assert "🗑" in block
    assert "🗂" not in block


def test_body_is_expandable_blockquote() -> None:
    block = render_trash_block(_hist("rejected", count=1))
    assert "<blockquote expandable>" in block
    assert "</blockquote>" in block
    assert "▍" not in block  # old plain-line marker gone


def _event_hist(
    *, reason_code: str, full_ru: str = "", full_uz: str = "", count: int = 1
) -> ArchiveHistory:
    return ArchiveHistory(
        reason="archived_by_manager",
        archived_at=datetime(2026, 5, 21, tzinfo=UTC),
        count=count,
        reason_code=reason_code,
        full_ru=full_ru,
        full_uz=full_uz,
    )


def test_potential_free_text_shown_inside_blockquote() -> None:
    block = render_trash_block(
        _event_hist(reason_code="manager_custom", full_ru="камни в почках")
    )
    assert "камни в почках" in block
    assert "21.05.2026" in block


def test_empty_free_text_falls_back_to_reason_code_label() -> None:
    block = render_trash_block(_event_hist(reason_code="auto_criteria"))
    assert "критериям" in block  # «не подходит по критериям»


def test_doctor_reject_reused_label_when_no_free_text() -> None:
    block = render_trash_block(_event_hist(reason_code="doctor_reject_reused"))
    assert "отказ врача" in block


def test_description_is_html_escaped() -> None:
    block = render_trash_block(
        _event_hist(reason_code="manager_custom", full_ru="камни <b>в</b> почках")
    )
    assert "&lt;b&gt;" in block
    assert "<b>" not in block  # raw user angle-brackets must not survive


def test_event_uz_free_text_picked_for_uz_user() -> None:
    token = _lang_var.set("uz")
    try:
        block = render_trash_block(
            _event_hist(
                reason_code="manager_custom",
                full_ru="камни в почках",
                full_uz="buyrak toshlari",
            )
        )
        assert "buyrak toshlari" in block
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/call_bot/features/trainee/test_render_card_trash.py -v`
Expected: the new tests FAIL (still 🗂, still `▍`, no blockquote, no event handling). Pre-existing tests still PASS.

- [ ] **Step 3: Rewrite the template (🗑 + expandable body + reason-code labels)**

Replace `call_bot/features/trainee/templates/archive.py`:

```python
"""Archive-history card block templates (AD3 §3; expandable reason)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from libs.i18n import _t


class ArchiveHistoryTemplates:
    """Bilingual archive-history block at the bottom of the обзвон card."""

    @staticmethod
    def archive_block(description: str, archived_at: datetime, count: int) -> str:
        """Header line (with count when >1) + an expandable «date — description».

        `description` is the already-mapped, already-HTML-escaped text (the
        caller resolves and escapes it). The `<blockquote expandable>` tags are
        emitted raw — the bot renders with parse_mode=HTML globally.
        """
        date_str = archived_at.strftime("%d.%m.%Y")
        if count > 1:
            header = _t(
                ru=f"🗑 Ранее была в архиве ({count} раз)",
                uz=f"🗑 Avval arxivda bo‘lgan ({count} marta)",
            )
        else:
            header = _t(
                ru="🗑 Ранее была в архиве",
                uz="🗑 Avval arxivda bo‘lgan",
            )
        body = f"<blockquote expandable>{date_str} — {description}</blockquote>"
        return f"{header}\n{body}"

    @staticmethod
    def reason_code_label(reason_code: str) -> str:
        """Short bilingual label for a Потенциальные `reason_code`.

        Used only when the event carries no free text (e.g. auto_criteria).
        Append-only: never drop a key (database.md backward-read rule).
        """
        fn = _REASON_CODE_LABELS.get(reason_code)
        return fn() if fn else _t(ru="архив", uz="arxiv")


_REASON_CODE_LABELS: dict[str, Callable[[], str]] = {
    "auto_criteria": lambda: _t(
        ru="не подходит по критериям", uz="mezonlarga mos kelmaydi"
    ),
    "doctor_reject_reused": lambda: _t(ru="отказ врача", uz="shifokor rad etdi"),
    "manager_custom": lambda: _t(ru="решение менеджера", uz="menejer qarori"),
}
```

- [ ] **Step 4: Rewrite the render resolver (priority + escape)**

Replace `call_bot/features/trainee/render_card_trash.py`:

```python
"""Archive-history card block — resolves a description, emits expandable HTML."""

from __future__ import annotations

from html import escape

from call_bot.features.trainee.templates import DispositionTemplates
from call_bot.features.trainee.templates.archive import ArchiveHistoryTemplates
from call_bot.models.archive_history import ArchiveHistory
from call_bot.models.enums import TRASH_DISPOSITIONS
from libs.i18n import _lang_var, _t

# trash_reason is the raw disposition VALUE (one of TRASH_DISPOSITIONS) or the
# literal "dead_number" (call_service). DispositionTemplates.selected_text maps
# a known disposition to its short bilingual label; gate on the known set and
# fall back to «архив». Append-only: never drop a key (database.md).
_KNOWN_REASONS = {d.value for d in TRASH_DISPOSITIONS}


def _disposition_label(raw_reason: str) -> str:
    """obzvon fallback: stored trash_reason → short bilingual label; «архив»."""
    if raw_reason in _KNOWN_REASONS:
        return DispositionTemplates.selected_text(raw_reason)
    if raw_reason == "dead_number":
        return _t(ru="мёртвый номер", uz="ishlamaydigan raqam")
    return _t(ru="архив", uz="arxiv")


def _resolve_description(archive: ArchiveHistory) -> str:
    """Latest-archive description by priority.

    1. Потенциальные event present + free text → that text (lang pick + fallback).
    2. event present but no free text → short reason_code label.
    3. no event (archived from обзвон) → disposition label / dead_number / архив.
    """
    if archive.reason_code is not None:
        lang = _lang_var.get()
        picked = archive.full_uz if lang == "uz" else archive.full_ru
        if not picked:
            picked = archive.full_ru if lang == "uz" else archive.full_uz
        if picked:
            return picked
        return ArchiveHistoryTemplates.reason_code_label(archive.reason_code)
    return _disposition_label(archive.reason)


def render_trash_block(archive: ArchiveHistory | None) -> str:
    """Render the archive-history block, or '' when there is no archive record."""
    if archive is None:
        return ""
    description = escape(_resolve_description(archive))
    return ArchiveHistoryTemplates.archive_block(
        description=description,
        archived_at=archive.archived_at,
        count=archive.count,
    )
```

- [ ] **Step 5: Run the render tests to verify they pass**

Run: `pytest tests/call_bot/features/trainee/test_render_card_trash.py -v`
Expected: PASS (all — pre-existing + new). The pre-existing `test_single_archive_has_date_no_count` still holds: `<blockquote expandable>` contains no `(`, so `"(" not in block` is true for `count == 1`.

- [ ] **Step 6: Run the card-integration test to confirm no regression**

Run: `pytest tests/call_bot/features/trainee/test_card_archive_block.py -v`
Expected: PASS — header still contains "архиве".

- [ ] **Step 7: Commit**

```bash
git add call_bot/features/trainee/templates/archive.py call_bot/features/trainee/render_card_trash.py tests/call_bot/features/trainee/test_render_card_trash.py
git commit -m "feat(card): expandable archive reason with 🗑 icon and reason-code labels"
```

---

### Task 4: Drop the doubled 📱 on the fresh-ad badge button

**Files:**
- Modify: `call_bot/features/trainee/render_batch.py:103-110`
- Test: `tests/call_bot/features/trainee/test_badge_keyboard.py`

- [ ] **Step 1: Update the existing badge test to pin the fix**

Edit `tests/call_bot/features/trainee/test_badge_keyboard.py` — in `test_fresh_ad_gets_custom_emoji_no_number`, add assertions that the badge text is no longer the 📱 glyph (only the custom emoji should show):

```python
    assert ad_btn.icon_custom_emoji_id == TELEGRAM_EMOJI_ID
    assert ad_btn.text == " "  # only the custom-emoji icon shows; no text glyph
    assert "📱" not in ad_btn.text
    assert plain_btn.text == "1"  # numbering counts non-ad only
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_badge_keyboard.py::test_fresh_ad_gets_custom_emoji_no_number -v`
Expected: FAIL — `assert '📱' == ' '` (current code sets `text="📱"`).

- [ ] **Step 3: Change the badge button text to a single space**

In `call_bot/features/trainee/render_batch.py`, replace the fresh-ad branch (lines ~103-110):

```python
            buttons.append(
                InlineKeyboardButton(
                    text=" ",  # non-empty placeholder; only the custom emoji shows
                    callback_data=cd,
                    style=contact_button_style(state),
                    icon_custom_emoji_id=TELEGRAM_EMOJI_ID,
                )
            )
```

Also update the docstring line in `build_batch_keyboard` that says "show a 📱 custom-emoji icon and NO number" — it stays accurate (the custom emoji is the 📱-style icon), no change needed; leave it.

- [ ] **Step 4: Run the test to verify it passes**

Run: `pytest tests/call_bot/features/trainee/test_badge_keyboard.py -v`
Expected: PASS (2 passed).

- [ ] **Step 5: Confirm aiogram/mock-server accept a space-text button with an icon**

Run: `pytest tests/call_bot/features/trainee/ -q`
Expected: PASS — no `TelegramBadRequest` / Pydantic validation error. (`InlineKeyboardButton.text` is required and a single space satisfies it; the mock validators have no empty-text check and `icon_custom_emoji_id` is already shipped, so no mock-parity change is needed.)

- [ ] **Step 6: Commit**

```bash
git add call_bot/features/trainee/render_batch.py tests/call_bot/features/trainee/test_badge_keyboard.py
git commit -m "fix(card): show only the custom-emoji icon on the fresh-ad badge"
```

---

### Task 5: Spec-sync — update `docs/ad_telegram/ad-intake.md` §11.3 + §11.4

**Files:**
- Modify: `docs/ad_telegram/ad-intake.md` (§11.3 "Previously archived note on her card" and §11.4 "Bilingual texts")

This is the phase's FINAL task. The spec MUST describe 100% of the implemented behaviour for a non-technical reader — no code, no DB columns, no programming terms.

- [ ] **Step 1: Rewrite §11.3 to the expandable behaviour**

Replace the §11.3 body (the mock-up + the bullets) with the new behaviour:

```markdown
### 11.3 "Previously archived" note on her card

- If her phone matches one or more **previously archived** records, a small note
  appears at the bottom of her calling card. The reason line is a **tappable
  expandable quote** — collapsed by default, tap to read the full reason:

```
🗑 Ранее была в архиве (3 раза)
▎ 21.05.2026 — камни в почках   ⌄
```

- The header shows the total number of archived records: "(N раз)" appears only
  when there is more than one.
- Below it is **one** expandable quote line for the **most recent** archive: the
  date and the reason. Older archives are not shown.
- The reason inside the quote is chosen as follows:
  - If she was archived **from the selection stage** with a written reason
    (the manager's or doctor's note, e.g. "камни в почках"), that exact text is
    shown — in her language when available.
  - If she was archived from the selection stage **without** a written note, a
    short label is shown instead: "не подходит по критериям", "отказ врача", or
    "решение менеджера".
  - If she was archived **from the calling stage**, the reason is the trainee's
    short label (e.g. "Не интересно", "Номер не существует", "мёртвый номер").
  - If the reason cannot be recognised, it shows simply "архив" (Uzbek "arxiv").
    It is never empty and never an error.
- The bot **never** skips such a woman automatically — the trainee reads the note
  and decides whether to call her or archive her again.
```

- [ ] **Step 2: Update §11.4 bilingual table (🗂 → 🗑, add reason rows)**

Replace the §11.4 table with:

```markdown
### 11.4 Bilingual texts

| Surface | Russian | Uzbek |
|---|---|---|
| Button mark | (icon only) | (icon only) |
| Archive header (once) | 🗑 Ранее была в архиве | 🗑 Avval arxivda bo‘lgan |
| Archive header (N times) | 🗑 Ранее была в архиве (N раз) | 🗑 Avval arxivda bo‘lgan (N marta) |
| Reason — by criteria | не подходит по критериям | mezonlarga mos kelmaydi |
| Reason — doctor's refusal | отказ врача | shifokor rad etdi |
| Reason — manager's decision | решение менеджера | menejer qarori |
| Reason fallback | архив | arxiv |
| Reason "dead number" | мёртвый номер | ishlamaydigan raqam |
```

- [ ] **Step 3: Update §8.4 / §11.1-§11.2 icon mentions if they still say 🗂**

Run: `git --no-pager grep -n "🗂" docs/ad_telegram/ad-intake.md`
For each remaining 🗂 that refers to the archive-history card note, change it to 🗑. (Leave any 🗂 that refers to a different surface unchanged.)
Expected after edits: no 🗂 remains in the "previously archived note" context.

- [ ] **Step 4: Verify the spec reads cleanly and matches code**

Run: `git --no-pager grep -n "🗑\|blockquote\|раз)" docs/ad_telegram/ad-intake.md | head`
Confirm: header says 🗑, RU/UZ rows present, no leftover plain-line `▍ ... — Не интересно` mock that implies a non-expandable line. The §11.3 mock now shows the expandable quote marker.

- [ ] **Step 5: Commit**

```bash
git add docs/ad_telegram/ad-intake.md
git commit -m "docs(ad): spec-sync expandable archive reason + 🗑 icon (§11.3/§11.4)"
```

---

## Final verification (before handing off to post-work)

- [ ] **Run the default test scope**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: all green.

- [ ] **Confirm the development-plan backlog row is ready to delete at phase completion**

The backlog row in `.claude/rules/development-plan.md` under `### call_bot`:
`| archive-reason card (expandable reason from candidate_events) + badge two-icon fix | designed | ... | — |`
is deleted ONLY at phase completion (after post-work), per CLAUDE.md §"Phase completion". Do NOT delete it now.

- [ ] **Handoff to post-work** (fresh session): `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`, in strict order.

---

## Self-Review

**1. Spec coverage (design → tasks):**
- Latest archive reason as expandable blockquote → Tasks 2 (read) + 3 (render). ✓
- Description priority (free text → reason_code label → disposition fallback) → Task 3 `_resolve_description`. ✓
- Match new↔old by phone via contact_phones → contact_phones_trash → contacts_trash → candidate_events → Task 2 SQL. ✓
- `trash_reason` untouched (Variant B) → Task 2 reads events only; no write change. ✓
- Header kept, icon 🗂→🗑 → Task 3 template + Task 5 spec. ✓
- Latest record wins; "(N раз)" preserved → Task 2 `ORDER BY trashed_at DESC` + `count(*) OVER()`; Task 3 header. ✓
- Bilingual RU/UZ, HTML-escaped, parse_mode=HTML → Task 3 `_t` + `escape` + raw blockquote. ✓
- Badge two-icon fix → Task 4. ✓
- Spec sync (non-technical) → Task 5. ✓
- Edge cases (no archive → ""; multiple → newest; HTML in text escaped; both sources → newest row; UZ fallback) → covered by render tests (Task 3) + repo tests (Task 2). ✓

**2. Placeholder scan:** No TBD/TODO; every code step shows full code; every command has expected output. ✓

**3. Type consistency:** `ArchiveHistory(reason_code: str | None, full_ru: str, full_uz: str)` defined in Task 1 and used identically in Tasks 2 & 3. `archive_block(description=, archived_at=, count=)` signature changed in Task 3 template and called with the same keywords in Task 3 render. `reason_code_label(reason_code)` defined and called in Task 3. `_resolve_description` / `_disposition_label` names consistent. ✓
