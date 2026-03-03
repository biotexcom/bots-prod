# Phase 12: i18n + Templates — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Split monolithic `templates/messages.py` into per-feature template modules and add bilingual (ru/uz) support via `i18n.py`.

**Architecture:** Create `call_bot/i18n.py` with `_t()`, `_plural_ru()`, `_plural_uz()` helpers. Move `ManagerTemplates` → `features/manager_dialog/templates.py` (bilingual via `_t()`), `AdminTemplates` → `features/admin_upload/templates.py` (Russian-only, owner feature). Create `features/manager_start/templates.py` (bilingual). Create `templates/bot_description.py` for lifecycle texts. Delete old `templates/messages.py`.

**Tech Stack:** Python 3.13+, dataclasses (frozen), pydantic-settings (`bot_lang`), pytest, hypothesis

---

## Task 1: Create `call_bot/i18n.py`

**Files:**
- Create: `call_bot/i18n.py`
- Test: `tests/test_i18n.py`

**Step 1: Write the failing tests**

```python
"""Tests for i18n helpers."""

from unittest.mock import patch

import pytest

from call_bot.i18n import _plural_ru, _plural_uz, _t


class TestT:
    def test_returns_ru_when_lang_ru(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            assert _t(ru="Привет", uz="Salom") == "Привет"

    def test_returns_uz_when_lang_uz(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "uz"
            assert _t(ru="Привет", uz="Salom") == "Salom"

    def test_returns_uz_for_unknown_lang(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "en"
            assert _t(ru="Привет", uz="Salom") == "Salom"


class TestPluralRu:
    @pytest.mark.parametrize(
        ("n", "expected"),
        [
            (1, "контакт"),
            (2, "контакта"),
            (5, "контактов"),
            (11, "контактов"),
            (21, "контакт"),
            (22, "контакта"),
            (25, "контактов"),
            (111, "контактов"),
            (121, "контакт"),
        ],
    )
    def test_plural_forms(self, n: int, expected: str) -> None:
        result = _plural_ru(n, one="контакт", few="контакта", many="контактов")
        assert result == expected


class TestPluralUz:
    def test_one(self) -> None:
        assert _plural_uz(1, one="kontakt", other="kontaktlar") == "kontakt"

    def test_other(self) -> None:
        assert _plural_uz(2, one="kontakt", other="kontaktlar") == "kontaktlar"

    def test_zero(self) -> None:
        assert _plural_uz(0, one="kontakt", other="kontaktlar") == "kontaktlar"
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_i18n.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'call_bot.i18n'`

**Step 3: Write minimal implementation**

```python
"""Bilingual i18n helpers for call-bot."""

from call_bot.config import get_settings


def _t(ru: str, uz: str) -> str:
    """Pick language by BOT_LANG setting."""
    return ru if get_settings().bot_lang == "ru" else uz


def _plural_ru(n: int, one: str, few: str, many: str) -> str:
    """Russian pluralization: 1 контакт, 2 контакта, 5 контактов."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and (n % 100 < 10 or n % 100 >= 20):
        return few
    return many


def _plural_uz(n: int, one: str, other: str) -> str:
    """Uzbek pluralization: 1 kontakt, 2 kontaktlar."""
    return one if n == 1 else other
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_i18n.py -v`
Expected: PASS (all 12 tests)

**Step 5: Commit**

```bash
git add call_bot/i18n.py tests/test_i18n.py
git commit -m "feat(i18n): add _t, _plural_ru, _plural_uz helpers"
```

---

## Task 2: Create `features/manager_dialog/templates.py` (bilingual)

**Files:**
- Create: `call_bot/features/manager_dialog/templates.py`
- Test: `tests/features/manager_dialog/test_templates.py`

**Step 1: Write the failing tests**

