# Phase A — Потенциальные: card + normalizer fixes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax. Subagents are FORBIDDEN during Execute (per `.claude/rules/development-plan.md`).

**Goal:** Fix 7 card-rendering / normalizer bugs in the потенциальные pipeline (Bug 9 also touches the обзвон card), with NO DB migration and NO webapp changes.

**Architecture:** Pure render/handler/template/FSM fixes plus one small shared-`libs/` extraction (Bug 9) and one service-signature extension (Bug 3 treatment-cancel calendar). Modular monolith, layered modules, Dishka DI — all unchanged. No new abstractions beyond two free functions (`active_circle`, `format_anketa_block`/`format_bmi_line`).

**Tech Stack:** Python 3.13, aiogram 3.x (FSM, CallbackAnswerMiddleware, content-filter), Dishka, structlog, pytest-asyncio + MockTelegramBot, hypothesis-style edge tests.

**Design:** `docs/plans/2026-06-02-phaseA-card-normalizer-design.md` (self-contained, code-verified).

---

## Read before executing — audit trail (per `.claude/rules/development-plan.md`)

Skills READ in main context (Plan step), one-line why:
- `telegram-features` — Bug 7 needs the `CallbackAnswerMiddleware(pre=True)` / `answerCallbackQuery` timing rules; Bug 8 touches FSM states + content-filter ordering; Bug 5 touches fire-and-forget renders.
- `error-handling-patterns` — Bug 5 replaces `assert` with a graceful None-safe fallback (no silent fire-and-forget death); Bug 8 keeps the normalizer error branches intact.
- `python-testing-strategies` — every task is TDD (AsyncMock at boundary, factory fixtures, MockTelegramBot for handler tests).
- `test-quality` — drift-lock tests (Bug 5/6/8) + edge coverage (BMI thresholds 18/33, circle colours 🟡/🟠 vs carryover).
- `structured-logging` — Bug 5's graceful fallback must `logger.warning` (keep behavioural capture); no PII rule has the project carve-out (names/phones logged in full).
- `mock-telegram-server` — Bug 7 asserts `answerCallbackQuery` via the request tracker; Bug 8 asserts content-filter replies via `MockTelegramBot`.
- `python-layered-architecture` — Bug 9 places the shared anketa block in `libs/templates/` (used by 2 projects → no cross-project import).
- `python-design-patterns` — Bug 6 `active_circle` and Bug 9 `format_anketa_block` are free functions (function-first); no class hierarchy.
- `python-idioms` — new helper/template code style (guard clauses, `is not None` vs truthiness for `0`-is-valid fields).

Skills SKIPPED, one-line proof:
- `python-performance` — no hot loop / data-structure choice; renders are O(1) string building.
- `postgres-patterns` — design mandates NO migration; Bug 3 treatment-cancel only threads a `cancel_date` into an existing event-write path (mirrors `cancel_analyses_no_show`), no new SQL/index/schema.
- `fastapi-patterns` — no API routes (webapp explicitly out of scope, Phase B).
- `docker-patterns`, `docker-networking-images` — no container/compose changes.
- `redis-patterns` — Bug 8 adds aiogram FSM `State()`s via `RedisStorage` abstraction; no redis-py repo code.
- `async-python-patterns` — reuses the existing `fire_and_forget_*` render infra unchanged; no new task-lifecycle / cancellation / timeout code.

---

## Three design gaps found during planning (read FIRST)

1. **`track_b/dispatcher.py::handle_analyses_entry` is DEAD and must be deleted (Bug 4 scope expansion).** The main card's Track-B button uses `CardAction.ANALYSES_MENU` (`render/main_card.py:329`) → the S32 submenu. `CardAction.ANALYSES` (→ `handle_analyses_entry`, called from `handlers/card.py:343`) has NO button in any keyboard → unreachable. It also renders the 3 Bug-5 sub-cards with `state=track_b` and contains a second copy of the dead result branch. Since Bug 5 changes those render signatures, this file would break — so Bug 4 deletes it + the `card.py` ANALYSES branch. Verify-before-delete step is in Task 5.

2. **`cancel_treatment_not_treated` has NO `cancel_date` parameter (Bug 3 treatment-cancel).** Adding the calendar stage requires extending the protocol + service impl to accept and persist `cancel_date`, mirroring `cancel_analyses_no_show`. This is a service-layer change (no schema change — `closed_at`/event payload only). Task 9b.

3. **The design's Bug 7 step "Remove `@flags.callback_answer(pre=False)`" is UNSAFE — do NOT do it.** The global middleware is `CallbackAnswerMiddleware(pre=True)` (`main.py::create_dp`). Removing the per-handler `pre=False` flag reverts to `pre=True` → the callback is auto-answered BEFORE the handler → an explicit `cb.answer(...)` then raises `CallbackAnswerException`. Correct fix: KEEP `@flags.callback_answer(pre=False)`, call `await cb.answer(text, show_alert=True)` before the repost, then `callback_answer.disable()` to suppress the deferred duplicate. Task 7 uses this.

---

## File map

**Bug 6 — active circle colour**
- Modify: `potential/features/potential_pipeline/render/track_line.py` (add `active_circle`).
- Modify: `render/sub_period.py:47`, `render/sub_other.py:52`, `render/sub_dif.py:52`, `render/sub_final_new.py:52` (→ `active_circle`).
- (sub_analyses_waiting + sub_treatment circles handled in Task 6.)
- Test: `tests/potential/features/potential_pipeline/render/test_active_circle.py` (new), `test_sub_cards_active_circle_drift.py` (new drift-lock).

**Bug 9 — unified anketa block**
- Create: `libs/templates/anketa_block.py` (`format_anketa_block`, `format_bmi_line`).
- Delete: `potential/features/potential_pipeline/render/bmi.py` (moved to libs).
- Modify: `call_bot/features/trainee/templates/contact_card.py` (`contact_card` delegates).
- Modify: `potential/features/potential_pipeline/render/header.py` (`build_main_card_header` delegates; drop `_age_city_line`/`_blood_cesarean_children_line`/`format_bmi` import for the MAIN card path; `build_subcard_header` UNCHANGED).
- Test: `tests/libs/templates/test_anketa_block.py` (new), `tests/.../test_anketa_block_drift.py` (new).

**Bug 4 — delete dead result screen + dead dispatcher**
- Delete: `render/sub_analyses_result.py`, `handlers/track_b/analyses_result_reschedule_flow.py`, `handlers/track_b/dispatcher.py`.
- Modify: `handlers/card.py` (delete the `CardAction.ANALYSES` branch + lazy imports), `handlers/__init__.py` (drop `AnalysesResultRescheduleSG` import + `_TEXT_INPUT_GROUPS` entry + `create_analyses_result_reschedule_router` import/include), `callbacks.py` (drop `TrackBSubAction.RESULT_RESCHEDULE`), `templates/analysis_templates.py` (drop `SubAnalysesResultTemplates`), `tests/mock_server/client.py` (drop `sub_analyses_result` from `_drain_all_renders`).
- Delete tests: `tests/.../test_sub_analyses_result_render.py`; prune `sub_analyses_result` refs from `test_sub_cards_use_universal_header.py`, `test_no_hint_lines.py`, `test_no_relative_date_phrasing.py`, `test_dispatcher.py`.

**Bug 5 — Track-B sub-cards read own per-stage fold**
- Modify: `render/sub_analyses_waiting.py`, `render/sub_treatment.py`, `render/sub_donor_verdict.py` (drop `state` param; read `card.analyses`/`card.treatment`/`card.doctor_2nd`; graceful None fallback).
- Modify all live callers (drop `state=...` kwarg): `handlers/track_b/submenu_handler.py`, `analyses_cancel_flow.py`, `analyses_submit.py`, `analyses_reschedule_flow.py`, `treatment_cancel_flow.py`, `treatment_prolong_flow.py`, `treatment_done_picker.py`, `donor_verdict_ok.py`, `donor_verdict_rejected_flow.py`.
- Test: `tests/.../render/test_subcards_no_track_b_drift.py` (new), update the 3 renders' existing unit tests.

**Bug 7 — success popup on return / archive**
- Modify: `handlers/callback/return_flow.py` (`on_confirm_yes` + `_return_and_render`), `handlers/archive/archive_flow.py` (`on_confirm_yes` + `_archive_and_render`).
- Test: new handler tests asserting `answerCallbackQuery(show_alert=True)` fires before the source-message delete.

**Bug 8 — split waiting_normalizing busy state**
- Modify (add `waiting_normalizing = State()`): the 20 SGs across `handlers/track_a/*`, `handlers/track_b/*`, `handlers/track_c/states.py`, `handlers/track_c/other_reschedule_picker.py`, `handlers/track_d/states.py`, `handlers/archive/archive_flow.py`, `handlers/callback/return_flow.py`.
- Modify: `libs/flows/text_input_cli.py` (state transitions), `handlers/__init__.py::_register_text_states`.
- Test: `tests/libs/middleware/test_content_filter_drift.py` (update counts + walk).

**Bug 3 — per-action prompt texts**
- Modify: per-flow configs + per-track templates (`templates/track_c.py`, `period_templates.py`, `analysis_templates.py`, `doctor_1st_templates.py`, `track_d.py`, `archive_flow.py` templates, `callback_flow.py`) + each flow file's `prompt_text` / calendar `title_text`.
- Bug 3b (treatment-cancel calendar): `handlers/track_b/treatment_cancel_flow.py`, `potential/services/protocols.py` + the `TreatmentCanceller` impl (`cancel_date` param).
- Delete: `tests/.../test_unified_prompt_drift.py`.

**FINAL task — spec sync** (manager + system PAIRs per design's "Specs to sync" table).

---

## Task ordering rationale

Independent foundations first (Bug 6 helper, Bug 9 libs block), then the coupled Track-B cluster in the safe order **Bug 4 (delete dead) → Bug 5+6 (migrate survivors)** so the signature change in Bug 5 never has to touch dead callers. Bug 7 / Bug 8 / Bug 3 are independent and follow. Spec sync is last.

Run after every task: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s) — must stay green. Commit after each task.

---

## Task 1: Bug 6 — `active_circle` helper

**Files:**
- Modify: `potential/features/potential_pipeline/render/track_line.py`
- Test: `tests/potential/features/potential_pipeline/render/test_active_circle.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/potential/features/potential_pipeline/render/test_active_circle.py
from datetime import date

from potential.features.potential_pipeline.render.track_line import active_circle


def test_active_circle_upcoming_is_yellow() -> None:
    today = date(2026, 6, 2)
    assert active_circle(date(2026, 6, 5), today) == "🟡"


def test_active_circle_today_is_yellow() -> None:
    today = date(2026, 6, 2)
    assert active_circle(today, today) == "🟡"


def test_active_circle_overdue_is_orange() -> None:
    today = date(2026, 6, 2)
    assert active_circle(date(2026, 5, 30), today) == "🟠"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/render/test_active_circle.py -v`
Expected: FAIL — `ImportError: cannot import name 'active_circle'`.

- [ ] **Step 3: Add the helper next to `status_circle`**

In `render/track_line.py`, directly after `status_circle` (after line 35):

```python
def active_circle(due: date, today: date) -> str:
    """Circle for an ACTIVE stage sub-card: 🟡 upcoming / 🟠 overdue.

    Never 🟢/❌ — an active stage has no closing reason. This is exactly the
    `prev_close is None` branch of `status_circle`, named so a closing reason
    can never reach an active circle by construction (Bug 6).
    """
    return "🟡" if due >= today else "🟠"
```

Do NOT modify `status_circle` — closed LIST lines legitimately pass `prev_close`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/potential/features/potential_pipeline/render/test_active_circle.py -v`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/track_line.py tests/potential/features/potential_pipeline/render/test_active_circle.py
git commit -m "feat(potential): add active_circle helper (Bug 6)"
```

---

## Task 2: Bug 6 — point sub_period / sub_other / sub_dif / sub_final_new at `active_circle`

**Files:**
- Modify: `render/sub_period.py:47`, `render/sub_other.py:52`, `render/sub_dif.py:52`, `render/sub_final_new.py:52` (+ their `from ...track_line import status_circle` → `active_circle`)
- Test: `tests/potential/features/potential_pipeline/render/test_sub_card_active_circle.py`

> Note: `sub_analyses_waiting` and `sub_treatment` circles are migrated in Task 6 (combined with their Bug-5 fold migration). `sub_donor_verdict` has no date circle. `sub_doctor_1st` already calls `status_circle(d, now)` with no `prev_close` and is NOT in the 6 fix sites — leave it.

- [ ] **Step 1: Write the failing test** (carried `prev_close` must NOT force 🟢/❌)

```python
# tests/potential/features/potential_pipeline/render/test_sub_card_active_circle.py
from datetime import date

from potential.features.potential_pipeline.render.sub_period import build_sub_period_text
from potential.features.potential_pipeline.render.sub_other import build_sub_other_text
from potential.models.track_state import OtherTrackState, PeriodState
from potential.models.period_enums import PeriodKind
from potential.models.enums import TrackStateKind
# Use the project's existing card factory; import the same helper the other
# render tests use (grep tests/potential/.../render/ for make_card / a PotentialCardData
# factory and reuse it here — do NOT hand-build PotentialCardData).


def _today() -> date:
    return date(2026, 6, 2)


def test_active_period_upcoming_with_carried_success_is_yellow(make_pot_card) -> None:
    # period is ACTIVE/waiting, but carries prev_close_reason="period_started"
    # from a finished prior cycle. Must render 🟡 (upcoming), NOT 🟢.
    card = make_pot_card()
    state = PeriodState(
        kind=PeriodKind.WAITING,
        expected=date(2026, 6, 10),
        prev_close_reason="period_started",
    )
    text = build_sub_period_text(card=card, state=state, now=_today())
    assert "🟡" in text
    assert "🟢" not in text


def test_active_other_overdue_with_carried_negative_is_orange(make_pot_card) -> None:
    card = make_pot_card()
    state = OtherTrackState(
        kind=TrackStateKind.OTHER_ACTIVE,
        end_date=date(2026, 5, 30),
        prev_close_reason="other_cancelled",
    )
    text = build_sub_other_text(card=card, state=state, now=_today())
    assert "🟠" in text
    assert "❌" not in text
```

> Before writing: run `rg -n "make_pot_card|PotentialCardData\(" tests/potential/features/potential_pipeline/render/` to find the existing card factory fixture name and the correct `PeriodKind`/`TrackStateKind` enum members; adjust imports/kwargs to match. If no fixture exists, build the minimal `PotentialCardData` exactly as a sibling render test does.

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/render/test_sub_card_active_circle.py -v`
Expected: FAIL — current code returns 🟢/❌ (carryover bug).

- [ ] **Step 3: Swap each call to `active_circle` (drop the 3rd arg)**

In each file, change the import and the one call:

`render/sub_period.py:47`
```python
circle = active_circle(state.expected, now)
```
`render/sub_other.py:52`
```python
circle = active_circle(state.end_date, now)
```
`render/sub_dif.py:52`
```python
circle = active_circle(d.dif_date, now)
```
`render/sub_final_new.py:52`
```python
circle = active_circle(d.flight_date, now)
```
And in each, change `from potential.features.potential_pipeline.render.track_line import status_circle` → `import active_circle`.

> `sub_period`/`sub_other` already `assert state.expected/end_date is not None` before the circle; `sub_dif`/`sub_final_new` guard with `if d.dif_date:`/`if d.flight_date:`. Keep those guards as-is — `active_circle` requires a non-None `date`.

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/potential/features/potential_pipeline/render/test_sub_card_active_circle.py -v`
Expected: PASS.

- [ ] **Step 5: Run the full potential render suite for regressions**

Run: `pytest tests/potential/features/potential_pipeline/render/ -q`
Expected: PASS (fix any sibling test that asserted the old 🟢-carryover behaviour — those assertions encoded the bug; update them to expect 🟡/🟠).

- [ ] **Step 6: Commit**

```bash
git add potential/features/potential_pipeline/render/sub_period.py potential/features/potential_pipeline/render/sub_other.py potential/features/potential_pipeline/render/sub_dif.py potential/features/potential_pipeline/render/sub_final_new.py tests/potential/features/potential_pipeline/render/test_sub_card_active_circle.py
git commit -m "fix(potential): active stage circles use active_circle (Bug 6, 4 sub-cards)"
```

---

## Task 3: Bug 9 — shared `format_bmi_line` + `format_anketa_block` in `libs/`

**Files:**
- Create: `libs/templates/anketa_block.py`
- Test: `tests/libs/templates/test_anketa_block.py`

**Decision recorded (resolve a design ambiguity):** the unified block uses обзвон's value-display helpers — `_city_display` and `_blood_type_display` from `libs.i18n`. The потенциальные card currently shows blood as `III(+)` (local map in `header.py::_format_blood_type`); after unification it shows the stored form (`III+`) via `_blood_type_display`. This is a deliberate "обзвон style" change — record it in the spec-sync (Final task). If the owner wants `III(+)` kept, move that `_BLOOD_DISPLAY` map into `libs.i18n._blood_type_display` instead (single source) — but default is `_blood_type_display` as-is.

- [ ] **Step 1: Write the failing test**

```python
# tests/libs/templates/test_anketa_block.py
from libs.i18n import _lang_var
from libs.templates.anketa_block import format_anketa_block, format_bmi_line


def test_bmi_underweight_shows_gain_no_exclamation() -> None:
    line = format_bmi_line(170, 45)  # bmi ≈ 15.6 < 18
    assert line.startswith("📊 ИМТ: ")
    assert "⬆️ +" in line and "кг" in line
    assert "!" not in line and "❗" not in line


def test_bmi_overweight_shows_lose() -> None:
    line = format_bmi_line(150, 90)  # bmi = 40 > 33
    assert "⬇️ −" in line and "!" not in line


def test_bmi_normal_has_no_suffix() -> None:
    line = format_bmi_line(170, 65)  # bmi ≈ 22.5
    assert line == "📊 ИМТ: 22.5"


def test_bmi_missing_height_or_weight_is_empty() -> None:
    assert format_bmi_line(None, 60) == ""
    assert format_bmi_line(170, None) == ""
    assert format_bmi_line(0, 60) == ""


def test_anketa_zero_children_is_shown_none_is_omitted() -> None:
    block = format_anketa_block(
        title="📋 Анкета",
        name="Аня",
        city=None,
        age=None,
        height=None,
        weight=None,
        children_count=0,
        cesarean_count=None,
        blood_type=None,
        phones=[],
    )
    assert "👶" in block and ": 0" in block        # 0 shown
    assert "🏥" not in block                        # cesarean None omitted
    assert "🎂" not in block                        # age None omitted


def test_anketa_uz_branch_labels() -> None:
    _lang_var.set("uz")
    try:
        block = format_anketa_block(
            title="📋 Anketa", name=None, city=None, age=23,
            height=None, weight=None, children_count=None,
            cesarean_count=None, blood_type=None, phones=[],
        )
        assert "Yosh: 23" in block
    finally:
        _lang_var.set("ru")
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/libs/templates/test_anketa_block.py -v`
Expected: FAIL — module does not exist.

- [ ] **Step 3: Write `libs/templates/anketa_block.py`**