```python
"""Tests for trainee dialog templates."""

import dataclasses
from unittest.mock import patch

from call_bot.features.manager_dialog.templates import ManagerDialogTemplates


def _patch_lang(lang: str):
    """Patch get_settings to return given bot_lang."""
    p = patch("call_bot.i18n.get_settings")
    mock = p.start()
    mock.return_value.bot_lang = lang
    return p


class TestManagerDialogTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(ManagerDialogTemplates)
        assert ManagerDialogTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_batch_header_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.batch_header(count=10)
            assert "10" in result
            assert "Контакты для обзвона" in result
        finally:
            p.stop()

    def test_batch_header_uz(self) -> None:
        p = _patch_lang("uz")
        try:
            result = ManagerDialogTemplates.batch_header(count=10)
            assert "10" in result
            assert "kontaktlar" in result.lower()
        finally:
            p.stop()

    def test_batch_empty_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.batch_empty()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_batch_empty_uz(self) -> None:
        p = _patch_lang("uz")
        try:
            result = ManagerDialogTemplates.batch_empty()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_contact_card_contains_phone(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.contact_card(
                phone="+79001234567",
                name="Anna",
                city="Moscow",
                age=28,
                height=170,
                weight=60,
                children_count=1,
                cesarean_count="0",
                blood_type="II+",
            )
            assert "+79001234567" in result
            assert "Anna" in result
        finally:
            p.stop()

    def test_contact_card_minimal(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.contact_card(
                phone="+79001234567",
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
            assert "+79001234567" in result
            lines = result.strip().split("\n")
            assert len(lines) <= 2
        finally:
            p.stop()

    def test_contact_card_uz_labels(self) -> None:
        p = _patch_lang("uz")
        try:
            result = ManagerDialogTemplates.contact_card(
                phone="+79001234567",
                name=None,
                city=None,
                age=28,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
            assert "+79001234567" in result
            assert "Yosh" in result or "yosh" in result.lower()
        finally:
            p.stop()

    def test_call_result_saved_reached(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.call_result_saved(reached=True)
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_call_result_saved_not_reached(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.call_result_saved(reached=False)
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_call_result_reached_differs_from_not_reached(self) -> None:
        p = _patch_lang("ru")
        try:
            reached = ManagerDialogTemplates.call_result_saved(reached=True)
            not_reached = ManagerDialogTemplates.call_result_saved(reached=False)
            assert reached != not_reached
        finally:
            p.stop()

    def test_result_header_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            result = ManagerDialogTemplates.result_header()
            assert "Результат звонка" in result
        finally:
            p.stop()

    def test_result_header_uz(self) -> None:
        p = _patch_lang("uz")
        try:
            result = ManagerDialogTemplates.result_header()
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()

    def test_btn_call_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "Позвонить" in ManagerDialogTemplates.btn_call()
        finally:
            p.stop()

    def test_btn_result_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "Результат" in ManagerDialogTemplates.btn_result()
        finally:
            p.stop()

    def test_btn_back_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "К списку" in ManagerDialogTemplates.btn_back()
        finally:
            p.stop()

    def test_btn_reached_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "Дозвонилась" in ManagerDialogTemplates.btn_reached()
        finally:
            p.stop()

    def test_btn_not_reached_ru(self) -> None:
        p = _patch_lang("ru")
        try:
            assert "Не дозвонилась" in ManagerDialogTemplates.btn_not_reached()
        finally:
            p.stop()
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/manager_dialog/test_templates.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write implementation**

Create `tests/features/__init__.py`, `tests/features/manager_dialog/__init__.py` (empty `__init__.py` files for test package).

```python
"""Manager dialog templates — bilingual texts for the 3-window dialog."""

from dataclasses import dataclass

from call_bot.i18n import _t

_HEADER_RU = "\U0001f4cb Карточка контакта"
_HEADER_UZ = "\U0001f4cb Kontakt kartasi"