```python
"""Shared contact-anketa block for Обзвон + Потенциальные main cards (Bug 9).

Label-per-line (обзвон style), phone block on top, standalone BMI line.
A field's line is rendered only when its value `is not None` (0 IS shown).
"""

from __future__ import annotations

from typing import Final

from libs.i18n import _blood_type_display, _city_display, _t
from libs.models.contact_phone import ContactPhone
from libs.templates.phone_block import format_phone_block

_NORMAL_MIN: Final[float] = 18
_NORMAL_MAX: Final[float] = 33


def format_bmi_line(height_cm: int | None, weight_kg: int | None) -> str:
    """Standalone `📊 ИМТ: X` line. Suffix ⬆️/⬇️ only when out of [18, 33].

    No «!». Empty string when height or weight is missing/zero.
    """
    if not height_cm or not weight_kg:
        return ""
    height_m = height_cm / 100
    bmi = weight_kg / (height_m * height_m)
    kg = _t(ru="кг", uz="kg")
    if bmi < _NORMAL_MIN:
        delta = round(_NORMAL_MIN * height_m * height_m - weight_kg)
        return f"📊 ИМТ: {bmi:.1f} ⬆️ +{delta} {kg}"
    if bmi > _NORMAL_MAX:
        delta = round(weight_kg - _NORMAL_MAX * height_m * height_m)
        return f"📊 ИМТ: {bmi:.1f} ⬇️ −{delta} {kg}"
    return f"📊 ИМТ: {bmi:.1f}"


def format_anketa_block(
    *,
    title: str,
    name: str | None,
    city: str | None,
    age: int | None,
    height: int | None,
    weight: int | None,
    children_count: int | None,
    cesarean_count: int | None,
    blood_type: str | None,
    phones: list[ContactPhone] | None,
) -> str:
    """Title + phone block + label-per-line anketa. Used by BOTH cards."""
    lines: list[str] = [title]
    block = format_phone_block(phones or [])
    if block:
        lines.append(block)
    if name is not None:
        lines.append(f"👤 {name}")
    if city is not None:
        lines.append(f"🏙 {_city_display(city)}")
    if age is not None:
        lines.append(f"🎂 {_t(ru='Возраст', uz='Yosh')}: {age}")
    if height is not None:
        lines.append(f"📏 {_t(ru='Рост', uz='Boʻy')}: {height} {_t(ru='см', uz='sm')}")
    if weight is not None:
        lines.append(f"⚖️ {_t(ru='Вес', uz='Vazn')}: {weight} {_t(ru='кг', uz='kg')}")
    bmi = format_bmi_line(height, weight)
    if bmi:
        lines.append(bmi)
    if children_count is not None:
        lines.append(f"👶 {_t(ru='Детей', uz='Bolalar')}: {children_count}")
    if cesarean_count is not None:
        lines.append(f"🏥 {_t(ru='Кесарево', uz='Kesarevo')}: {cesarean_count}")
    if blood_type is not None:
        lines.append(
            f"🩸 {_t(ru='Группа крови', uz='Qon guruhi')}: "
            f"{_blood_type_display(blood_type)}"
        )
    return "\n".join(lines)
```