@dataclass(frozen=True, slots=True)
class ManagerDialogTemplates:
    """All user-facing texts for manager_dialog feature."""

    @staticmethod
    def batch_header(*, count: int) -> str:
        return _t(
            ru=f"\U0001f4cb Контакты для обзвона ({count}):",
            uz=f"\U0001f4cb Qo'ng'iroq uchun kontaktlar ({count}):",
        )

    @staticmethod
    def batch_empty() -> str:
        return _t(
            ru="\u2705 Нет контактов для обзвона. Все контакты обработаны!",
            uz="\u2705 Qo'ng'iroq uchun kontaktlar yo'q. Barcha kontaktlar qayta ishlangan!",
        )

    @staticmethod
    def contact_card(
        *,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: str | None,
        blood_type: str | None,
    ) -> str:
        header = _t(ru=_HEADER_RU, uz=_HEADER_UZ)
        lines: list[str] = [header]
        lines.append(f"\U0001f4de {phone}")
        if name is not None:
            lines.append(f"\U0001f464 {name}")
        if city is not None:
            lines.append(f"\U0001f3d9 {city}")
        if age is not None:
            label = _t(ru="Возраст", uz="Yosh")
            lines.append(f"\U0001f382 {label}: {age}")
        if height is not None:
            label = _t(ru="Рост", uz="Bo'y")
            lines.append(f"\U0001f4cf {label}: {height} " + _t(ru="см", uz="sm"))
        if weight is not None:
            label = _t(ru="Вес", uz="Vazn")
            lines.append(f"\u2696\ufe0f {label}: {weight} " + _t(ru="кг", uz="kg"))
        if children_count is not None:
            label = _t(ru="Детей", uz="Bolalar")
            lines.append(f"\U0001f476 {label}: {children_count}")
        if cesarean_count is not None:
            label = _t(ru="Кесарево", uz="Kesarevo")
            lines.append(f"\U0001f3e5 {label}: {cesarean_count}")
        if blood_type is not None:
            label = _t(ru="Группа крови", uz="Qon guruhi")
            lines.append(f"\U0001fa78 {label}: {blood_type}")
        return "\n".join(lines)

    @staticmethod
    def call_result_saved(*, reached: bool) -> str:
        if reached:
            return _t(
                ru="\u2705 Результат сохранён: Дозвонилась",
                uz="\u2705 Natija saqlandi: Qo'ng'iroqqa javob berdi",
            )
        return _t(
            ru="\u274c Результат сохранён: Не дозвонилась",
            uz="\u274c Natija saqlandi: Qo'ng'iroqqa javob bermadi",
        )

    @staticmethod
    def result_header() -> str:
        return _t(
            ru="\u260e\ufe0f Результат звонка:",
            uz="\u260e\ufe0f Qo'ng'iroq natijasi:",
        )

    @staticmethod
    def btn_call() -> str:
        return _t(ru="\U0001f4de Позвонить", uz="\U0001f4de Qo'ng'iroq qilish")

    @staticmethod
    def btn_result() -> str:
        return _t(ru="\u270d\ufe0f Результат", uz="\u270d\ufe0f Natija")

    @staticmethod
    def btn_back() -> str:
        return _t(ru="\u25c0\ufe0f К списку", uz="\u25c0\ufe0f Ro'yxatga")

    @staticmethod
    def btn_reached() -> str:
        return _t(
            ru="\u2705 Дозвонилась",
            uz="\u2705 Javob berdi",
        )

    @staticmethod
    def btn_not_reached() -> str:
        return _t(
            ru="\u274c Не дозвонилась",
            uz="\u274c Javob bermadi",
        )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/manager_dialog/test_templates.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/features/manager_dialog/templates.py tests/features/
git commit -m "feat(templates): add bilingual ManagerDialogTemplates"
```

---

## Task 3: Wire `ManagerDialogTemplates` into dialog windows

**Files:**
- Modify: `call_bot/features/manager_dialog/__init__.py`
- Modify: `call_bot/features/manager_dialog/windows/contact_card.py`
- Modify: `call_bot/features/manager_dialog/windows/call_result.py`

**Step 1: Update `__init__.py` — replace hardcoded Format with template call**

Replace line 30 (`"\U0001f4cb Контакты для обзвона ({count}):"`) with `ManagerDialogTemplates` usage.

Key change: `Format(...)` with hardcoded string → `Format("{batch_header}")` and add `batch_header` to getter return dict.

Update batch_list getter (`windows/batch_list.py`) to include `batch_header` key:

In `batch_list_getter_impl`, add:
```python
from call_bot.features.manager_dialog.templates import ManagerDialogTemplates
# ...
return {
    "contacts": items,
    "count": len(items),
    "is_empty": False,
    "batch_header": ManagerDialogTemplates.batch_header(count=len(items)),
}
```

Update `__init__.py`:
```python
from call_bot.features.manager_dialog.templates import ManagerDialogTemplates
# ...
Window(
    Format("{batch_header}", when="contacts"),
    Const(ManagerDialogTemplates.batch_empty(), when="is_empty"),  # ← problem: evaluated once
    # ...
)
```

**Important:** `Const()` evaluates once at dialog creation. For bilingual `batch_empty`, we need `Format("{batch_empty}")` too, and provide it from getter.

Updated approach for batch_list window:
- Getter returns `batch_header` and `batch_empty` text keys
- Window uses `Format("{batch_header}")` and `Format("{batch_empty}")`

**Step 2: Update `contact_card.py` — replace hardcoded button labels**

Replace:
```python
CALL_BUTTON = Url(text=Const("\U0001f4de Позвонить"), ...)
RESULT_BUTTON = SwitchTo(text=Const("\u270d\ufe0f Результат"), ...)
BACK_BUTTON = SwitchTo(text=Const("\u25c0\ufe0f К списку"), ...)
```

With:
```python
from call_bot.features.manager_dialog.templates import ManagerDialogTemplates

CALL_BUTTON = Url(text=Const(ManagerDialogTemplates.btn_call()), ...)
RESULT_BUTTON = SwitchTo(text=Const(ManagerDialogTemplates.btn_result()), ...)
BACK_BUTTON = SwitchTo(text=Const(ManagerDialogTemplates.btn_back()), ...)
```

Remove `from call_bot.templates.messages import ManagerTemplates` — replace with new import.

Replace `ManagerTemplates.contact_card(...)` → `ManagerDialogTemplates.contact_card(...)`.

**Step 3: Update `call_result.py` — replace hardcoded button labels and header**

Replace:
```python
REACHED_BUTTON = Button(text=Const("\u2705 Дозвонилась"), ...)
NOT_REACHED_BUTTON = Button(text=Const("\u274c Не дозвонилась"), ...)
RESULT_HEADER = Const("\u260e\ufe0f Результат звонка:")
```

With:
```python
from call_bot.features.manager_dialog.templates import ManagerDialogTemplates

REACHED_BUTTON = Button(text=Const(ManagerDialogTemplates.btn_reached()), ...)
NOT_REACHED_BUTTON = Button(text=Const(ManagerDialogTemplates.btn_not_reached()), ...)
RESULT_HEADER = Const(ManagerDialogTemplates.result_header())
```

**Step 4: Update `batch_list.py` — add template data to getter**

Add to `batch_list_getter_impl`:
```python
from call_bot.features.manager_dialog.templates import ManagerDialogTemplates
```

In the non-empty return dict, add:
```python
"batch_header": ManagerDialogTemplates.batch_header(count=len(items)),
```

In the empty/exhausted return dict, add:
```python
"batch_empty": ManagerDialogTemplates.batch_empty(),
```

**Step 5: Update `__init__.py` — use Format for both header and empty**

```python
Window(
    Format("{batch_header}", when="contacts"),
    Format("{batch_empty}", when="is_empty"),
    batch_list_select,
    getter=batch_list_getter,
    state=ManagerSG.batch_list,
),
```

Remove `from call_bot.templates.messages import ManagerTemplates`.

**Step 6: Run existing tests to verify nothing broke**

Run: `pytest tests/ -v`
Expected: All existing tests PASS. Scenario tests (`test_manager_flow.py`) verify the full flow still works.

**Step 7: Commit**

```bash
git add call_bot/features/manager_dialog/
git commit -m "refactor(manager_dialog): wire bilingual ManagerDialogTemplates into dialog"
```

---

## Task 4: Create `features/admin_upload/templates.py` (Russian-only)

**Files:**
- Create: `call_bot/features/admin_upload/templates.py`
- Test: `tests/features/admin_upload/test_templates.py`

**Step 1: Write the failing tests**

```python
"""Tests for admin upload templates."""

import dataclasses

from call_bot.features.admin_upload.templates import AdminUploadTemplates


class TestAdminUploadTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(AdminUploadTemplates)
        assert AdminUploadTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_request_csv_file(self) -> None:
        result = AdminUploadTemplates.request_csv_file()
        assert isinstance(result, str)
        assert "CSV" in result or "csv" in result.lower()

    def test_import_result(self) -> None:
        result = AdminUploadTemplates.import_result(total=100, imported=80, skipped=20)
        assert "80" in result
        assert "100" in result

    def test_import_result_no_skipped(self) -> None:
        result = AdminUploadTemplates.import_result(total=50, imported=50, skipped=0)
        assert "50" in result
        assert "Уже в базе" not in result

    def test_import_error(self) -> None:
        result = AdminUploadTemplates.import_error("bad format")
        assert "bad format" in result

    def test_invalid_file(self) -> None:
        result = AdminUploadTemplates.invalid_file()
        assert ".csv" in result
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/admin_upload/test_templates.py -v`
Expected: FAIL — `ModuleNotFoundError`

**Step 3: Write implementation**

Create `tests/features/admin_upload/__init__.py` (empty).

```python
"""Admin upload templates — Russian-only (owner feature in topic)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AdminUploadTemplates:
    """Owner-facing texts for CSV upload flow. Always Russian."""

    @staticmethod
    def request_csv_file() -> str:
        return "\U0001f4c1 Отправьте CSV файл с контактами.\nОбязательная колонка: phone"

    @staticmethod
    def import_result(*, total: int, imported: int, skipped: int) -> str:
        lines = [f"\u2705 Импорт: {imported} из {total}"]
        if skipped:
            lines.append(f"\u23ed Уже в базе: {skipped}")
        return "\n".join(lines)

    @staticmethod
    def import_error(message: str) -> str:
        return f"\u274c Ошибка импорта: {message}"

    @staticmethod
    def invalid_file() -> str:
        return "\u26a0\ufe0f Отправьте файл в формате .csv"
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/admin_upload/test_templates.py -v`
Expected: PASS

**Step 5: Wire into `features/admin_upload/__init__.py`**

Replace:
```python
from call_bot.templates.messages import AdminTemplates
```
With:
```python
from call_bot.features.admin_upload.templates import AdminUploadTemplates
```

Replace all `AdminTemplates.` → `AdminUploadTemplates.` (4 occurrences: lines 51, 64, 82-88, 105).

**Step 6: Run all tests**

Run: `pytest tests/ -v`
Expected: PASS

**Step 7: Commit**

```bash
git add call_bot/features/admin_upload/templates.py tests/features/admin_upload/
git add call_bot/features/admin_upload/__init__.py
git commit -m "refactor(admin_upload): extract AdminUploadTemplates per-feature"
```

---

## Task 5: Create `features/manager_start/templates.py` (bilingual)

**Files:**
- Create: `call_bot/features/manager_start/templates.py`
- Test: `tests/features/manager_start/test_templates.py`

**Step 1: Write the failing tests**

Note: `manager_start` currently just launches the dialog on `/start` — no custom templates yet. The architecture plan says it needs: instruction text, button labels ("Тушундим", "Рўйхат олиш"). These will be used in Phase 15 (manager flow rework). For now, create the template module with placeholder methods that Phase 15 will expand.

```python
"""Tests for trainee start templates."""

import dataclasses
from unittest.mock import patch

from call_bot.features.manager_start.templates import ManagerStartTemplates


class TestManagerStartTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(ManagerStartTemplates)
        assert ManagerStartTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_instruction_ru(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            result = ManagerStartTemplates.instruction()
            assert isinstance(result, str)
            assert len(result) > 0

    def test_instruction_uz(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "uz"
            result = ManagerStartTemplates.instruction()
            assert isinstance(result, str)
            assert len(result) > 0

    def test_instruction_ru_differs_from_uz(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            ru = ManagerStartTemplates.instruction()
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "uz"
            uz = ManagerStartTemplates.instruction()
        assert ru != uz
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/features/manager_start/test_templates.py -v`
Expected: FAIL

**Step 3: Write implementation**

Create `tests/features/manager_start/__init__.py` (empty).

```python
"""Manager start templates — bilingual instruction text."""

from dataclasses import dataclass

from call_bot.i18n import _t


@dataclass(frozen=True, slots=True)
class ManagerStartTemplates:
    """Texts for /start flow. Bilingual via _t()."""

    @staticmethod
    def instruction() -> str:
        return _t(
            ru=(
                "Добро пожаловать! Нажмите кнопку ниже, "
                "чтобы получить список контактов для обзвона."
            ),
            uz=(
                "Xush kelibsiz! Qo'ng'iroq uchun kontaktlar "
                "ro'yxatini olish uchun quyidagi tugmani bosing."
            ),
        )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/features/manager_start/test_templates.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/features/manager_start/templates.py tests/features/manager_start/
git commit -m "feat(manager_start): add bilingual ManagerStartTemplates"
```

---

## Task 6: Create `templates/bot_description.py` (lifecycle texts)

**Files:**
- Create: `call_bot/templates/bot_description.py`
- Test: `tests/templates/test_bot_description.py`

**Step 1: Write the failing tests**

```python
"""Tests for bot description lifecycle templates."""

import dataclasses
from unittest.mock import patch

from call_bot.templates.bot_description import BotDescriptionTemplates


class TestBotDescriptionTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(BotDescriptionTemplates)
        assert BotDescriptionTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_bot_description_ru(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            result = BotDescriptionTemplates.bot_description()
            assert isinstance(result, str)
            assert len(result) > 0

    def test_bot_description_uz(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "uz"
            result = BotDescriptionTemplates.bot_description()
            assert isinstance(result, str)
            assert len(result) > 0

    def test_cmd_start_description_ru(self) -> None:
        with patch("call_bot.i18n.get_settings") as mock:
            mock.return_value.bot_lang = "ru"
            result = BotDescriptionTemplates.cmd_start()
            assert isinstance(result, str)
            assert len(result) > 0
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/templates/test_bot_description.py -v`
Expected: FAIL

**Step 3: Write implementation**

```python
"""Bot description and command texts — lifecycle, not feature-specific."""

from dataclasses import dataclass

from call_bot.i18n import _t


@dataclass(frozen=True, slots=True)
class BotDescriptionTemplates:
    """Texts for set_my_description, set_my_commands. Bilingual via _t()."""

    @staticmethod
    def bot_description() -> str:
        return _t(
            ru="Бот для обзвона контактов",
            uz="Kontaktlarga qo'ng'iroq qilish uchun bot",
        )

    @staticmethod
    def cmd_start() -> str:
        return _t(
            ru="Начать работу",
            uz="Ishni boshlash",
        )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/templates/test_bot_description.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add call_bot/templates/bot_description.py tests/templates/test_bot_description.py
git commit -m "feat(templates): add BotDescriptionTemplates for lifecycle texts"
```

---

## Task 7: Delete old `templates/messages.py` and update all imports

**Files:**
- Delete: `call_bot/templates/messages.py`
- Delete: `tests/templates/test_messages.py`
- Delete: `tests/templates/test_messages_hypothesis.py`
- Modify: any file still importing from `call_bot.templates.messages`

**Step 1: Verify no remaining imports of old module**

Run: `grep -r "from call_bot.templates.messages" call_bot/ tests/`

Expected: Zero results (already replaced in Tasks 3-4). If any remain, update them first.

**Step 2: Delete old files**

```bash
rm call_bot/templates/messages.py
rm tests/templates/test_messages.py
rm tests/templates/test_messages_hypothesis.py
```

**Step 3: Run full test suite**

Run: `pytest tests/ -v`
Expected: ALL PASS — no test references the old module.

**Step 4: Commit**

```bash
git rm call_bot/templates/messages.py tests/templates/test_messages.py tests/templates/test_messages_hypothesis.py
git commit -m "refactor: delete monolithic templates/messages.py (replaced by per-feature)"
```

---

## Task 8: Update scenario tests for bilingual awareness

**Files:**
- Modify: `tests/scenarios/test_manager_flow.py`

The scenario tests assert Russian strings (`"Контакты для обзвона"`, `"Результат звонка"`, `"Нет контактов"`, button texts). These still work because default `bot_lang=ru`. But we should verify the tests still pass and optionally add one uz-lang scenario.

**Step 1: Run scenario tests**

Run: `pytest tests/scenarios/test_manager_flow.py -v`
Expected: ALL PASS (default lang is `ru`, nothing changes)

**Step 2: Add property-based tests for new templates (replace deleted hypothesis tests)**

Create `tests/features/manager_dialog/test_templates_hypothesis.py`:

```python
"""Property-based tests for ManagerDialogTemplates."""

from unittest.mock import patch

from hypothesis import given, settings

from call_bot.features.manager_dialog.templates import ManagerDialogTemplates
from tests.strategies import (
    ages,
    blood_types,
    cesarean_counts,
    children_counts,
    cities,
    heights,
    names,
    phones,
    weights,
)


def _patch_ru():
    p = patch("call_bot.i18n.get_settings")
    mock = p.start()
    mock.return_value.bot_lang = "ru"
    return p


class TestContactCardProperties:
    @given(phone=phones)
    @settings(max_examples=50)
    def test_phone_always_present_in_card(self, phone: str) -> None:
        p = _patch_ru()
        try:
            result = ManagerDialogTemplates.contact_card(
                phone=phone,
                name=None,
                city=None,
                age=None,
                height=None,
                weight=None,
                children_count=None,
                cesarean_count=None,
                blood_type=None,
            )
            assert phone in result
        finally:
            p.stop()

    @given(
        phone=phones,
        name=names,
        city=cities,
        age=ages,
        height=heights,
        weight=weights,
        children_count=children_counts,
        cesarean_count=cesarean_counts,
        blood_type=blood_types,
    )
    @settings(max_examples=50)
    def test_card_never_crashes(
        self,
        phone: str,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: str | None,
        blood_type: str | None,
    ) -> None:
        p = _patch_ru()
        try:
            result = ManagerDialogTemplates.contact_card(
                phone=phone,
                name=name,
                city=city,
                age=age,
                height=height,
                weight=weight,
                children_count=children_count,
                cesarean_count=cesarean_count,
                blood_type=blood_type,
            )
            assert isinstance(result, str)
            assert len(result) > 0
        finally:
            p.stop()
```

**Step 3: Run all tests**

Run: `pytest tests/ -v`
Expected: ALL PASS

**Step 4: Commit**

```bash
git add tests/features/manager_dialog/test_templates_hypothesis.py
git commit -m "test: add property-based tests for ManagerDialogTemplates"
```

---

## Task 9: Update rules for Phase 12 completion

**Files:**
- Modify: `.claude/rules/development-plan.md` — mark Phase 12 as done
- Modify: `.claude/rules/templates.md` — add `_t()` documentation

**Step 1: Update development-plan.md**

Change Phase 12 status from `not started` → `done (<commit-hash>)`.

**Step 2: Update templates.md**

Rule 4 already mentions `_t()`, `_plural_ru()`, `_plural_uz()`. Verify it matches actual implementation. No changes needed if already accurate.

**Step 3: Final full test run**

Run: `pytest tests/ -v`
Expected: ALL PASS

**Step 4: Run post-work commands**

```
/lint
/test
/test-quality
/audit
/commit
/progress
```

---

## Summary

| Task | What | Files Created | Files Modified | Files Deleted |
|------|------|--------------|----------------|---------------|
| 1 | `i18n.py` | `call_bot/i18n.py`, `tests/test_i18n.py` | — | — |
| 2 | `ManagerDialogTemplates` | `features/manager_dialog/templates.py`, test | — | — |
| 3 | Wire into dialog | — | `__init__.py`, `contact_card.py`, `call_result.py`, `batch_list.py` | — |
| 4 | `AdminUploadTemplates` | `features/admin_upload/templates.py`, test | `features/admin_upload/__init__.py` | — |
| 5 | `ManagerStartTemplates` | `features/manager_start/templates.py`, test | — | — |
| 6 | `BotDescriptionTemplates` | `templates/bot_description.py`, test | — | — |
| 7 | Delete old module | — | — | `templates/messages.py`, 2 test files |
| 8 | Hypothesis tests | `test_templates_hypothesis.py` | — | — |
| 9 | Rules + post-work | — | `development-plan.md` | — |