> The UZ labels above are reused verbatim from the existing обзвон `contact_card.py` (`Bo'y` apostrophe matches that file's `_t(ru="Рост", uz="Bo'y")` — use the SAME apostrophe character as `contact_card.py` line 57; copy it exactly to avoid drift). Confirm by grepping `contact_card.py`.

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/libs/templates/test_anketa_block.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add libs/templates/anketa_block.py tests/libs/templates/test_anketa_block.py
git commit -m "feat(libs): shared format_anketa_block + format_bmi_line (Bug 9)"
```

---

## Task 4: Bug 9 — rewire both cards to the shared block; delete potential `bmi.py`

**Files:**
- Modify: `call_bot/features/trainee/templates/contact_card.py` (`contact_card`)
- Modify: `potential/features/potential_pipeline/render/header.py` (`build_main_card_header`)
- Delete: `potential/features/potential_pipeline/render/bmi.py`
- Test: `tests/.../test_anketa_block_drift.py` + update existing card tests

- [ ] **Step 1: Write the drift-lock + behaviour test**

```python
# tests/libs/templates/test_anketa_block_drift.py
from pathlib import Path


def test_both_cards_delegate_to_format_anketa_block() -> None:
    obzvon = Path("call_bot/features/trainee/templates/contact_card.py").read_text()
    pot = Path("potential/features/potential_pipeline/render/header.py").read_text()
    assert "format_anketa_block" in obzvon
    assert "format_anketa_block" in pot


def test_potential_bmi_module_deleted() -> None:
    assert not Path(
        "potential/features/potential_pipeline/render/bmi.py"
    ).exists(), "potential bmi.py moved to libs/templates/anketa_block.py"
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/libs/templates/test_anketa_block_drift.py -v`
Expected: FAIL (cards not yet delegating; bmi.py still present).

- [ ] **Step 3: Rewire обзвон `contact_card`**

In `call_bot/features/trainee/templates/contact_card.py`, replace the `contact_card` body (lines 30-71) so it delegates:

```python
    @staticmethod
    def contact_card(
        *,
        name: str | None,
        city: str | None,
        age: int | None,
        height: int | None,
        weight: int | None,
        children_count: int | None,
        cesarean_count: int | None,
        blood_type: str | None,
        phones: list[ContactPhone] | None = None,
    ) -> str:
        from libs.templates.anketa_block import format_anketa_block

        return format_anketa_block(
            title=_t(ru=_CARD_HEADER_RU, uz=_CARD_HEADER_UZ),
            name=name,
            city=city,
            age=age,
            height=height,
            weight=weight,
            children_count=children_count,
            cesarean_count=cesarean_count,
            blood_type=blood_type,
            phones=phones,
        )
```

Change the `cesarean_count` parameter type from `str | None` to `int | None` (it now passes through to `format_anketa_block`). Then in `call_bot/features/trainee/render_card.py:77-79`, pass the int directly:

```python
        cesarean_count=contact.cesarean_count,
```

Remove the now-unused `format_phone_block` import from `contact_card.py` if nothing else uses it (grep the file first). Keep `_blood_type_display`/`_city_display` imports only if still used elsewhere in the file — otherwise drop them.

> The обзвон card GAINS a BMI line (it had none before). This is intended (design Bug 9). Update any обзвон card test that asserted the exact full card text.

- [ ] **Step 4: Rewire потенциальные `build_main_card_header`**

In `render/header.py`, rewrite `build_main_card_header` to delegate, then append the program line:

```python
def build_main_card_header(
    card: PotentialCardData,
    *,
    program_type: str | None = None,
) -> str:
    from libs.templates.anketa_block import format_anketa_block

    contact = card.contact
    block = format_anketa_block(
        title=_t(ru="📋 Анкета", uz="📋 Anketa"),
        name=contact.name,
        city=contact.city,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=contact.cesarean_count,
        blood_type=contact.blood_type,
        phones=card.phones,
    )
    prog = _program_line(program_type, bold_label=True)
    if prog:
        return f"{block}\n\n{prog}"
    return block
```

Delete the now-unused helpers `_age_city_line` and `_blood_cesarean_children_line` and the `format_bmi` import (and `_format_blood_type`/`_BLOOD_DISPLAY` IF nothing else in the file uses them — `build_subcard_header` uses `_name_line` + `_age_city_line` + `_program_line`). **`build_subcard_header` MUST stay unchanged** — it still uses `_name_line` and `_age_city_line`, so KEEP those two helpers; only delete `_blood_cesarean_children_line` and the `format_bmi` import. Verify with `rg -n "_age_city_line|_name_line|_blood_cesarean_children_line|_format_blood_type|format_bmi" render/header.py`.

> Note: `build_main_card_header` previously used `_name_line` (bold `👩 {name}`) and combined `23 лет 📍 город`. The shared block uses plain `👤 {name}` + separate `🎂 Возраст:` / `🏙` lines (обзвон style) — this is the intended Bug-9 change. Update potential main-card tests accordingly.

- [ ] **Step 5: Delete `render/bmi.py`**

```bash
git rm potential/features/potential_pipeline/render/bmi.py
```
Grep for any other importer: `rg -n "render.bmi|import format_bmi" potential/ tests/` — there should be none after Step 4 (only `header.py` imported it). Fix/remove any straggler test that imported `format_bmi` (point it at `libs.templates.anketa_block.format_bmi_line`).

- [ ] **Step 6: Run targeted + full suite**

Run: `pytest tests/libs/templates/test_anketa_block_drift.py tests/call_bot/ tests/potential/features/potential_pipeline/render/ -q`
Expected: PASS (fix card-text assertions that encoded the old layouts).

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "refactor(libs): unify obzvon+potential anketa block; add BMI line to obzvon card (Bug 9)"
```

---

## Task 5: Bug 4 — delete the dead analyses-result screen + dead `handle_analyses_entry` dispatcher

**Files:** (see File map). This is dead-code removal — verify unreachability FIRST.

- [ ] **Step 1: Verify unreachability (no behaviour change)**

Run:
```bash
rg -n "RESULT_RESCHEDULE" potential/ tests/
rg -n "CardAction.ANALYSES\b" potential/ tests/      # word boundary, NOT ANALYSES_MENU
rg -n "PotCard\(action=CardAction.ANALYSES\)" potential/
rg -n "sub_analyses_result" potential/ tests/
```
Expected: `CardAction.ANALYSES` appears ONLY in the enum def (`callbacks.py:136`) + `handlers/card.py:331-354` + `handlers/track_b/dispatcher.py` (no keyboard builds `PotCard(action=CardAction.ANALYSES)`). `RESULT_RESCHEDULE` appears only in the dead flow + callbacks. If any LIVE keyboard builds `CardAction.ANALYSES`, STOP — the dispatcher is not dead; re-scope with the owner.

- [ ] **Step 2: Write the failing drift-lock test (dead symbols gone)**

```python
# tests/potential/features/potential_pipeline/handlers/track_b/test_dead_analyses_result_removed.py
from pathlib import Path

import pytest


def test_dead_modules_deleted() -> None:
    for rel in (
        "potential/features/potential_pipeline/render/sub_analyses_result.py",
        "potential/features/potential_pipeline/handlers/track_b/analyses_result_reschedule_flow.py",
        "potential/features/potential_pipeline/handlers/track_b/dispatcher.py",
    ):
        assert not Path(rel).exists(), f"{rel} must be deleted (Bug 4)"


def test_result_reschedule_callback_removed() -> None:
    from potential.features.potential_pipeline.callbacks import TrackBSubAction

    assert not hasattr(TrackBSubAction, "RESULT_RESCHEDULE")


def test_card_has_no_bare_analyses_action_branch() -> None:
    src = Path("potential/features/potential_pipeline/handlers/card.py").read_text()
    assert "handle_analyses_entry" not in src
```

- [ ] **Step 3: Run to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_b/test_dead_analyses_result_removed.py -v`
Expected: FAIL (files/symbols still present).

- [ ] **Step 4: Delete the dead files**

```bash
git rm potential/features/potential_pipeline/render/sub_analyses_result.py
git rm potential/features/potential_pipeline/handlers/track_b/analyses_result_reschedule_flow.py
git rm potential/features/potential_pipeline/handlers/track_b/dispatcher.py
git rm tests/potential/features/potential_pipeline/test_sub_analyses_result_render.py
```

- [ ] **Step 5: Remove references**

`handlers/card.py` — delete the entire `if action == CardAction.ANALYSES:` block (lines 331-354) including its 3 lazy imports.
> `enter_analyses_picker` / `enter_program_choice` are still used by `submenu_handler.on_analyses_stage` (its own lazy imports) — deleting card.py's branch does not affect them.

`handlers/__init__.py` —
- Remove the `analyses_result_reschedule_flow` import (lines 83-86).
- Remove `AnalysesResultRescheduleSG` from `_TEXT_INPUT_GROUPS` (line 209).
- Remove `parent.include_router(create_analyses_result_reschedule_router())` (line 314).

`callbacks.py` — remove `RESULT_RESCHEDULE` from `TrackBSubAction` (line ~221).

`templates/analysis_templates.py` — delete `SubAnalysesResultTemplates` (the whole class + its `btn_verdict_ok`/`btn_verdict_treatment`/`btn_verdict_rejected`/`btn_result_reschedule`). KEEP `SubDoctor1stTemplates` (the live doctor screen uses it) and `SubAnalysesWaitingTemplates`/`SubDonorVerdictTemplates`/`SubTreatmentTemplates`.

`tests/mock_server/client.py` — remove the `sub_analyses_result` import + its entry in `_drain_all_renders` (line ~63).

Prune `sub_analyses_result` references from: `tests/.../render/test_sub_cards_use_universal_header.py`, `test_no_hint_lines.py`, `templates/test_no_relative_date_phrasing.py`, `handlers/track_b/test_dispatcher.py` (this whole file tests the deleted dispatcher — delete it: `git rm tests/potential/features/potential_pipeline/handlers/track_b/test_dispatcher.py`). For the two render tests, delete only the `sub_analyses_result` blocks/imports, keep the rest.

> KEEP (shared with the live `🥼 1-й врач` screen, `sub_doctor_1st.py:76-81`): `verdict_ok.py`, `verdict_treatment_flow.py`, `verdict_rejected_flow.py`, `TrackBSubAction.VERDICT_OK/VERDICT_TREATMENT/VERDICT_REJECTED`, `TrackBSubAction.RESULT_BACK`, and their router registrations.

- [ ] **Step 6: Run to verify it passes + no broken imports**

Run: `pytest tests/potential/features/potential_pipeline/handlers/track_b/test_dead_analyses_result_removed.py -v`
Expected: PASS.

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS. Fix any import error from a missed reference. Confirm `grep -rn RESULT_RESCHEDULE potential/ tests/` returns nothing.

- [ ] **Step 7: Manual smoke check (mandatory)**

Confirm `🥼 1-й врач` still renders + its verdicts still fire: `rg -n "VERDICT_OK|VERDICT_TREATMENT|VERDICT_REJECTED|RESULT_BACK" potential/features/potential_pipeline/render/sub_doctor_1st.py potential/features/potential_pipeline/handlers/track_b/` — registrations intact.

- [ ] **Step 8: Commit**

```bash
git add -A
git commit -m "chore(potential): delete dead sub_analyses_result screen + dead handle_analyses_entry dispatcher (Bug 4)"
```

---

## Task 6: Bug 5 (+ Bug 6 for the 2 remaining circles) — Track-B sub-cards read their own per-stage fold

**Files:** the 3 renders + all live callers (see File map). After Task 5, the dead `dispatcher.py` and `analyses_result_reschedule_flow.py` callers are gone.

**Field mapping (verified):**
- `sub_analyses_waiting`: `card.analyses: AnalysesState` → `appointment_date`, `is_retake`, `full_ru`, `full_uz`. Circle → `active_circle(card.analyses.appointment_date, now)`.
- `sub_treatment`: `card.treatment: TreatmentState` → `treatment_end_date`, `full_ru`, `full_uz`. Circle → `active_circle(card.treatment.treatment_end_date, now)`.
- `sub_donor_verdict`: `card.doctor_2nd: Doctor2ndState` → use `scheduled_date` (the date the 2nd verdict is expected; `donor_verdict_at` is None until close — THAT is the empty-screen bug). No circle (unchanged: it shows `format_date_with_relative("🥼🥼", …, warn=True)` only). Drop the accordion `full_block` (Doctor2ndState ACTIVE has no full text — `donor_full_*` is set only on the rejected close), mirroring `sub_doctor_1st`'s body-only render.

- [ ] **Step 1: Write failing tests for the 3 renders reading their own fold**

```python
# tests/potential/features/potential_pipeline/render/test_subcards_read_own_fold.py
from datetime import date

from potential.features.potential_pipeline.render.sub_analyses_waiting import (
    build_sub_analyses_waiting_text,
)
from potential.features.potential_pipeline.render.sub_donor_verdict import (
    build_sub_donor_verdict_text,
)
from potential.features.potential_pipeline.render.sub_treatment import (
    build_sub_treatment_text,
)
from potential.models.analyses_state import AnalysesState
from potential.models.doctor_2nd_state import Doctor2ndState
from potential.models.treatment_state import TreatmentState
from potential.models.enums import TrackBStageKind
# Reuse the existing PotentialCardData factory (grep render tests). The key point:
# track_b is LEFT EMPTY/diverged; the per-stage fold carries the real data.


def _today() -> date:
    return date(2026, 6, 2)


def test_analyses_waiting_reads_card_analyses_not_track_b(make_pot_card) -> None:
    card = make_pot_card(
        analyses=AnalysesState(
            kind=TrackBStageKind.ACTIVE,
            appointment_date=date(2026, 6, 17),
            is_retake=True,
        ),
        # track_b stays default (appointment_date=None) — old code crashed here.
    )
    text = build_sub_analyses_waiting_text(card=card, now=_today())
    assert "🟡" in text          # upcoming, active_circle


def test_donor_verdict_reads_scheduled_date(make_pot_card) -> None:
    card = make_pot_card(
        doctor_2nd=Doctor2ndState(
            kind=TrackBStageKind.ACTIVE,
            scheduled_date=date(2026, 6, 20),
        ),
    )
    text = build_sub_donor_verdict_text(card=card, now=_today())
    assert "🥼🥼" in text         # date rendered, not header-only empty screen


def test_treatment_reads_card_treatment(make_pot_card) -> None:
    card = make_pot_card(
        treatment=TreatmentState(
            kind=TrackBStageKind.ACTIVE,
            treatment_end_date=date(2026, 6, 10),
            full_ru="лечение",
        ),
    )
    text = build_sub_treatment_text(card=card, now=_today())
    assert "🟡" in text


def test_analyses_waiting_none_date_is_graceful(make_pot_card) -> None:
    # missing date → safe placeholder, never AssertionError/crash
    card = make_pot_card(analyses=AnalysesState(kind=TrackBStageKind.ACTIVE))
    text = build_sub_analyses_waiting_text(card=card, now=_today())
    assert text  # no exception, header rendered
```

> Adjust `make_pot_card(...)` to the real factory signature. If the factory can't set per-stage folds, build `PotentialCardData(...)` directly with the needed `analyses=`/`treatment=`/`doctor_2nd=` kwargs (they are real fields, see `card_data.py:47-50`).

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/render/test_subcards_read_own_fold.py -v`
Expected: FAIL — current signatures require `state=` and read `track_b`.

- [ ] **Step 3: Rewrite `build_sub_analyses_waiting_text` + render fns**

`render/sub_analyses_waiting.py` — drop `state: AnalysisTrackState`; read `card.analyses`; use `active_circle`; graceful fallback:

```python
def build_sub_analyses_waiting_text(
    *,
    card: PotentialCardData,
    now: date,
    error_banner: str = "",
) -> str:
    a = card.analyses
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    if a.appointment_date is None:
        logger.warning(
            "sub_analyses_waiting_no_date",
            contact_id=card.contact.id,
            kind=a.kind.value,
        )
        return f"{header}\n\n🧪{error_banner}"
    circle = active_circle(a.appointment_date, now)
    body = f"{circle} {format_date_with_relative('🧪', a.appointment_date, now)}"
    full_block = format_full_text_block(full_ru=a.full_ru, full_uz=a.full_uz)
    return f"{header}\n\n{body}{full_block}{error_banner}"
```
Change imports: `from ...track_line import active_circle` (drop `status_circle`); drop `from potential.models.track_state import AnalysisTrackState` if unused. Remove `state` from `render_sub_analyses_waiting` and `fire_and_forget_sub_analyses_waiting_render` signatures + their internal forwards.

`render/sub_treatment.py` — same shape, read `card.treatment`:
```python
def build_sub_treatment_text(*, card: PotentialCardData, now: date, error_banner: str = "") -> str:
    t = card.treatment
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    if t.treatment_end_date is None:
        logger.warning("sub_treatment_no_date", contact_id=card.contact.id, kind=t.kind.value)
        return f"{header}\n\n🤒{error_banner}"
    circle = active_circle(t.treatment_end_date, now)
    body = f"{circle} {format_date_with_relative('🤒', t.treatment_end_date, now)}"
    full_block = format_full_text_block(full_ru=t.full_ru, full_uz=t.full_uz)
    if full_block:
        body = f"{body}\n{full_block}"
    return f"{header}\n\n{body}{error_banner}"
```
Drop `state` from the render + fire-and-forget signatures.

`render/sub_donor_verdict.py` — read `card.doctor_2nd.scheduled_date`; graceful body fallback; drop `full_block`:
```python
def build_sub_donor_verdict_text(*, card: PotentialCardData, now: date | None = None, error_banner: str = "") -> str:
    if now is None:
        now = business_today()
    program_type = compute_effective_program(card.contact, card.events)
    header = build_subcard_header(card, program_type=program_type)
    d = card.doctor_2nd.scheduled_date
    if d is None:
        logger.warning("sub_donor_verdict_no_date", contact_id=card.contact.id, kind=card.doctor_2nd.kind.value)
        return f"{header}\n\n🥼🥼{error_banner}"
    body = format_date_with_relative("🥼🥼", d, now, warn=True)
    return f"{header}\n\n{body}{error_banner}"
```
Drop `state` from render + fire-and-forget signatures; drop the `AnalysisTrackState` import + `format_full_text_block` import if now unused.

- [ ] **Step 4: Update every live caller (drop the `state=` kwarg)**

For each call site below, delete the `state=track_b,` / `state=card.track_b,` argument (the render now reads `card.<fold>` internally). The `card=card` arg stays.

| File | Line(s) |
|---|---|
| `handlers/track_b/submenu_handler.py` | `on_analyses_stage` (the `card.analyses.kind == ACTIVE` branch — see Step 5), `on_treatment_stage:325`, `on_doctor_2nd_stage:408` |
| `handlers/track_b/analyses_cancel_flow.py` | `:181` (stage1_cancel), `:298` (stage2_cancel) |
| `handlers/track_b/analyses_submit.py` | `:213` |
| `handlers/track_b/analyses_reschedule_flow.py` | `:155`, `:258` |
| `handlers/track_b/treatment_cancel_flow.py` | `:178` (on_cancel) |
| `handlers/track_b/treatment_prolong_flow.py` | `:166`, `:276` |
| `handlers/track_b/treatment_done_picker.py` | `:204` |
| `handlers/track_b/donor_verdict_rejected_flow.py` | `:183`, `:304` |

`donor_verdict_ok.py` (special — injected `Callable`): the module aliases `fire_and_forget_sub_donor_verdict_render` as a default param `_fire_sub_render_default` and calls it at `:195` with `state=...`. Drop `state=` from that call (`:195`) AND from the `Callable[...]` type annotation (`:181`) so the type matches the new signature. Update `tests/.../test_donor_verdict_ok.py:177` (it injects `fire_and_forget_sub_donor_verdict_render=fire_render`) — its fake must accept the new (no-`state`) kwargs.

- [ ] **Step 5: Combined Bug 4 + Bug 5 edit in `submenu_handler.on_analyses_stage`**

Replace the `if card.analyses.kind == TrackBStageKind.ACTIVE:` block (lines 184-206) with the unconditional waiting render (the `submitted_at→result` branch was deleted in Task 5; the `sub_analyses_result` import at lines 27-29 must also be removed now):

```python
        if card.analyses.kind == TrackBStageKind.ACTIVE:
            fire_and_forget_sub_analyses_waiting_render(
                cb.bot,
                telegram_id,
                card=card,
                msg_id=msg_id,
            )
            logger.info(
                "submenu_analyses_sub_card",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
```
Also drop the now-dead `track_b = card.track_b` local in `on_analyses_stage`, `on_treatment_stage`, `on_doctor_2nd_stage` if it has no remaining use (grep each handler).

- [ ] **Step 6: Write the drift-lock test (no sub-card render reads `track_b`; active_circle used)**

```python
# tests/potential/features/potential_pipeline/render/test_subcards_no_track_b_drift.py
from pathlib import Path

import pytest

_RENDER = "potential/features/potential_pipeline/render"

_OWN_FOLD_RENDERS = (
    "sub_analyses_waiting.py",
    "sub_treatment.py",
    "sub_donor_verdict.py",
)
_ACTIVE_CIRCLE_RENDERS = (
    "sub_analyses_waiting.py",
    "sub_period.py",
    "sub_other.py",
    "sub_treatment.py",
    "sub_dif.py",
    "sub_final_new.py",
)


@pytest.mark.parametrize("fname", _OWN_FOLD_RENDERS)
def test_track_b_subcards_do_not_read_track_b(fname: str) -> None:
    src = Path(f"{_RENDER}/{fname}").read_text()
    assert "card.track_b" not in src, f"{fname} must read its own per-stage fold"
    assert "state.appointment_date" not in src
    assert "state.treatment_end_date" not in src
    assert "state.donor_verdict_at" not in src


@pytest.mark.parametrize("fname", _ACTIVE_CIRCLE_RENDERS)
def test_active_subcards_use_active_circle_not_status_circle(fname: str) -> None:
    src = Path(f"{_RENDER}/{fname}").read_text()
    assert "active_circle(" in src
    assert "status_circle(" not in src
```

- [ ] **Step 7: Run targeted + full suite**

Run: `pytest tests/potential/features/potential_pipeline/render/test_subcards_read_own_fold.py tests/potential/features/potential_pipeline/render/test_subcards_no_track_b_drift.py -v`
Expected: PASS.

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS — update any handler/render test that passed `state=` to these renders or asserted the old empty/crash behaviour.

- [ ] **Step 8: Commit**

```bash
git add -A
git commit -m "fix(potential): Track-B sub-cards render from own per-stage fold + active circle (Bug 5/6)"
```

---

## Task 7: Bug 7 — success popup fires on `[✅ Да]` before the repost (return + archive)

**Files:** `handlers/callback/return_flow.py`, `handlers/archive/archive_flow.py`. Each `on_confirm_yes` + its `_*_and_render` helper. Both helpers have exactly one caller (their `on_confirm_yes`), so restructure freely.

**Mechanism (see Gap 3):** keep `@flags.callback_answer(pre=False)`; inside the helper, after the write succeeds and BEFORE `repost`, `await cb.answer(text, show_alert=True)` then `callback_answer.disable()`. On write failure, `await cb.answer(popup_save_failed_retry(), show_alert=True)` + `callback_answer.disable()` + return. Move the confirmation/CLI message deletion from `on_confirm_yes` INTO the helper, AFTER the answer, BEFORE the repost.

- [ ] **Step 1: Write the failing handler test (return flow)**

```python
# tests/potential/features/potential_pipeline/handlers/callback/test_return_popup_before_repost.py
# Use the existing MockTelegramBot + MockHolder pattern for this handler
# (grep tests/potential/.../handlers/callback/ for the established fixture).
# Assert: after clicking [✅ Да] on the return confirmation card,
#   - bot.get_callback_answers()[-1].data["text"] == popup_returned_to_queue()
#   - that answer has show_alert True
#   - the answerCallbackQuery happened (tracker records it) — i.e. the toast
#     is not silently dropped.
```

Concretely (adapt fixture names to the existing return-flow handler test module):

```python
import pytest

from potential.features.potential_pipeline.templates.main_card import MainCardTemplates

pytestmark = [pytest.mark.asyncio]


async def test_confirm_yes_answers_with_alert(return_flow_bot, holder):
    # arrange: drive the flow to the confirmation card (reuse the module's helper)
    ...
    await return_flow_bot.click_button_by_text("✅ Да")  # adjust to real label
    answers = return_flow_bot.get_callback_answers()
    assert answers, "callback must be answered"
    last = answers[-1].data
    assert last.get("text") == MainCardTemplates.popup_returned_to_queue()
    assert last.get("show_alert") is True
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/handlers/callback/test_return_popup_before_repost.py -v`
Expected: FAIL — today the deferred answer fires after the source delete, so no text / no show_alert recorded as expected (or recorded with empty text).

- [ ] **Step 3: Restructure `return_flow.on_confirm_yes` + `_return_and_render`**

`on_confirm_yes` (return_flow.py:528-565) — STOP deleting here; pass `cb` + `delete_ids`:

```python
    @parent.callback_query(
        StateFilter(CallbackFlowSG.confirming),
        ReturnConfirmCb.filter(F.action == ReturnConfirmAction.YES),
    )
    @flags.callback_answer(pre=False)
    @inject
    async def on_confirm_yes(
        cb: CallbackQuery,
        state: FSMContext,
        callback_answer: CallbackAnswer,
        queue_returner: FromDishka[QueueReturner],
        bot: FromDishka[Bot],
        redis: FromDishka[Redis],
        session: FromDishka[RedisPotentialSession],
        list_fetcher: FromDishka[ListPageFetcher],
        main_msg: FromDishka[MainMessageService],
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        await state.clear()
        cli_msg_ids = list(data.get("cli_msg_ids", []))
        confirmation_msg_id = int(data.get("confirmation_msg_id", 0))
        delete_ids = [i for i in [confirmation_msg_id, *cli_msg_ids] if i]
        await _return_and_render(
            cb=cb,
            bot=bot,
            redis=redis,
            queue_returner=queue_returner,
            session=session,
            list_fetcher=list_fetcher,
            callback_answer=callback_answer,
            main_msg=main_msg,
            telegram_id=cb.from_user.id,
            contact_id=int(data["contact_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_code=str(data["confirm_reason_code"]),
            original_lang="uz" if data.get("source_lang") == "uz" else "ru",
            normalized_by_llm=bool(data.get("confirm_normalized_by_llm", False)),
            previous_event_id=None,
            full_ru=str(data.get("confirm_full_ru", "")),
            full_uz=str(data.get("confirm_full_uz", "")),
            delete_ids=delete_ids,
        )
```

`_return_and_render` — add `cb: CallbackQuery` + `delete_ids: list[int]` params; answer before repost; move deletion in:

```python
async def _return_and_render(
    *,
    cb: CallbackQuery,
    bot: Bot,
    ...,
    callback_answer: CallbackAnswer,
    ...,
    full_ru: str = "",
    full_uz: str = "",
    delete_ids: list[int],
) -> None:
    try:
        await queue_returner.return_to_queue(...)
    except CallbackAlreadyReturned:
        logger.info("callback_return_to_queue_already_returned", ...)
    except CallbackQueueWriteError:
        logger.exception("callback_return_to_queue_failed", ...)
        await cb.answer(MainCardTemplates.popup_save_failed_retry(), show_alert=True)
        callback_answer.disable()
        return

    # Answer the [✅ Да] press WHILE the confirmation card still exists
    # (Bug 7: repost deletes the source → deferred answer would be dropped).
    await cb.answer(MainCardTemplates.popup_returned_to_queue(), show_alert=True)
    callback_answer.disable()

    if delete_ids:
        with contextlib.suppress(*_TG_ERRORS):
            await bot.delete_messages(telegram_id, delete_ids)

    await remove_contact_from_all_batches(redis, contact_id)
    ui = await session.get_ui_state(telegram_id)
    page_data = await fetch_list_preserving_ui(session, list_fetcher, telegram_id, ui)
    await repost_list_fresh(bot, session, telegram_id=telegram_id, old_msg_id=entry_msg_id,
                            clutter_msg_ids=[], text=build_list_text(page_data),
                            kb=build_list_keyboard(page_data))
    await main_msg.set_anchor_block(telegram_id, blocked_tabs=frozenset())
    logger.info("callback_return_navigated_to_list", telegram_id=telegram_id, contact_id=contact_id)
```
Remove the trailing `callback_answer.text = MainCardTemplates.popup_returned_to_queue()` (now replaced by the explicit answer). Ensure `_TG_ERRORS` is imported/defined in this module (it is used in `on_confirm_yes` today — reuse it).

- [ ] **Step 4: Mirror the change in `archive_flow.on_confirm_yes` + `_archive_and_render`**

Identical restructure: `on_confirm_yes` (archive_flow.py:634-673) stops deleting, passes `cb` + `delete_ids`; `_archive_and_render` (852-924) gains `cb` + `delete_ids`, on write-failure `await cb.answer(popup_save_failed_retry(), show_alert=True); callback_answer.disable(); return`, on success `await cb.answer(MainCardTemplates.popup_archived(), show_alert=True); callback_answer.disable()` BEFORE the deletion + repost; drop the trailing `callback_answer.text = popup_archived()` (line 924).

- [ ] **Step 5: Write + run the archive twin test, then run both**

Add `test_archive_popup_before_repost.py` mirroring Step 1 with `popup_archived()`.

Run: `pytest tests/potential/features/potential_pipeline/handlers/callback/ tests/potential/features/potential_pipeline/handlers/archive/ -q`
Expected: PASS.

- [ ] **Step 6: Run full suite**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "fix(potential): answer return/archive [✅ Да] before repost so popup shows (Bug 7)"
```

---

## Task 8: Bug 8 — split `waiting_normalizing` (busy) from `waiting_llm_review` (confirm card)

**Files:** 20 SGs (add `waiting_normalizing`), `libs/flows/text_input_cli.py` (transitions), `handlers/__init__.py::_register_text_states`, `tests/libs/middleware/test_content_filter_drift.py`.

> Do this AFTER Task 5 (Bug 4 removed `AnalysesResultRescheduleSG`, so the SG list is 20, not 21).

The 20 SGs (each gets `waiting_normalizing = State()` between `waiting_input` and `waiting_llm_review`):

| File | SG(s) |
|---|---|
| `handlers/track_d/states.py` | `DifSkipSG`, `DifRescheduleSG`, `NotFlownSG`, `FlightRescheduleSG` |
| `handlers/track_c/states.py` | `OtherFlowSG`, `OtherCancelSG` |
| `handlers/track_c/other_reschedule_picker.py` | `OtherRescheduleSG` |
| `handlers/track_b/analyses_reschedule_flow.py` | `AnalysesRescheduleSG` |
| `handlers/track_b/treatment_prolong_flow.py` | `TreatmentProlongSG` |
| `handlers/track_b/treatment_cancel_flow.py` | `TreatmentCancelSG` |
| `handlers/track_b/verdict_rejected_flow.py` | `VerdictRejectedSG` |
| `handlers/track_b/verdict_treatment_flow.py` | `VerdictTreatmentSG` |
| `handlers/track_b/donor_verdict_rejected_flow.py` | `DonorVerdictRejectedSG` |
| `handlers/track_a/period_reschedule_flow.py` | `PeriodRescheduleSG` |
| `handlers/track_a/period_cancel_flow.py` | `PeriodCancelSG` |
| `handlers/track_a/coke_extend_flow.py` | `CokeExtendSG` |
| `handlers/track_a/coke_stop_flow.py` | `CokeStopSG` |
| `handlers/archive/archive_flow.py` | `ArchiveFlowSG` |
| `handlers/callback/return_flow.py` | `CallbackFlowSG` |

- [ ] **Step 1: Write the failing behaviour test (busy vs confirm-card content rules)**

```python
# tests/potential/features/potential_pipeline/handlers/test_normalizing_busy_state.py
import pytest

from aiogram.fsm.state import State
from libs.flows.text_input_cli import NormalizerLockSG  # sanity import
from potential.features.potential_pipeline.handlers.track_c.states import OtherCancelSG
from libs.templates.content_filter import ContentFilterTemplates
# Reuse create_dp + auto_discover content_mw bootstrap (see test_content_filter_drift.py).


def test_every_text_input_sg_has_waiting_normalizing() -> None:
    assert isinstance(OtherCancelSG.waiting_normalizing, State)


@pytest.mark.asyncio(loop_scope="session")
async def test_normalizing_blocks_with_busy_message_and_review_with_use_buttons() -> None:
    from aiogram.fsm.storage.memory import MemoryStorage
    from main import create_dp
    from potential.features import auto_discover as discover_potential
    from call_bot.features import auto_discover as discover_call

    dp = create_dp(storage=MemoryStorage())
    content_mw = dp["content_filter_mw"]
    await discover_call(content_mw=content_mw)
    await discover_potential(content_mw=content_mw)
    rules = content_mw._rules

    norm = OtherCancelSG.waiting_normalizing.state
    review = OtherCancelSG.waiting_llm_review.state
    assert rules[norm].allowed == frozenset()
    assert rules[norm].error_msg is ContentFilterTemplates.translation_in_progress
    assert rules[review].allowed == frozenset()
    assert rules[review].error_msg is ContentFilterTemplates.use_menu_buttons
```

> Confirm `ContentFilterTemplates.use_menu_buttons` exists (it's the default content-filter message per `.claude/rules/templates.md` §12). It does.

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/features/potential_pipeline/handlers/test_normalizing_busy_state.py -v`
Expected: FAIL — no `waiting_normalizing`; `waiting_llm_review` rule still `translation_in_progress`.

- [ ] **Step 3: Add `waiting_normalizing = State()` to all 20 SGs**

In each SG class above, insert between `waiting_input` and `waiting_llm_review`:
```python
    waiting_normalizing = State()
```
(For SGs whose `State()`s are commented/ordered differently, just add the line; order inside a `StatesGroup` is irrelevant to behaviour.)

- [ ] **Step 4: Update `libs/flows/text_input_cli.py` transitions**

- `:139-140` (set busy before streaming):
```python
    review_state = current_state.replace("waiting_input", "waiting_normalizing")
    await state.set_state(review_state)
```
- `:175-176` guard:
```python
    if current is None or "waiting_normalizing" not in current:
        return
```
- First-normalization ERROR branch (`:179-209`): before its `return` (after appending the banner id), move the FSM to the card state so the error card's Cancel works + content rule shows «use buttons»:
```python
    review_state = current.replace("waiting_normalizing", "waiting_llm_review")
    await state.set_state(review_state)
    return
```
(insert immediately before the existing `return` at the end of the `if error_text or not final_text:` block.)
- Success branch end (`:254-261`): split by clarification:
```python
    if is_clarification:
        input_state = current.replace("waiting_normalizing", "waiting_input")
        await state.set_state(input_state)
    else:
        review_state = current.replace("waiting_normalizing", "waiting_llm_review")
        await state.set_state(review_state)

    await state.update_data(
        cli_msg_ids=cli_msg_ids,
        last_normalized_text=normalized,
    )
```
(replaces the current `if is_clarification: ...replace("waiting_llm_review", "waiting_input")...` block — the confirm-card path now explicitly transitions busy → review.)
- LEAVE `handle_confirm_callback`'s post-confirm Uzbek-translation path (`NormalizerLockSG.waiting_translation`, incl. its error block) UNCHANGED.

- [ ] **Step 5: Update `_register_text_states` (`handlers/__init__.py`)**

In the `for sg in _TEXT_INPUT_GROUPS:` loop, register the busy state and change the review message:
```python
    busy_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.translation_in_progress,
    )
    review_rule = ContentRule(
        allowed=frozenset(),
        error_msg=ContentFilterTemplates.use_menu_buttons,
    )
    for sg in _TEXT_INPUT_GROUPS:
        content_mw.register(_state_key(sg.waiting_input), text_rule)  # type: ignore[attr-defined]
        norm_state = getattr(sg, "waiting_normalizing", None)
        if norm_state is not None:
            content_mw.register(_state_key(norm_state), busy_rule)
        review_state = getattr(sg, "waiting_llm_review", None)
        if review_state is not None:
            content_mw.register(_state_key(review_state), review_rule)
```
Keep the existing `block_rule` (now `busy_rule`) for `NormalizerLockSG.waiting_translation` (translation busy window) → `translation_in_progress`, unchanged. Remove the now-unused old `block_rule` name if it's only referenced here (rename to `busy_rule` everywhere in this function, including the `NormalizerLockSG` registration which keeps `translation_in_progress`).

- [ ] **Step 6: Update the content-filter drift test**

`tests/libs/middleware/test_content_filter_drift.py`:
- The source-grep `pattern` (line 65) — extend to count the new state:
```python
    pattern = re.compile(r"waiting_(input|normalizing|llm_review)\s*=\s*State\(\)")
```
- `EXPECTED_WAITING_STATE_COUNT` (line 40): after Task 5 the SG count is 20, each with 3 matching states → `60`. (20 × 3.) Update the constant to `60` and the docstring/error-message wording.
- `_iter_states_groups` walk in `test_every_waiting_state_is_registered_in_global_content_filter` (line 97): add `"waiting_normalizing"` to the `attr_name` tuple.
- Add a twin assertion in `test_waiting_llm_review_states_block_all_content` (or a new test) asserting `waiting_normalizing` blocks all with `translation_in_progress`, and that `waiting_llm_review`'s message is now `use_menu_buttons`.

- [ ] **Step 7: Confirm handlers do NOT need changes**

Run: `rg -n "waiting_normalizing" potential/features/potential_pipeline/handlers/ | rg -i "callback_query|message\("` — expected EMPTY. The streaming draft (`stream_to_draft` → `send_message_draft`) carries NO `reply_markup`, so confirm/edit/cancel handlers (all filter `waiting_llm_review`) never fire during `waiting_normalizing`. Add a one-line comment to that effect in `text_input_cli.py` near the busy transition.

- [ ] **Step 8: Run targeted + full suite**

Run: `pytest tests/libs/middleware/test_content_filter_drift.py tests/potential/features/potential_pipeline/handlers/test_normalizing_busy_state.py -v`
Expected: PASS.

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add -A
git commit -m "fix(normalizer): split waiting_normalizing busy state from confirm card (Bug 8)"
```

---

## Task 9a: Bug 3 — per-action text/calendar prompts for all flows (except treatment-cancel calendar)

**Goal:** each flow shows its OWN per-step prompt instead of the generic `«Введите текст…»` / `«Выбери дату»`. Wording from the design tables (RU verbatim). Every prompt is wrapped in `<b>…</b>` (matching `FlowPrompts.text_input()`).

**Mechanism:** the text step is `TextInputLLMConfig.prompt_text: AsyncStrGetter`; the calendar step is `DatePickerConfig.title_text: AsyncTitleGetter` OR (for compound flows) the `title_text`/override passed to `show_stage2_calendar`. Add a tiny async adapter so a static template method can be used as an `AsyncStrGetter`.

**UZ:** the design defers UZ to the spec step, but `_t` needs both languages in code. Author each `_t(ru=<from table>, uz=<draft>)` with a faithful UZ draft following sibling `_t` pairs in the same templates file; the BILINGUAL gate at spec-finalize (Final task) is the backstop and the owner confirms UZ there. Do NOT leave `uz=` empty.

**Files & wiring:**

- [ ] **Step 1: Add the prompt adapter to `libs/templates/flows.py`**

```python
def static_prompt(getter: Callable[[], str]) -> AsyncStrGetter:
    """Adapt a sync bilingual template method to the AsyncStrGetter signature
    used by TextInputLLMConfig.prompt_text / DatePickerConfig.title_text."""
    async def _getter(_tid: int, _eid: int, _lang: str) -> str:
        return getter()
    return _getter
```
Import `AsyncStrGetter` from `libs.flows.text_input_llm` (or re-declare the `Callable[[int, int, str], Awaitable[str]]` type locally to avoid a cycle — check for an import cycle; `flows.py` is in `libs/templates`, `text_input_llm` is in `libs/flows` — importing the type alias is fine, it's a plain alias). Keep `flow_prompt_text_input` as the generic fallback.

- [ ] **Step 2: Add per-action prompt methods to the per-track template classes**

For each action below, add a `@staticmethod` returning `_t(ru=<RU>, uz=<UZ draft>)` wrapped in `<b>…</b>`, in the matching templates file. Group them on the existing per-track Templates classes (e.g. `track_c.py`, `period_templates.py`, `analysis_templates.py`, `doctor_1st_templates.py`, `track_d.py`, the archive/callback templates). Use the design's wording tables verbatim for RU. Example (Track C «Другое»):

```python
# templates/track_c.py — on OtherFlowTemplates / OtherCancelTemplates / OtherRescheduleTemplates
    @staticmethod
    def prompt_other_describe() -> str:
        return _t(ru="<b>«Опишите, чего ждём»</b>", uz="<b>«Nimani kutayotganimizni yozing»</b>")

    @staticmethod
    def title_other_until() -> str:
        return _t(ru="<b>«До какой даты ждём?»</b>", uz="<b>«Qaysi sanagacha kutamiz?»</b>")
```

The full RU set (one per cell of the design's tables — Track C, Track A, Track B1, Track B2 1st/2nd doctor, Track B4 treatment, Track D диф, Track D перелёт, return/archive custom). Reproduce them exactly from the design §"Bug 3" tables. For cells marked «—» the step has no text prompt (date-only → the LLM step does not exist; only the calendar title applies).

> Because there are ~40 strings, author them in one pass per templates file, then wire (Step 3). Cross-reference the design tables line-by-line; the design is the spec.

- [ ] **Step 3: Wire each flow's config to its prompt method(s)**

For TEXT-step flows: change `prompt_text=flow_prompt_text_input` → `prompt_text=static_prompt(<Templates>.<prompt_method>)` in the `TextInputLLMConfig(...)`.

For CALENDAR-step flows (`create_date_picker_router`): change `title_text=...` to `static_prompt(<Templates>.<title_method>)`.

For COMPOUND flows (text→calendar) that call `show_stage2_calendar(...)`: pass the calendar title via `show_stage2_calendar`'s title parameter (grep `show_stage2_calendar` signature — it builds the stage-2 screen; supply the per-action calendar title there). For the stage-1 text prompt, set the flow's `TextInputLLMConfig.prompt_text`.

Enumerate every flow file and its config (the design tables map action→file). Representative mapping:
- Track C: `other_text_flow.py` (entry text + calendar), `other_complete.py` (calendar only «Дата завершения»), `other_cancel_flow.py` (text + calendar), `other_reschedule_picker.py` (text + calendar).
- Track A: `coke_start_picker.py`/`coke_finish_picker.py`/`period_waiting_picker.py`/`period_started_picker.py` (calendar only), `coke_extend_flow.py`/`coke_stop_flow.py`/`period_cancel_flow.py`/`period_reschedule_flow.py` (text + calendar).
- Track B: `analyses_picker.py`/`analyses_submit.py` (calendar only), `analyses_cancel_flow.py`/`analyses_reschedule_flow.py` (text + calendar), `doctor_1st_entry_picker.py`/`verdict_ok.py` (calendar only), `verdict_treatment_flow.py` (text branches first/active + calendar), `verdict_rejected_flow.py` (text + calendar), `doctor_2nd_entry_picker.py`/`donor_verdict_ok.py` (calendar only), `donor_verdict_rejected_flow.py` (text + calendar), `treatment_done_picker.py` (calendar only), `treatment_prolong_flow.py` (text + calendar). (`treatment_cancel_flow.py` → Task 9b.)
- Track D: `dif_entry_picker.py`/`dif_ok_picker.py`/`flight_entry_picker.py`/`fly_ok_picker.py` (calendar only), `dif_reschedule_flow.py`/`dif_skip_flow.py`/`flight_reschedule_flow.py`/`not_flown_flow.py` (text + calendar).
- Прочие: `return_flow.py` custom-reason (text only «Укажите причину возврата в обзвон»), `archive_flow.py` custom-reason (text only «Укажите причину архива»).

> `verdict_treatment_flow.py:86-88` branches on `card.treatment.kind == ACTIVE` → supplement-prompt «🔁 Что добавил врач к текущему лечению?», else first-treatment «Опишите лечение». Wire BOTH prompt variants (the flow already branches; supply each branch its own prompt).

- [ ] **Step 4: Delete the obsolete unified-prompt drift-lock**

```bash
git rm tests/potential/features/potential_pipeline/handlers/test_unified_prompt_drift.py
```
(Path: confirm with `rg -l "test_unified_prompt_drift\|unified.*prompt" tests/`. The §39 rule was already reversed by the owner in `.claude/rules/` — do NOT touch `.claude/rules/*`.)

- [ ] **Step 5: Write per-flow prompt tests (UZ branch + a few wording assertions)**

```python
# tests/potential/features/potential_pipeline/templates/test_per_action_prompts.py
from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.track_c import OtherCancelTemplates  # adjust


def test_other_cancel_prompt_ru() -> None:
    assert "Укажите причину отмены" in OtherCancelTemplates.prompt_cancel_reason()


def test_other_cancel_prompt_uz_branch() -> None:
    _lang_var.set("uz")
    try:
        s = OtherCancelTemplates.prompt_cancel_reason()
        assert s and s != OtherCancelTemplates.prompt_cancel_reason.__doc__
    finally:
        _lang_var.set("ru")
```
Add at least one RU assertion per track + a UZ-branch smoke test per templates file touched.

- [ ] **Step 6: Run targeted + full suite**

Run: `pytest tests/potential/features/potential_pipeline/templates/ -q`
Expected: PASS.

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (fix any flow test asserting the old generic prompt text).

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "feat(potential): per-action text/calendar prompts for all flows (Bug 3)"
```

---

## Task 9b: Bug 3 — treatment-cancel gains a calendar stage (behaviour change)

**Files:** `handlers/track_b/treatment_cancel_flow.py`, `potential/services/protocols.py`, the `TreatmentCanceller` implementation, plus a service test.

**Pattern:** mirror `analyses_cancel_flow.py` (the verified compound 2-stage template). `cancel_treatment_not_treated` must accept `cancel_date: date`.

- [ ] **Step 1: Find the `TreatmentCanceller` impl + its event write**

Run: `rg -n "cancel_treatment_not_treated" potential/services/ potential/repositories/`. Read the impl. Note how it sets the close date today (likely `closed_at` from `created_at` / event payload). The new `cancel_date` should drive the persisted close date exactly as `cancel_analyses_no_show` uses its `cancel_date` (read that method as the reference).

- [ ] **Step 2: Write the failing service test**

```python
# tests/potential/services/test_cancel_treatment_with_date.py
# Mirror the existing cancel_analyses_no_show service test. Assert:
#   - cancel_treatment_not_treated accepts cancel_date
#   - the persisted close/event carries cancel_date (not now()).
```

- [ ] **Step 3: Add `cancel_date` to protocol + impl**

`potential/services/protocols.py:327-337` — add `cancel_date: date,` to the `TreatmentCanceller.cancel_treatment_not_treated` signature (after `previous_event_id`). Add `from datetime import date` if missing. Update the impl to persist `cancel_date` the same way `cancel_analyses_no_show` does.

- [ ] **Step 4: Run the service test**

Run: `pytest tests/potential/services/test_cancel_treatment_with_date.py -v`
Expected: PASS.

- [ ] **Step 5: Convert `treatment_cancel_flow.py` to compound 2-stage**

Mirror `analyses_cancel_flow.py` exactly:
- `TreatmentCancelSG`: add `waiting_date = State()` (and `waiting_normalizing` from Task 8 already present).
- `stage1_confirm`: after `handle_confirm_callback`, fetch card, read `prev = card.treatment ... event id` (use the field the canceller needs as `previous_event_id` — today the flow reads `card.track_b.treatment_event_id`; keep that source), store `full_ru`/`full_uz`/`previous_event_id` in FSM, `set_state(TreatmentCancelSG.waiting_date)`, call `show_stage2_calendar(track_context="treatment", full_ru_override=ctx.full_ru, full_uz_override=ctx.full_uz, cancel_label=FlowPrompts.calendar_cancel_label(), ..., send_new=True)` with the per-action calendar title «Когда бросила лечение?» (Bug 3), store `calendar_msg_id`. Stage 1 writes ZERO DB events.
- `stage2_calendar_step`: `StateFilter(TreatmentCancelSG.waiting_date) + CalendarCallback.filter()`; `process_selection`; on selected, `cancel_treatment_not_treated(..., cancel_date=chosen.date())`; `repost_main_card_fresh`.
- `stage1_cancel` / `stage2_cancel`: mirror analyses (re-render the treatment sub-card via `fire_and_forget_sub_treatment_render(bot, telegram_id, card=card, msg_id=entry_msg_id)` — NOTE: no `state=` after Bug 5).
- `stage1_input` keeps `start_cli_normalization(... event_context="причина, почему не лечилась")` and the per-action text prompt «Почему не лечилась?» wired via `TextInputLLMConfig.prompt_text` (Task 9a covers the text prompt; this task adds the calendar title).

> The Bug-8 `waiting_normalizing` state and the Bug-5 caller change (`fire_and_forget_sub_treatment_render` without `state=`) are already in place from Tasks 8/6 — keep them consistent here.

- [ ] **Step 6: Write the compound-flow handler test**

E2E-style via MockTelegramBot OR a focused handler test: enter `[❌ Не лечилась]` → type reason → confirm → calendar appears with title «Когда бросила лечение?» → pick date → `cancel_treatment_not_treated` called with that `cancel_date` → main card reposts. Reuse the `analyses_cancel_flow` test as the template.

- [ ] **Step 7: Run targeted + full suite**

Run: `pytest tests/potential/ -q`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add -A
git commit -m "feat(potential): treatment-cancel adds calendar stage (Bug 3 behaviour change)"
```

---

## Task 10 (FINAL): Spec sync — manager + system PAIRs

Per `CLAUDE.md` §SPEC SYNC, refresh BOTH the manager spec (`docs/<project>/<feature>.md`) and its system twin (`docs/<project>/system/<feature>.md`) for every touched feature. Apply the BILINGUAL SKILLS rule (RU/UZ pairs, UZ verbatim from the code's `_t(...)` you just wrote/changed). Touch `docs/<project>/` ONLY — never `.claude/rules/*` or `CLAUDE.md`.

Per the design's "Specs to sync" table:

- [ ] **Bug 3** — `docs/potential/track-a.md`, `track-b.md`, `track-c.md`, `track-d.md`, `terminal.md` (+ each `system/` twin): document the per-action prompt texts per step (replace the generic «Введите текст…»). RU/UZ pairs taken VERBATIM from the new `_t(...)` in the templates you authored in Task 9a/9b. **Treatment-cancel** now has a calendar step «Когда бросила лечение?» — document the new screen in `track-b.md` + `system/track-b.md`.
- [ ] **Bug 4** — `docs/potential/track-b.md` + `system/track-b.md`: remove ALL mention of the analyses RESULT screen (🟢 Готова / 🤒 Лечение / 📅 Перенести результат); analyses = ONE «ждём приёма» screen. Note in `system/track-b.md` that the dead `handle_analyses_entry` dispatcher was removed (the live path is the S32 submenu).
- [ ] **Bug 5** — `system/track-b.md` + `system/main-card-subcards.md`: each Track-B stage sub-card renders from its own per-stage fold (`card.analyses`/`card.treatment`/`card.doctor_2nd`), not `track_b`; 2nd-doctor waiting screen reads `doctor_2nd.scheduled_date`. (No manager-visible change — crash/empty-screen gone.)
- [ ] **Bug 6** — `docs/potential/track-a.md`, `track-b.md`, `track-c.md`, `track-d.md`, `main-card-subcards.md` (+ `system/`): circle legend on ACTIVE stages — 🟡 ждём / 🟠 просрочка / 🟢 завершено / ❌ отказ. RU/UZ pairs.
- [ ] **Bug 7** — `docs/potential/terminal.md` + `system/terminal.md`: the confirm popup «↩️ Вернули в обзвон» / «🗑 В архиве» now actually shows on `[✅ Да]` (RU/UZ). System twin notes: answer before repost + `callback_answer.disable()`; deferred answer is dropped when the source message is deleted.
- [ ] **Bug 8** — `docs/potential/llm-normalization.md` + `system/llm-normalization.md`: stray-TEXT behaviour — while the model is typing → «❗Дождитесь ответа модели»; on the confirm card (✅ Подтверждаю / ✏️ Исправить / ◀ Отмена) → «👆 Используйте кнопки меню» + the stray message auto-deletes; the three BUTTONS always work (rule fires only on typed text). System twin: `waiting_normalizing` (busy) vs `waiting_llm_review` (confirm) states.
- [ ] **Bug 9** — `docs/potential/main-card.md` AND `docs/call/calling.md` (+ both `system/` twins): unified anketa block (label-per-line, phones on top, title «Анкета» / «Карточка контакта»), standalone BMI line `📊 ИМТ: X ⬆️/⬇️ N кг` on BOTH cards; field omitted when None, shown when 0. **Record the blood-display change** (потенциальные now shows `III+` via `_blood_type_display`, was `III(+)`). RU/UZ pairs verbatim from `libs/templates/anketa_block.py`.

> ⚠️ `docs/call/calling.md` is ALSO touched by Phase B (`has_uz_phone` dial guard). Coordinate: only edit the anketa-layout section here; do not remove/clobber Phase B's dial-guard content if it has landed.

- [ ] **Regenerate the assistant skills** (if `setup_qa_assistant.sh` is part of the normal flow): the manager specs are the source for the in-bot assistant's Skills. The Final task only EDITS the `docs/` specs; skill regeneration happens on deploy.

- [ ] **Commit**

```bash
git add docs/
git commit -m "docs(potential,call): sync manager+system specs for Phase A (Bugs 3-9)"
```

---

## Self-review (run before handoff)

**Spec coverage** — every design bug maps to a task: Bug 3 → Task 9a/9b + spec; Bug 4 → Task 5; Bug 5 → Task 6; Bug 6 → Tasks 1/2 + Task 6 (the 2 Track-B circles); Bug 7 → Task 7; Bug 8 → Task 8; Bug 9 → Tasks 3/4; specs → Task 10.

**Coordination constraints honoured:**
- Bug 4 + Bug 5 in `submenu_handler.on_analyses_stage` — single coordinated edit (Task 6 Step 5), after the dead-code deletion (Task 5).
- Bug 5 + Bug 6 on the same Track-B renders — combined in Task 6.
- Bug 9 in `libs/` (no cross-project import) — Task 3/4.
- Bug 8 adds `waiting_normalizing` AFTER Bug 4 removed `AnalysesResultRescheduleSG` (20 SGs, count 60) — Task 8 runs after Task 5.
- `.claude/rules/*` untouched; only `tests/.../test_unified_prompt_drift.py` deleted (Task 9a).

**Three design gaps surfaced + resolved in-plan:** dead `handle_analyses_entry` (Task 5), `cancel_treatment_not_treated` `cancel_date` (Task 9b), the unsafe `@flags.callback_answer` removal (Task 7 keeps it + `disable()`).

**Open item for Execute/owner:** UZ wording for the ~40 Bug-3 prompts — authored as drafts following sibling `_t` pairs, owner-confirmed at the spec-finalize BILINGUAL gate (Task 10).

**Drift-locks added:** `active_circle` usage (Task 1/2/6), no-`track_b`-in-subcards (Task 6), dead-modules-removed (Task 5), both-cards-delegate (Task 4), content-filter 3-state (Task 8). Removed: `test_unified_prompt_drift.py` (Task 9a), `test_dispatcher.py` (Task 5).
