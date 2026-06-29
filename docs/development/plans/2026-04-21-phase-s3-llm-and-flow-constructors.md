# Phase S3 — LLM Infrastructure + 3 FSM Flow Constructors — Implementation Plan

> **For agentic workers:** Per project rule 3.1.4 (no subagents for plan writing or execution). Read the full plan and execute inline in main context, step-by-step. Steps use checkbox (`- [ ]`) syntax for tracking. After every task run `pytest tests/call_bot/ tests/libs/ tests/potential/` and commit.

**Goal:** Ship reusable FSM flow-constructors (`TextInputWithLLMFlow`, `DatePickerFlow`, `PreconfirmTextInputFlow`) and the `LLMNormalizer` Gemini Flash-Lite client. No user-visible UI changes — S4–S6 consume these. Flow state is persisted in `RedisStorage` so a bot restart mid-flow continues from the exact same step with intact data.

**Architecture:** Three constructors live in `libs/flows/` (generic, bot-agnostic — per layered-architecture "libs = shared library layer across domains"). `libs/flows/` knows nothing about potential/call_bot/visa_bot; consumers pass domain values via the `entity_id` opaque int and bilingual-text callbacks. Each constructor takes a frozen-dataclass `*Config` carrying per-consumer `StatesGroup`, entry-callback filter, bilingual text/suggestion builders and `on_save` / `cancel_to` / `on_selected` / `on_suggestion_picked` callbacks. Constructors return `aiogram.Router`. `GeminiLLMNormalizer` (implementing the `LLMNormalizer` Protocol) lives in `potential/services/` (domain-scoped — only potential uses it right now; if visa_bot ever needs uz/ru normalization, we promote the service into `libs/llm/` per architecture.md §16). It wraps `google-genai` SDK `gemini-2.5-flash-lite` model, returns a frozen `NormalizedResult(reason_ru, reason_uz, original_lang, normalized_by_llm, llm_failed)` via a single structured-output call; stamina retry + graceful degradation returns the original text on total failure. DI: `LLMNormalizerProvider` at APP scope inside `potential/providers/`. No new DB migration, no HTTP routes, no Telegram topic changes. Phase 0.5 gate (50-phrase uz/ru quality + latency measurement) is a manual check step before the phase commits — see Task 11.

**Layer contract (explicit):**
- `libs/flows/*.py` — presentation-helper layer. Imports: `aiogram`, `aiogram_calendar`, `libs.i18n`. NO imports from `potential/`, `call_bot/`, `visa_bot/`. The LLM call goes through the injected `LLMNormalizer` Protocol only (from `potential.services.protocols` — this is the one cross-boundary import we accept because S3 has only one consumer of the Protocol; if visa_bot adds an LLM consumer later, promote the Protocol to `libs/llm/protocols.py`).
- `libs/flows/` handlers are thin (≤5 DI-like params by design — the `TextInputLLMConfig` groups them into a single struct). Business logic (DB writes) lives in consumer-supplied `on_save` callbacks — not in the flow handlers.
- Service layer: `potential/services/llm_normalizer.py::GeminiLLMNormalizer` returns a frozen `NormalizedResult`. No Telegram types cross into the service.
- Repository layer: S3 does not touch it. Consumer `on_save` callbacks in S4–S6 call `CandidateEventsRepository.append()` directly.

**Tech Stack:** Python 3.13+, aiogram 3.27+, `aiogram-calendar` (NEW dep), `google-genai>=1.0.0` (already in `pyproject.toml`), `stamina>=25.2.0`, `structlog`, `RedisStorage` with 7-day TTL, `fakeredis` + `pytest-asyncio` + `hypothesis` for tests. `events_isolation` already enabled on Dispatcher (Phase S1b) — parallel clicks on the same FSM key are serialized.

**Database invariants (verified — no S3 changes required):**
- No new tables, columns, or indexes. `candidate_events` + `contacts.pipeline_added_at` are all already present from S1b.
- Constructors never hold a DB connection during an LLM call. The pattern is: `message → LLM call → FSM state update → user confirms → save via consumer-supplied `on_save``, and only `on_save` acquires `Pool.acquire()`. External I/O stays outside the transaction (postgres-patterns rule #6).
- `on_save` callbacks for S4–S6 will use `CandidateEventsRepository.append()` / `append_many()` / `complete_and_schedule()` already shipped in S1b; S3 adds no repository methods.

**Non-goals (explicitly out of scope for S3):**
- No concrete consumer flows (S4 = track A, S5 = track B, S6 = track C/finals all come later and each ship their own StatesGroup + entry callback).
- No DB writes from the constructors themselves. `on_save`/`on_selected` callbacks are supplied by S4+ consumers and encapsulate `candidate_events` persistence.
- `popup_if` (`potential/common/popup.py`) and `compute_hint` + `HintRule` + `HintTable` (`potential/common/hints.py`) **already shipped in S2** — S3 only adds the hint-plural extension documented in Task 7 (uz plural rendering) if gaps surface; otherwise no-op.
- No concrete `HintTable` instances ship in S3 — they land alongside their consumers in S4–S7 (period/analysis/other templates).

---

## File Structure

### Created

| Path | Responsibility |
|------|----------------|
| `potential/models/llm.py` | `NormalizedResult` (frozen slots dc) + `NormalizedPair` (Pydantic BaseModel — Gemini structured-output schema). |
| `potential/services/protocols.py` (**modify**; see below) | Add `LLMNormalizer(Protocol)` per architecture.md §14.4 — single-method structural interface with `normalize_bilingual(text, *, source_lang) -> NormalizedResult`. Enables swap-provider fallback plan (Gemini Flash → full Flash → Claude Haiku 4.5) without touching consumer code. |
| `potential/services/llm_normalizer.py` | `GeminiLLMNormalizer` — concrete Protocol implementation; single public `normalize_bilingual(text, *, source_lang)` method; stamina retry + graceful degradation + Gemini Flash-Lite structured-output call. |
| `potential/providers/llm_normalizer.py` | `LLMNormalizerProvider` (APP scope) — builds `GeminiLLMNormalizer` from `Settings`, provides it as `AnyOf[LLMNormalizer, GeminiLLMNormalizer]` so consumers inject the Protocol while tests keep the concrete class for `isinstance` checks. |
| `libs/flows/__init__.py` | Package marker + re-exports `TextInputWithLLMFlow`, `DatePickerFlow`, `PreconfirmTextInputFlow` + their `*Config` dataclasses + `create_*_router` factory functions. |
| `libs/flows/text_input_llm.py` | `TextInputLLMConfig` + `create_text_input_llm_router(config, *, llm) -> Router` — 4 FSM states (waiting_input / waiting_confirm / waiting_manual / waiting_manual_confirm) + LLM call + save/cancel callbacks + bilingual rendering. |
| `libs/flows/date_picker.py` | `DatePickerConfig` + `create_date_picker_router(config) -> Router` — wraps `aiogram_calendar.SimpleCalendar` with single `waiting_date` FSM state + bilingual title + `[◀ Отмена]` + `on_selected` callback. |
| `libs/flows/preconfirm.py` | `Suggestion` (frozen slots dc) + `PreconfirmConfig` + `create_preconfirm_router(config, *, llm) -> Router` — adds `step0_suggestions` FSM state before nested `create_text_input_llm_router`. |
| `tests/libs/flows/__init__.py` | Package marker. |
| `tests/libs/flows/conftest.py` | Shared fixtures: `make_fake_llm`, `make_fake_fsm_context`, `make_flow_dp` (`Dispatcher` + `RedisStorage` using `FakeRedis`), `make_text_input_config_default`, `make_date_picker_config_default`, `make_preconfirm_config_default`. |
| `tests/libs/flows/test_text_input_llm.py` | Parametrized over 3 shape variants × full flow cycles (11 scenario tests); property test (hypothesis) for FSM transition graph invariants; restart-resilience test (new RedisStorage pointing at same fakeredis → flow continues from stored state). |
| `tests/libs/flows/test_date_picker.py` | Scenario tests (calendar selection, month/year navigation, cancel); parametrized over 3 shape variants of config. |
| `tests/libs/flows/test_preconfirm.py` | Scenario tests: suggestion pick → quick save (LLM not called); `[✏️ Своя причина]` → nested TextInputWithLLMFlow starts with right config; cancel from step-0. |
| `tests/potential/models/test_llm.py` | `NormalizedResult` frozen invariants, `NormalizedPair` schema validation. |
| `tests/potential/services/test_llm_normalizer.py` | Mocked `google-genai` client: success path (both ru+uz populated), retry exhaustion → graceful degradation (`llm_failed=True`, reason_ru == reason_uz == original), invalid JSON → degradation, empty text → fast-return without LLM, property test over `source_lang` values. |
| `tests/potential/providers/test_llm_normalizer_provider.py` | Protocol compliance + APP scope + singleton instance + rejects empty `gemini_api_key` in prod. |
| `docs/plans/2026-04-21-phase-s3-llm-and-flow-constructors.md` | This plan. |

### Modified

| Path | Change |
|------|--------|
| `pyproject.toml` | Add `"aiogram-calendar>=0.6.0"` to runtime dependencies. |
| `libs/config.py` | **No change** — `Settings.gemini_api_key` already exists (shared by OCR + LLMNormalizer). If production needs to separate keys in the future, introduce `llm_gemini_api_key` fallback-to-`gemini_api_key`; out of scope for S3. |
| `.env.example` | Uncomment the existing `GEMINI_API_KEY=...` line (still marked optional in the OCR block) — already referenced by `Settings.gemini_api_key`; add a note in the comment that it is now also used by `LLMNormalizer`. |
| `potential/errors.py` | **No change** — `LLMApiError(InfraError)` already exists (shipped in S1b). |
| `potential/providers/__init__.py` | Auto-discover new `llm_normalizer.py` (no code change — `get_all_providers` walks the package). Verify via test. |
| `docs/potential/architecture.md` | Mark S3 DONE in §17 (after implementation). No spec rewrites expected — §3.12 + §4 already describe constructor contracts. If the code diverges from spec during implementation, **fix the code, not the spec** per project rule 1.1 (spec is truth for business logic). |
| `docs/potential/potential-pipeline.md` | Verify the "Общий паттерн FSM+LLM" section wording matches final `TextInputLLMConfig` field names (prompt text, manual fallback, llm_failed handling). Edit only on drift. |
| `.claude/rules/project-structure.md` | Add `libs/flows/` (3 files), `potential/services/llm_normalizer.py`, `potential/models/llm.py`, `potential/providers/llm_normalizer.py` to the tree. |
| `.claude/rules/dependency-injection.md` | Add entry `#21 LLMNormalizerProvider (APP scope)` — constructor, cache-free, one instance per process, reads `Settings.gemini_api_key`. |
| `.claude/rules/development-plan.md` | Mark Phase S3 complete — move description into "Completed phases" / `PROGRESS.md`-only reference. |
| `tests/potential/conftest.py` | Add `llm_normalizer: AsyncMock` field to `PotentialMockHolder` + `llm_normalizer` provide method on `PotentialTestProvider` at APP scope. Downstream S4+ flows reuse the same mock. |

---

## Task 0: Preflight verification

**Files:**
- Read: `pyproject.toml`, `libs/config.py`, `potential/common/hints.py`, `potential/common/popup.py`, `potential/errors.py`

- [ ] **Step 0.1: Confirm S2 baseline tests green**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: ≥1548 tests, 0 failures. Do NOT start S3 on a red baseline.

- [ ] **Step 0.2: Confirm `google-genai` importable**

Run: `uv run python -c "from google import genai; from google.genai import types; print(genai.__name__)"`
Expected: prints `google.genai`.

- [ ] **Step 0.3: Confirm `popup_if` / `compute_hint` / `HintTable` / `HintRule` / `LLMApiError` already shipped**

Run:
```bash
uv run python -c "from potential.common.popup import popup_if; from potential.common.hints import compute_hint, HintRule, HintTable; from potential.errors import LLMApiError; print('ok')"
```
Expected: `ok`. If anything is missing — those are S2 regressions and must be fixed before S3 starts.

- [ ] **Step 0.4: Commit baseline if dirty**

```bash
git status
git diff --stat
# If no uncommitted changes, skip. Otherwise commit with a descriptive message.
```

---

## Task 1: Add `aiogram-calendar` dependency

**Why first:** `DatePickerFlow` imports it at module load — we need the package resolvable before any test runs.

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1.1: Add runtime dep**

Locate the `[project]` `dependencies = [...]` list in `pyproject.toml`. Add:

```toml
    "aiogram-calendar>=0.6.0,<0.8.0",
```

Place it alphabetically between `"aiogram>=..."` and `"asyncpg>=..."`.

- [ ] **Step 1.2: Sync**

Run: `uv sync`
Expected: resolves `aiogram-calendar` and its deps without conflicts.

- [ ] **Step 1.3: Verify import**

Run: `uv run python -c "from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback; print(SimpleCalendar.__module__)"`
Expected: prints `aiogram_calendar.simple_calendar` (or similar).

- [ ] **Step 1.4: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "build(s3): add aiogram-calendar dependency for DatePickerFlow constructor"
```

---

## Task 2: `NormalizedPair` schema + `NormalizedResult` dataclass

**Files:**
- Create: `potential/models/llm.py`, `tests/potential/models/test_llm.py`

- [ ] **Step 2.1: Write failing tests**

Create `tests/potential/models/test_llm.py`:

```python
"""NormalizedResult + NormalizedPair invariants."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from potential.models.llm import NormalizedPair, NormalizedResult


class TestNormalizedPair:
    def test_parses_valid_json(self) -> None:
        pair = NormalizedPair.model_validate_json('{"ru": "anti", "uz": "bir"}')
        assert pair.ru == "anti"
        assert pair.uz == "bir"

    def test_rejects_missing_field(self) -> None:
        with pytest.raises(ValidationError):
            NormalizedPair.model_validate_json('{"ru": "anti"}')

    def test_rejects_non_string(self) -> None:
        with pytest.raises(ValidationError):
            NormalizedPair.model_validate_json('{"ru": 5, "uz": "bir"}')

    def test_rejects_extra_fields_preserved_frozen(self) -> None:
        # pydantic BaseModel with ConfigDict(frozen=True) should reject mutation
        pair = NormalizedPair(ru="a", uz="b")
        with pytest.raises(ValidationError):
            pair.ru = "c"  # type: ignore[misc]


class TestNormalizedResult:
    def test_success_case(self) -> None:
        r = NormalizedResult(
            reason_ru="плохо",
            reason_uz="yomon",
            original_lang="ru",
            normalized_by_llm=True,
        )
        assert r.llm_failed is False
        assert r.normalized_by_llm is True

    def test_degraded_case_both_fields_equal(self) -> None:
        r = NormalizedResult(
            reason_ru="bepushtlik",
            reason_uz="bepushtlik",
            original_lang="uz",
            normalized_by_llm=False,
            llm_failed=True,
        )
        assert r.reason_ru == r.reason_uz
        assert r.llm_failed is True

    def test_is_frozen(self) -> None:
        r = NormalizedResult(reason_ru="a", reason_uz="b",
                             original_lang="ru", normalized_by_llm=True)
        with pytest.raises((AttributeError, TypeError)):
            r.reason_ru = "c"  # type: ignore[misc]
```

- [ ] **Step 2.2: Run — expect FAIL (module missing)**

Run: `uv run pytest tests/potential/models/test_llm.py -v`
Expected: FAIL, `ModuleNotFoundError: potential.models.llm`.

- [ ] **Step 2.3: Implement model**

Create `potential/models/llm.py`:

```python
"""LLMNormalizer models -- structured-output schema + domain result.

`NormalizedPair` is the Gemini response_schema (pure Pydantic so google-genai
can deserialize). `NormalizedResult` is the domain-layer frozen slots
dataclass the service returns -- includes flags consumers need for UX
branching (manual fallback when llm_failed).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict


class NormalizedPair(BaseModel):
    """Gemini response_schema -- ru + uz versions of the same phrase."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ru: str
    uz: str


@dataclass(frozen=True, slots=True)
class NormalizedResult:
    reason_ru: str
    reason_uz: str
    original_lang: Literal["ru", "uz"]
    normalized_by_llm: bool
    llm_failed: bool = False
```

- [ ] **Step 2.4: Run — expect PASS**

Run: `uv run pytest tests/potential/models/test_llm.py -v`
Expected: 7 passed.

- [ ] **Step 2.5: Commit**

```bash
git add potential/models/llm.py tests/potential/models/test_llm.py
git commit -m "feat(s3): add NormalizedPair + NormalizedResult models for LLMNormalizer"
```

---

## Task 3: `LLMNormalizer` Protocol + `GeminiLLMNormalizer` concrete impl

**Files:**
- Modify: `potential/services/protocols.py` — add `LLMNormalizer(Protocol)` (runtime_checkable per `patterns.md` #2).
- Create: `potential/services/llm_normalizer.py` (concrete), `tests/potential/services/test_llm_normalizer.py`.

Design rationale (architecture.md §14.4, `patterns.md` #4 Strategy via Protocol + swap):
- Protocol is single-method but we still define it as a Protocol (not a plain function type) because consumers inject it as `FromDishka[LLMNormalizer]` and the Fallback plan swaps in `FullFlashLLMNormalizer` / `ClaudeHaikuLLMNormalizer` via `LLMNormalizerProvider` only — consumers stay untouched. `@runtime_checkable` enables DI validation + test `isinstance` checks.

- [ ] **Step 3.0: Add Protocol to `potential/services/protocols.py`**

Open `potential/services/protocols.py`. Append:

```python
from typing import Protocol, runtime_checkable

from potential.models.llm import NormalizedResult


@runtime_checkable
class LLMNormalizer(Protocol):
    """Bilingual phrase normalizer -- structural interface per architecture §14.4.

    Implementations: `GeminiLLMNormalizer` (default, Flash-Lite),
    `FullFlashLLMNormalizer` (fallback), `ClaudeHaikuLLMNormalizer` (fallback).
    Swap via `LLMNormalizerProvider` without touching consumers.
    """

    async def normalize_bilingual(
        self, text: str, *, source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult: ...
```

Required imports at top: `from typing import Literal`.

- [ ] **Step 3.1: Write failing tests**

Create `tests/potential/services/test_llm_normalizer.py`:

```python
"""LLMNormalizer.normalize_bilingual -- success, retry, degradation, edge cases."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from google.genai import errors as genai_errors
from hypothesis import given, settings
from hypothesis import strategies as st

from potential.models.llm import NormalizedPair, NormalizedResult
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.protocols import LLMNormalizer


def _make_response(ru: str, uz: str) -> MagicMock:
    resp = MagicMock()
    resp.text = f'{{"ru": "{ru}", "uz": "{uz}"}}'
    resp.parsed = NormalizedPair(ru=ru, uz=uz)
    return resp


def _make_normalizer(client: MagicMock) -> GeminiLLMNormalizer:
    n = GeminiLLMNormalizer(api_key="fake", model_name="gemini-2.5-flash-lite")
    # Swap the internal SDK client with our mock.
    n._client = client  # type: ignore[assignment]
    return n


def test_concrete_satisfies_protocol() -> None:
    # Structural subtyping sanity + runtime_checkable.
    n = GeminiLLMNormalizer(api_key="fake")
    assert isinstance(n, LLMNormalizer)


class TestSuccessPath:
    async def test_source_ru_returns_both_versions(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            return_value=_make_response("плохо", "yomon")
        )
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("плохо", source_lang="ru")

        assert result.reason_ru == "плохо"
        assert result.reason_uz == "yomon"
        assert result.original_lang == "ru"
        assert result.normalized_by_llm is True
        assert result.llm_failed is False

    async def test_source_uz(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            return_value=_make_response("плохо", "yomon")
        )
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("yomon", source_lang="uz")

        assert result.original_lang == "uz"
        assert result.normalized_by_llm is True


class TestGracefulDegradation:
    @pytest.fixture(autouse=True)
    def _enable_retries(self) -> None:
        # Root conftest sets stamina.set_testing(active=True) which flattens
        # retries to one attempt. Flip it off for this class so we can verify
        # the 3-attempt stamina loop actually runs.
        import stamina
        stamina.set_testing(active=False)
        yield
        stamina.set_testing(active=True)

    async def test_retry_exhausted_falls_back_to_original(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            side_effect=httpx.ConnectError("boom")
        )
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("original text", source_lang="ru")

        assert result.reason_ru == "original text"
        assert result.reason_uz == "original text"
        assert result.normalized_by_llm is False
        assert result.llm_failed is True
        # 3 stamina attempts (verified with testing-mode disabled above)
        assert client.aio.models.generate_content.await_count == 3

    async def test_timeout_degrades(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(side_effect=TimeoutError())
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("abc", source_lang="uz")
        assert result.llm_failed is True
        assert result.reason_ru == result.reason_uz == "abc"

    async def test_genai_api_error_degrades(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            side_effect=genai_errors.APIError(code=500, response_json={"error": "x"})
        )
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("abc", source_lang="ru")
        assert result.llm_failed is True


class TestEdgeCases:
    async def test_empty_text_short_circuits_without_llm_call(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock()
        n = _make_normalizer(client)

        result = await n.normalize_bilingual("", source_lang="ru")

        assert result.reason_ru == ""
        assert result.reason_uz == ""
        assert result.normalized_by_llm is False
        assert result.llm_failed is False
        client.aio.models.generate_content.assert_not_awaited()

    async def test_whitespace_only_short_circuits(self) -> None:
        client = MagicMock()
        client.aio.models.generate_content = AsyncMock()
        n = _make_normalizer(client)
        result = await n.normalize_bilingual("   \n\t", source_lang="uz")
        assert result.normalized_by_llm is False
        client.aio.models.generate_content.assert_not_awaited()


class TestBoundedConcurrency:
    async def test_semaphore_caps_in_flight_calls_at_five(self) -> None:
        """Prove only max_concurrency calls run concurrently."""
        import asyncio

        n = GeminiLLMNormalizer(api_key="fake", max_concurrency=3)
        gate = asyncio.Event()
        active = 0
        peak = 0

        async def fake_generate(**_kw: object) -> MagicMock:
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            await gate.wait()
            active -= 1
            return _make_response("ru", "uz")

        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(side_effect=fake_generate)
        n._client = client  # type: ignore[assignment]

        async with asyncio.TaskGroup() as tg:
            for _ in range(10):
                tg.create_task(n.normalize_bilingual("x", source_lang="ru"))
            await asyncio.sleep(0)
            await asyncio.sleep(0)  # let coroutines reach the semaphore
            gate.set()
        assert peak <= 3


class TestCancellationPropagates:
    async def test_cancelled_error_not_swallowed(self) -> None:
        import asyncio

        client = MagicMock()
        client.aio.models.generate_content = AsyncMock(
            side_effect=asyncio.CancelledError()
        )
        n = _make_normalizer(client)

        with pytest.raises(asyncio.CancelledError):
            await n.normalize_bilingual("abc", source_lang="ru")


@settings(max_examples=20, deadline=None)
@given(source_lang=st.sampled_from(["ru", "uz"]))
async def test_property_source_lang_preserved(source_lang: str) -> None:
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_make_response("a", "b")
    )
    n = _make_normalizer(client)
    result = await n.normalize_bilingual("x", source_lang=source_lang)  # type: ignore[arg-type]
    assert result.original_lang == source_lang


@settings(max_examples=30, deadline=None)
@given(
    source_lang=st.sampled_from(["ru", "uz"]),
    text=st.text(min_size=1, max_size=200),
)
async def test_property_llm_failed_always_equalizes_ru_uz(
    source_lang: str, text: str,
) -> None:
    """For any input, degraded NormalizedResult has reason_ru == reason_uz."""
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        side_effect=httpx.ConnectError("boom")
    )
    n = _make_normalizer(client)
    # Force single attempt to keep hypothesis shrinking fast.
    import stamina
    stamina.set_testing(active=True)
    try:
        result = await n.normalize_bilingual(text, source_lang=source_lang)  # type: ignore[arg-type]
    finally:
        stamina.set_testing(active=True)
    if result.llm_failed:
        assert result.reason_ru == result.reason_uz
        assert result.normalized_by_llm is False


async def test_logs_llm_call_succeeded_with_latency(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify observability log fires on success path."""
    from unittest.mock import patch

    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=_make_response("a", "b")
    )
    n = _make_normalizer(client)
    with patch("potential.services.llm_normalizer.logger") as mock_logger:
        await n.normalize_bilingual("x", source_lang="ru")

    mock_logger.info.assert_called_once()
    call = mock_logger.info.call_args
    assert call.args[0] == "llm_call_succeeded"
    assert call.kwargs["original_lang"] == "ru"
    assert call.kwargs["text_length"] == 1
    assert "latency_ms" in call.kwargs
    assert isinstance(call.kwargs["latency_ms"], int)


async def test_logs_llm_failed_with_exception_info() -> None:
    """Verify degraded path uses logger.exception (includes traceback)."""
    from unittest.mock import patch

    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        side_effect=httpx.ConnectError("boom")
    )
    n = _make_normalizer(client)
    with patch("potential.services.llm_normalizer.logger") as mock_logger:
        await n.normalize_bilingual("x", source_lang="ru")

    mock_logger.exception.assert_called_once()
    call = mock_logger.exception.call_args
    assert call.args[0] == "llm_failed"
    assert call.kwargs["error"] == "ConnectError"
    assert call.kwargs["source_lang"] == "ru"
```

- [ ] **Step 3.2: Run — expect FAIL (module missing)**

Run: `uv run pytest tests/potential/services/test_llm_normalizer.py -v`
Expected: FAIL, `ModuleNotFoundError`.

- [ ] **Step 3.3: Implement service**

Create `potential/services/llm_normalizer.py`:

```python
"""GeminiLLMNormalizer -- bilingual normalization via Gemini Flash-Lite.

One structured-output call returns both ru + uz versions in a single
pass. Stamina handles retries; graceful degradation falls back to the
original text with `llm_failed=True` so consumers can render the
manual-fallback UX instead of showing an "error" screen.

See architecture.md §3.12 for the full rationale (Flash-Lite selection,
peer-reviewed uz quality discussion).
"""

from __future__ import annotations

import asyncio
from typing import Literal, cast

import httpx
import pydantic
import stamina
import structlog
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from potential.models.llm import NormalizedPair, NormalizedResult

logger = structlog.get_logger(__name__)


_SYSTEM_PROMPT = """\
You normalize medical / everyday short phrases for a Russian/Uzbek bilingual
chatbot. The user writes in either Russian or Uzbek. Return JSON with exactly
two fields:
  - "ru": the phrase in grammatically correct Russian
  - "uz": the phrase in grammatically correct Uzbek (prefer Siz -- formal
    address -- in medical context)
Do not add extra commentary. If the input is gibberish, return the cleanest
interpretation you can produce.
"""


class GeminiLLMNormalizer:
    """Gemini Flash-Lite adapter implementing `LLMNormalizer` Protocol.

    Concrete Strategy -- swappable per architecture §14.4 fallback plan.
    """

    _client: genai.Client
    _model_name: str
    _semaphore: asyncio.Semaphore

    __slots__ = ("_client", "_model_name", "_semaphore")

    def __init__(
        self,
        *,
        api_key: str,
        model_name: str = "gemini-2.5-flash-lite",
        max_concurrency: int = 5,
    ) -> None:
        if not api_key:
            msg = "GeminiLLMNormalizer requires a non-empty Gemini API key"
            raise ValueError(msg)
        self._client = genai.Client(api_key=api_key)
        self._model_name = model_name
        # Bounded concurrency -- matches libs/ocr/gemini_service.py (5). Prevents
        # a stampede when many trainees type into 12 flow instances at once.
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def normalize_bilingual(
        self, text: str, *, source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult:
        stripped = text.strip()
        if not stripped:
            # Fast-path -- nothing to normalize; UI will show an empty input
            # error to the trainee before ever reaching save.
            return NormalizedResult(
                reason_ru="", reason_uz="",
                original_lang=source_lang,
                normalized_by_llm=False,
                llm_failed=False,
            )

        started = asyncio.get_running_loop().time()
        try:
            pair = await self._call_with_retry(stripped, source_lang=source_lang)
        except asyncio.CancelledError:
            raise
        except (
            httpx.HTTPError, TimeoutError, genai_errors.APIError,
            pydantic.ValidationError,
        ) as e:
            # We are the terminal handler for LLM failures -- log with traceback
            # (picked up by TelegramErrorHandler per error-handling.md §3) then
            # return a degraded result. We DO NOT raise LLMApiError because the
            # architecture (§3.12) mandates graceful degradation: the trainee
            # sees the llm_failed UI branch and continues with their own text.
            # Consumer reads `result.llm_failed` to branch -- this is not a
            # "silent default", the flag is part of the contract.
            logger.exception(
                "llm_failed",
                error=type(e).__name__,
                text_length=len(stripped),
                source_lang=source_lang,
            )
            return NormalizedResult(
                reason_ru=text, reason_uz=text,
                original_lang=source_lang,
                normalized_by_llm=False,
                llm_failed=True,
            )
        else:
            latency_ms = int((asyncio.get_running_loop().time() - started) * 1000)
            logger.info(
                "llm_call_succeeded",
                text_length=len(stripped),
                original_lang=source_lang,
                latency_ms=latency_ms,
            )
            return NormalizedResult(
                reason_ru=pair.ru,
                reason_uz=pair.uz,
                original_lang=source_lang,
                normalized_by_llm=True,
                llm_failed=False,
            )

    async def _call_with_retry(
        self, text: str, *, source_lang: Literal["ru", "uz"],
    ) -> NormalizedPair:
        # stamina.retry_context gives us per-attempt visibility -- we log each
        # retry at WARNING with attempt number + exception type. The last
        # failed attempt re-raises naturally, caught by `normalize_bilingual`.
        retryable = (
            httpx.ConnectError, httpx.ReadTimeout, httpx.TimeoutException,
            httpx.HTTPStatusError, TimeoutError, genai_errors.APIError,
            # PM-S3-3: schema-mode failure -> retry (SDK occasional drift).
            pydantic.ValidationError,
        )
        async for attempt in stamina.retry_context(
            on=retryable, attempts=3, timeout=10,
            wait_initial=0.5, wait_max=4.0,
        ):
            with attempt:
                if attempt.num > 1:
                    logger.warning(
                        "llm_call_retried",
                        attempt=attempt.num,
                    )
                config = types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=NormalizedPair,
                    system_instruction=_SYSTEM_PROMPT,
                )
                contents = f"source_lang={source_lang}\n---\n{text}"
                async with self._semaphore:
                    response = await self._client.aio.models.generate_content(
                        model=self._model_name,
                        contents=contents,
                        config=config,
                    )
                parsed = getattr(response, "parsed", None)
                if isinstance(parsed, NormalizedPair):
                    return parsed
                return NormalizedPair.model_validate_json(response.text)
        # unreachable -- retry_context raises on exhaustion
        msg = "retry_context exited without resolving"
        raise RuntimeError(msg)
```

- [ ] **Step 3.4: Run — expect PASS**

Run: `uv run pytest tests/potential/services/test_llm_normalizer.py -v`
Expected: 9 passed + 1 property test.

- [ ] **Step 3.5: Commit**

```bash
git add potential/services/llm_normalizer.py tests/potential/services/test_llm_normalizer.py
git commit -m "feat(s3): add LLMNormalizer -- Gemini Flash-Lite bilingual normalization with retry + graceful degradation"
```

---

## Task 4: `LLMNormalizerProvider` (Dishka APP scope)

**Files:**
- Create: `potential/providers/llm_normalizer.py`, `tests/potential/providers/test_llm_normalizer_provider.py`
- Modify: `tests/potential/conftest.py` (add `llm_normalizer` AsyncMock)

- [ ] **Step 4.1: Write failing provider test**

Create `tests/potential/providers/test_llm_normalizer_provider.py`:

```python
"""LLMNormalizerProvider -- APP scope, reads settings, raises on empty key."""

from __future__ import annotations

import pytest
from dishka import AsyncContainer, Provider, Scope, make_async_container, provide

from libs.config import Settings
from potential.providers.llm_normalizer import LLMNormalizerProvider
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.protocols import LLMNormalizer


class _FakeSettingsProvider(Provider):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings

    @provide(scope=Scope.APP)
    def settings(self) -> Settings:
        return self._settings


@pytest.fixture
def debug_settings() -> Settings:
    return Settings(
        debug=True,
        bot_token="x",
        supabase_url="https://example.supabase.co",
        supabase_key="k",
        database_url="postgresql://bots:password@localhost:5432/bots_dev",
        gemini_api_key="fake-key",
    )


async def test_provider_wires_llm_normalizer_app_scope(debug_settings: Settings) -> None:
    container = make_async_container(
        _FakeSettingsProvider(debug_settings), LLMNormalizerProvider(),
    )
    try:
        instance1 = await container.get(LLMNormalizer)
        instance2 = await container.get(LLMNormalizer)
        assert instance1 is instance2
        # AnyOf also exposes concrete class directly.
        concrete = await container.get(GeminiLLMNormalizer)
        assert concrete is instance1
    finally:
        await container.close()


async def test_provider_rejects_empty_gemini_key() -> None:
    bad = Settings(
        debug=True,
        bot_token="x",
        supabase_url="https://example.supabase.co",
        supabase_key="k",
        database_url="postgresql://bots:password@localhost:5432/bots_dev",
        gemini_api_key="",
    )
    container = make_async_container(
        _FakeSettingsProvider(bad), LLMNormalizerProvider(),
    )
    try:
        with pytest.raises(ValueError, match="Gemini API key"):
            await container.get(LLMNormalizer)
    finally:
        await container.close()
```

- [ ] **Step 4.2: Run — expect FAIL (module missing)**

Run: `uv run pytest tests/potential/providers/test_llm_normalizer_provider.py -v`
Expected: FAIL, `ModuleNotFoundError`.

- [ ] **Step 4.3: Implement provider**

Create `potential/providers/llm_normalizer.py`:

```python
"""LLMNormalizerProvider -- APP scope, one GeminiLLMNormalizer instance per process.

Provides `LLMNormalizer` Protocol + `GeminiLLMNormalizer` concrete class via
`AnyOf` so consumers inject the Protocol while tests can swap via TestProvider.
"""

from __future__ import annotations

from dishka import AnyOf, Provider, Scope, provide

from libs.config import Settings
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.protocols import LLMNormalizer


class LLMNormalizerProvider(Provider):
    scope = Scope.APP

    @provide
    def llm_normalizer(
        self, settings: Settings,
    ) -> AnyOf[LLMNormalizer, GeminiLLMNormalizer]:
        return GeminiLLMNormalizer(api_key=settings.gemini_api_key)
```

- [ ] **Step 4.4: Extend `PotentialMockHolder` + `PotentialTestProvider`**

Open `tests/potential/conftest.py`. Locate the `PotentialMockHolder` dataclass and `PotentialTestProvider` — add:

```python
# inside PotentialMockHolder dataclass definition
llm_normalizer: AsyncMock = field(default_factory=AsyncMock)
```

```python
# inside PotentialTestProvider
@provide(scope=Scope.APP)
def llm_normalizer(self) -> AnyOf[LLMNormalizer, GeminiLLMNormalizer]:
    return self._holder.llm_normalizer  # AsyncMock(spec=GeminiLLMNormalizer)
```

Required imports:
```python
from dishka import AnyOf
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.protocols import LLMNormalizer
```
The holder field should be declared as `AsyncMock(spec=GeminiLLMNormalizer)` so
`isinstance(mock, LLMNormalizer)` passes via `@runtime_checkable` Protocol.

- [ ] **Step 4.5: Run provider tests + full potential suite**

Run: `uv run pytest tests/potential/providers/ tests/potential/conftest.py -v`
Expected: all pass.
Run: `uv run pytest tests/potential/ -x -q`
Expected: 0 failures (conftest change is additive).

- [ ] **Step 4.6: Commit**

```bash
git add potential/providers/llm_normalizer.py tests/potential/providers/test_llm_normalizer_provider.py tests/potential/conftest.py
git commit -m "feat(s3): wire LLMNormalizerProvider (APP) + PotentialMockHolder slot"
```

---

## Task 5: `TextInputWithLLMFlow` constructor — config + router factory

**Files:**
- Create: `libs/flows/__init__.py`, `libs/flows/text_input_llm.py`
- Create: `tests/libs/flows/__init__.py`, `tests/libs/flows/conftest.py`, `tests/libs/flows/test_text_input_llm.py`

Design contract (lock in before tests):
- Config carries the consumer's StatesGroup with **four states**: `waiting_input`, `waiting_confirm`, `waiting_manual`, `waiting_manual_confirm`.
- Config carries `entry_filter` — a callable `(CallbackQuery) -> bool` (or an `aiogram.filters.Filter`) that identifies this flow's entry callback. Consumer hands us its own callback filter so we do not own callback schemas here (no leakage of 12 flow names into `libs/`).
- Callbacks inside the flow use a **scoped** `FlowStep` StrEnum in `libs/flows/text_input_llm.py::FlowStepAction` with prefix `fls` (so collision-free across the 12 consumers).
- `on_save(ctx: SaveContext)` — consumer callback, receives `SaveContext(text_final, lang, normalized_by_llm, contact_id, telegram_id)`.
- `cancel_to(bot, telegram_id, thread_id)` — consumer callback, re-renders the entry card.
- All UI text builders (`prompt_text(contact_id, lang) -> str`, `confirm_text(...)`, `manual_prompt_text(...)`, `llm_failed_text(...)`) are **consumer-supplied** because the wording depends on the specific flow (e.g. "Напиши описание лечения" vs "Напиши причину архива"). Callbacks receive `(telegram_id, contact_id, lang)` and return a fully-rendered `str`.

- [ ] **Step 5.1: Write conftest and minimal failing test**

Create `tests/libs/flows/__init__.py` (empty).

Create `tests/libs/flows/conftest.py`:

```python
"""Shared fixtures for libs.flows tests."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta
from unittest.mock import AsyncMock

import pytest
from aiogram import Dispatcher
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.strategy import FSMStrategy

from potential.models.llm import NormalizedResult
from potential.services.llm_normalizer import GeminiLLMNormalizer
from potential.services.protocols import LLMNormalizer


class FlowStates(StatesGroup):
    waiting_input = State()
    waiting_confirm = State()
    waiting_manual = State()
    waiting_manual_confirm = State()


@pytest.fixture
def llm() -> AsyncMock:
    # spec=GeminiLLMNormalizer so isinstance(mock, LLMNormalizer) holds via
    # runtime_checkable Protocol structural check.
    mock = AsyncMock(spec=GeminiLLMNormalizer)
    mock.normalize_bilingual.return_value = NormalizedResult(
        reason_ru="исправленный текст",
        reason_uz="tuzatilgan matn",
        original_lang="ru",
        normalized_by_llm=True,
    )
    return mock


@pytest.fixture
def flow_states() -> type[FlowStates]:
    return FlowStates


@pytest.fixture
def dp() -> Dispatcher:
    # MemoryStorage -- fast path for all non-restart tests.
    storage = MemoryStorage()
    return Dispatcher(storage=storage, fsm_strategy=FSMStrategy.USER_IN_TOPIC)


@pytest.fixture
def fake_redis_url(tmp_path_factory: pytest.TempPathFactory) -> str:
    # fakeredis speaks the redis URL protocol via its redis://-mode; we expose
    # a shared URL so two independent Dispatchers can talk to the SAME storage
    # (restart-resilience test pattern).
    import fakeredis
    # Shared server instance -- both clients connect to the same in-memory DB.
    server = fakeredis.FakeServer()
    # Stash on pytest global so both fixture calls return the same server.
    pytest.fake_redis_server = server  # type: ignore[attr-defined]
    return "redis://fake/0"


@pytest.fixture
def fake_redis_storage(fake_redis_url: str) -> "RedisStorage":
    # Build two separate RedisStorage instances in the restart test; both hit
    # the same fakeredis.FakeServer so state survives Dispatcher teardown.
    # Use the production key builder so FSM key format matches call_bot.
    from aiogram.fsm.storage.base import DefaultKeyBuilder
    from aiogram.fsm.storage.redis import RedisStorage
    from fakeredis.aioredis import FakeRedis
    client = FakeRedis(
        server=pytest.fake_redis_server, decode_responses=False,  # type: ignore[attr-defined]
    )
    return RedisStorage(
        redis=client,
        key_builder=DefaultKeyBuilder(with_destiny=True, with_bot_id=True),
        state_ttl=timedelta(days=7), data_ttl=timedelta(days=7),
    )


@dataclass
class FlowCallbacks:
    on_save: AsyncMock
    cancel_to: AsyncMock
    prompt_text: Callable[[int, int, str], Awaitable[str]]
    confirm_text: Callable[..., Awaitable[str]]
    manual_prompt_text: Callable[..., Awaitable[str]]
    llm_failed_text: Callable[..., Awaitable[str]]


@pytest.fixture
def callbacks() -> FlowCallbacks:
    async def prompt(tid: int, cid: int, lang: str) -> str:
        return f"PROMPT lang={lang} cid={cid}"

    async def confirm(tid: int, cid: int, lang: str, *,
                      original: str, normalized: str) -> str:
        return f"CONFIRM original={original} normalized={normalized} lang={lang}"

    async def manual(tid: int, cid: int, lang: str) -> str:
        return f"MANUAL lang={lang}"

    async def failed(tid: int, cid: int, lang: str, *, original: str) -> str:
        return f"FAILED original={original} lang={lang}"

    return FlowCallbacks(
        on_save=AsyncMock(),
        cancel_to=AsyncMock(),
        prompt_text=prompt,
        confirm_text=confirm,
        manual_prompt_text=manual,
        llm_failed_text=failed,
    )
```

Create `tests/libs/flows/test_text_input_llm.py` with the first scenario (full-cycle save via LLM version):

```python
"""TextInputWithLLMFlow -- full-cycle scenarios + restart resilience."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from hypothesis import given
from hypothesis import strategies as st

from libs.flows import (
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from potential.models.llm import NormalizedResult
from tests.libs.flows.conftest import FlowCallbacks, FlowStates


class _EntryFilter(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("entry:")


def _build_config(states: type[FlowStates], cb: FlowCallbacks) -> TextInputLLMConfig:
    return TextInputLLMConfig(
        states=states,
        entry_filter=_EntryFilter(),
        prompt_text=cb.prompt_text,
        confirm_text=cb.confirm_text,
        manual_prompt_text=cb.manual_prompt_text,
        llm_failed_text=cb.llm_failed_text,
        on_save=cb.on_save,
        cancel_to=cb.cancel_to,
        btn_save_label="✅ Сохранить",
        btn_edit_label="✏️ Исправить",
        btn_cancel_label="◀ Отмена",
    )


@pytest.mark.parametrize("source_lang", ["ru", "uz"])
async def test_full_cycle_save_llm_version(
    source_lang: str, flow_states: type[FlowStates],
    callbacks: FlowCallbacks, llm: AsyncMock,
) -> None:
    # Arrange: config + router
    config = _build_config(flow_states, callbacks)
    router = create_text_input_llm_router(config, llm=llm)
    assert router is not None  # minimal smoke test; full scenario below
```

- [ ] **Step 5.2: Run — expect FAIL (module missing)**

Run: `uv run pytest tests/libs/flows/test_text_input_llm.py -v`
Expected: FAIL, `ModuleNotFoundError: libs.flows`.

- [ ] **Step 5.3: Implement `libs/flows/__init__.py` skeleton**

Create `libs/flows/__init__.py`:

```python
"""Generic, bot-agnostic FSM flow constructors.

Each constructor returns an `aiogram.Router` that consumers include into
their feature router. Consumers supply a `*Config` dataclass whose
StatesGroup + entry_filter + callback functions fully specify the
concrete flow instance. LLM calls are routed through an injected
LLMNormalizer so tests can swap in a stub.
"""

from __future__ import annotations

from libs.flows.text_input_llm import (
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)

__all__ = [
    "SaveContext",
    "TextInputLLMConfig",
    "create_text_input_llm_router",
]
```

- [ ] **Step 5.4: Implement constructor**

Create `libs/flows/text_input_llm.py`:

```python
"""TextInputWithLLMFlow constructor -- 4-state FSM + LLM normalization.

Returns a Router that consumers include. All UI text is consumer-supplied;
this module holds only state machine, button callbacks (prefix 'fls'),
Redis FSM persistence, LLM orchestration, graceful-degradation branch.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, TypedDict

import structlog
from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message
from potential.models.llm import NormalizedResult

if TYPE_CHECKING:
    from potential.services.protocols import LLMNormalizer

logger = structlog.get_logger(__name__)


class FlowStepAction(StrEnum):
    SAVE = "save"
    EDIT = "edit"
    CANCEL = "cancel"


class FlowStepCb(CallbackData, prefix="fls"):
    step: FlowStepAction


class _FlowData(TypedDict, total=False):
    contact_id: int
    entry_thread_id: int
    entry_msg_id: int
    entry_payload: str          # opaque identifier consumer can use in cancel_to
    original_text: str
    source_lang: str
    normalized_ru: str
    normalized_uz: str
    normalized_by_llm: bool
    llm_failed: bool


@dataclass(frozen=True, slots=True)
class SaveContext:
    """Data passed to the consumer's `on_save` callback on final save.

    `entity_id` is opaque to `libs/flows/` -- consumer puts whatever it needs
    into FSM data under `config.entity_id_key` on entry, we just pass it
    through. In the potential domain it is `contact_id`; a future consumer
    could use any other bigint key.
    """

    telegram_id: int
    entity_id: int
    thread_id: int
    entry_msg_id: int
    reason_ru: str
    reason_uz: str
    original_lang: str
    normalized_by_llm: bool


AsyncStrGetter = Callable[[int, int, str], Awaitable[str]]
AsyncConfirmGetter = Callable[..., Awaitable[str]]  # kwargs: original, normalized


@dataclass(frozen=True, slots=True)
class TextInputLLMConfig:
    states: type[StatesGroup]        # must have waiting_input/waiting_confirm/waiting_manual/waiting_manual_confirm
    entry_filter: Filter             # consumer-provided; matches the ENTRY callback
    prompt_text: AsyncStrGetter
    confirm_text: AsyncConfirmGetter
    manual_prompt_text: AsyncStrGetter
    llm_failed_text: AsyncConfirmGetter  # kwargs: original
    on_save: Callable[[SaveContext], Awaitable[None]]
    cancel_to: Callable[[Bot, int, int, int], Awaitable[None]]
    btn_save_label: str
    btn_edit_label: str
    btn_cancel_label: str
    entity_id_key: str = "contact_id"   # FSM data key the consumer populates on entry (potential uses "contact_id")

    def __post_init__(self) -> None:
        required = {"waiting_input", "waiting_confirm", "waiting_manual", "waiting_manual_confirm"}
        missing = required - {s.split(":")[-1] for s in self.states.__state_names__}
        if missing:
            msg = f"States group missing required members: {sorted(missing)}"
            raise ValueError(msg)


def _kb(confirm_label: str, edit_label: str, cancel_label: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=confirm_label, callback_data=FlowStepCb(step=FlowStepAction.SAVE).pack()),
            InlineKeyboardButton(text=edit_label, callback_data=FlowStepCb(step=FlowStepAction.EDIT).pack()),
        ],
        [
            InlineKeyboardButton(text=cancel_label, callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack()),
        ],
    ])


def create_text_input_llm_router(
    config: TextInputLLMConfig, *, llm: LLMNormalizer,
) -> Router:
    """Build the Router for one TextInputWithLLMFlow instance."""

    router = Router(name=f"text_input_llm:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        assert cb.message is not None
        assert cb.bot is not None
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        text = await config.prompt_text(cb.from_user.id, entity_id, lang)
        await state.update_data(
            contact_id=entity_id,
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(config.states.waiting_input)
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text=config.btn_cancel_label,
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ]])
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=text,
            reply_markup=kb,
        )
        logger.info(
            "pipeline_flow_started",
            flow_type=router.name,
            contact_id=entity_id,
            telegram_id=cb.from_user.id,
        )

    @router.message(config.states.waiting_input, F.text)
    async def _on_input(msg: Message, state: FSMContext) -> None:
        assert msg.from_user is not None and msg.bot is not None
        # Delete trainee's message immediately per UI rule 3 (potential-pipeline.md).
        # Best-effort: user may have deleted it first / bot lost rights.
        try:
            await msg.delete()
        except TelegramAPIError as e:
            logger.debug(
                "flow_input_delete_failed",
                telegram_id=msg.from_user.id,
                error=type(e).__name__,
            )

        lang = _lang_var.get()
        result: NormalizedResult = await llm.normalize_bilingual(
            msg.text or "", source_lang=lang,  # type: ignore[arg-type]
        )
        await state.update_data(
            original_text=msg.text or "",
            source_lang=lang,
            normalized_ru=result.reason_ru,
            normalized_uz=result.reason_uz,
            normalized_by_llm=result.normalized_by_llm,
            llm_failed=result.llm_failed,
        )
        await state.set_state(config.states.waiting_confirm)

        data = await state.get_data()
        shown = result.reason_ru if lang == "ru" else result.reason_uz
        text = await (
            config.llm_failed_text if result.llm_failed else config.confirm_text
        )(
            msg.from_user.id, int(data["contact_id"]), lang,
            original=msg.text or "", normalized=shown,
        )
        await edit_message(
            msg.bot,
            chat_id=msg.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=text,
            reply_markup=_kb(
                config.btn_save_label, config.btn_edit_label, config.btn_cancel_label,
            ),
        )
        logger.info(
            "pipeline_flow_step",
            flow_type=router.name,
            step="waiting_confirm",
            contact_id=int(data["contact_id"]),
            telegram_id=msg.from_user.id,
        )

    @router.callback_query(config.states.waiting_confirm, FlowStepCb.filter(F.step == FlowStepAction.SAVE))
    async def _on_save_llm(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None and cb.bot is not None
        data = await state.get_data()
        ctx = SaveContext(
            telegram_id=cb.from_user.id,
            entity_id=int(data["contact_id"]),
            thread_id=int(data["entry_thread_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_ru=str(data["normalized_ru"]),
            reason_uz=str(data["normalized_uz"]),
            original_lang=str(data["source_lang"]),
            normalized_by_llm=bool(data["normalized_by_llm"]),
        )
        await state.clear()
        await config.on_save(ctx)

    @router.callback_query(config.states.waiting_confirm, FlowStepCb.filter(F.step == FlowStepAction.EDIT))
    async def _on_edit_to_manual(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None and cb.bot is not None
        data = await state.get_data()
        lang = _lang_var.get()
        text = await config.manual_prompt_text(
            cb.from_user.id, int(data["contact_id"]), lang,
        )
        await state.set_state(config.states.waiting_manual)
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text=config.btn_cancel_label,
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ]])
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=text,
            reply_markup=kb,
        )

    @router.message(config.states.waiting_manual, F.text)
    async def _on_manual_input(msg: Message, state: FSMContext) -> None:
        assert msg.from_user is not None and msg.bot is not None
        try:
            await msg.delete()
        except TelegramAPIError as e:
            logger.debug(
                "flow_manual_delete_failed",
                telegram_id=msg.from_user.id,
                error=type(e).__name__,
            )
        lang = _lang_var.get()
        text_raw = msg.text or ""
        await state.update_data(
            normalized_ru=text_raw, normalized_uz=text_raw,
            normalized_by_llm=False, llm_failed=False,
            source_lang=lang,
        )
        await state.set_state(config.states.waiting_manual_confirm)
        data = await state.get_data()
        shown_text = await config.confirm_text(
            msg.from_user.id, int(data["contact_id"]), lang,
            original=text_raw, normalized=text_raw,
        )
        await edit_message(
            msg.bot,
            chat_id=msg.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=shown_text,
            reply_markup=_kb(
                config.btn_save_label, config.btn_edit_label, config.btn_cancel_label,
            ),
        )

    @router.callback_query(config.states.waiting_manual_confirm, FlowStepCb.filter(F.step == FlowStepAction.SAVE))
    async def _on_save_manual(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        ctx = SaveContext(
            telegram_id=cb.from_user.id,
            entity_id=int(data["contact_id"]),
            thread_id=int(data["entry_thread_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_ru=str(data["normalized_ru"]),
            reason_uz=str(data["normalized_uz"]),
            original_lang=str(data["source_lang"]),
            normalized_by_llm=False,
        )
        await state.clear()
        await config.on_save(ctx)

    @router.callback_query(config.states.waiting_manual_confirm, FlowStepCb.filter(F.step == FlowStepAction.EDIT))
    async def _on_manual_edit_back(cb: CallbackQuery, state: FSMContext) -> None:
        # Same as waiting_confirm EDIT -> switch to waiting_manual.
        await _on_edit_to_manual(cb, state)

    @router.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
    async def _on_cancel(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None and cb.bot is not None
        data = await state.get_data()
        thread_id = int(data.get("entry_thread_id", 0))
        msg_id = int(data.get("entry_msg_id", 0))
        await state.clear()
        logger.info(
            "pipeline_flow_cancelled",
            flow_type=router.name,
            telegram_id=cb.from_user.id,
            contact_id=int(data.get("contact_id", 0)),
        )
        await config.cancel_to(cb.bot, cb.from_user.id, thread_id, msg_id)

    return router
```

- [ ] **Step 5.5: Expand the test file with full-cycle scenarios**

Replace `tests/libs/flows/test_text_input_llm.py` body (keep imports + helpers from Step 5.1) with these scenarios:

1. `test_full_cycle_save_llm_version` — parametrized `["ru", "uz"]`: run entry callback → send text → click save → assert `callbacks.on_save` got `SaveContext(reason_ru="исправленный текст", reason_uz="tuzatilgan matn", normalized_by_llm=True, source_lang=<param>)`.
2. `test_llm_failed_renders_manual_hint` — patch `llm.normalize_bilingual` to return `NormalizedResult(reason_ru=text, reason_uz=text, original_lang="ru", normalized_by_llm=False, llm_failed=True)`. After text entry, bot-edit shows `FAILED original=...`.
3. `test_edit_then_manual_save_sets_normalized_by_llm_false` — send text → click EDIT → send manual text → click SAVE → `on_save.call_args.args[0].normalized_by_llm is False`.
4. `test_cancel_from_waiting_input_calls_cancel_to` — send entry → click CANCEL → `callbacks.cancel_to` awaited once.
5. `test_cancel_from_waiting_confirm_clears_state` — entry → text → CANCEL → FSM state is None, data is empty.
6. `test_cancel_from_manual_confirm` — entry → text → EDIT → manual text → CANCEL → cancel_to called, state cleared.
7. `test_config_rejects_incomplete_states_group` — build a config with a group missing `waiting_manual_confirm`, expect `ValueError`.
8. `test_empty_text_short_circuits_via_llm` — `llm.normalize_bilingual.return_value` = empty-reason result. After input, bot-edit calls `confirm_text` with `normalized=""`.
9. `test_restart_resilience_state_preserved` — instantiate two `Dispatcher` instances sharing the same `FakeRedis`-backed `RedisStorage`. Run entry + text on dispatcher A (state advances to `waiting_confirm`). On dispatcher B, click SAVE → same `on_save` payload arrives. Proves state survives restart.
10. `test_llm_exception_propagates_as_generic` — `llm.normalize_bilingual.side_effect = RuntimeError("boom")`. Flow handler does not swallow → RuntimeError surfaces to aiogram (`TelegramErrorMiddleware` is bot-wide, not a concern at this layer).
11. Hypothesis property test: `@given(text=st.text(min_size=1, max_size=500))` — for any trainee-input text, after save, the `SaveContext.reason_ru` equals the LLM `reason_ru` (proved via a stubbed LLM that echoes the input).

Use the `dp` fixture, register the router, and drive the flow via `dp.feed_update(bot=mock_bot, update=Update(...))`. Reuse `tests/mock_server/` helpers where they simplify (MockTelegramBot + UpdateBuilder).

- [ ] **Step 5.6: Run — expect PASS**

Run: `uv run pytest tests/libs/flows/test_text_input_llm.py -v`
Expected: all 11 tests + hypothesis property test pass.

- [ ] **Step 5.7: Commit**

```bash
git add libs/flows/ tests/libs/flows/__init__.py tests/libs/flows/conftest.py tests/libs/flows/test_text_input_llm.py
git commit -m "feat(s3): TextInputWithLLMFlow constructor -- 4-state FSM + LLM confirm + manual fallback + cancel"
```

---

## Task 6: `DatePickerFlow` constructor

**Files:**
- Create: `libs/flows/date_picker.py`, `tests/libs/flows/test_date_picker.py`
- Modify: `libs/flows/__init__.py` (re-exports)

- [ ] **Step 6.1: Write failing tests**

Create `tests/libs/flows/test_date_picker.py`:

```python
"""DatePickerFlow -- wraps aiogram_calendar, bilingual title, cancel to entry."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock

import pytest
from aiogram import Dispatcher
from aiogram.filters import Filter
from aiogram.types import CallbackQuery

from libs.flows import DatePickerConfig, create_date_picker_router
from tests.libs.flows.conftest import FlowStates  # reuse 4-state group (we only use one)


class _Entry(Filter):
    async def __call__(self, cb: CallbackQuery) -> bool:
        return (cb.data or "").startswith("dp_entry:")


async def test_entry_shows_calendar_with_bilingual_title(
    dp: Dispatcher, flow_states: type[FlowStates],
) -> None:
    title = AsyncMock(return_value="Выбери дату")
    on_selected = AsyncMock()
    cancel_to = AsyncMock()
    config = DatePickerConfig(
        states=flow_states,
        entry_filter=_Entry(),
        title_text=title,
        btn_cancel_label="◀ Отмена",
        on_selected=on_selected,
        cancel_to=cancel_to,
    )
    router = create_date_picker_router(config)
    dp.include_router(router)
    # ... drive update → assert edit called with "Выбери дату" + inline calendar kb


async def test_date_selection_invokes_on_selected() -> None:
    """Stub SimpleCalendar.process_selection -> (True, date(2026, 5, 1)); verify callback."""
    ...


async def test_cancel_invokes_cancel_to() -> None:
    ...


async def test_month_navigation_does_not_invoke_on_selected() -> None:
    """SimpleCalendar.process_selection -> (False, None) on month nav -> handler no-ops callback."""
    ...


@pytest.mark.parametrize("lang", ["ru", "uz"])
async def test_title_renders_in_both_languages(lang: str) -> None:
    ...
```

Fill in each scenario body using `MockTelegramBot` and `UpdateBuilder`.

- [ ] **Step 6.2: Run — expect FAIL (module missing)**

Run: `uv run pytest tests/libs/flows/test_date_picker.py -v`
Expected: FAIL, `ImportError: DatePickerConfig`.

- [ ] **Step 6.3: Implement**

Create `libs/flows/date_picker.py`:

```python
"""DatePickerFlow -- thin wrapper around aiogram_calendar.SimpleCalendar.

One FSM state `waiting_date`. Consumer supplies on_selected(date) +
cancel_to. Title line + cancel label bilingual via consumer callbacks
(they read _lang_var themselves).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date

import structlog
from aiogram import Bot, Router
from aiogram.filters import Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from aiogram_calendar import SimpleCalendar, SimpleCalendarCallback

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message

logger = structlog.get_logger(__name__)

AsyncTitleGetter = Callable[[int, int, str], Awaitable[str]]
OnSelected = Callable[[Bot, int, int, int, date], Awaitable[None]]
CancelTo = Callable[[Bot, int, int, int], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class DatePickerConfig:
    states: type[StatesGroup]
    entry_filter: Filter
    title_text: AsyncTitleGetter
    btn_cancel_label: str
    on_selected: OnSelected
    cancel_to: CancelTo
    entity_id_key: str = "contact_id"  # FSM data key the consumer populates on entry

    def __post_init__(self) -> None:
        if "waiting_date" not in {s.split(":")[-1] for s in self.states.__state_names__}:
            msg = "DatePickerConfig.states must define a `waiting_date` state"
            raise ValueError(msg)


def create_date_picker_router(config: DatePickerConfig) -> Router:
    router = Router(name=f"date_picker:{config.states.__full_group_name__}")

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None and cb.bot is not None and cb.message is not None
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        title = await config.title_text(cb.from_user.id, entity_id, lang)
        kb = await SimpleCalendar(locale=f"{lang}_RU" if lang == "ru" else "uz_UZ").start_calendar()
        # Append cancel row.
        kb.inline_keyboard.append([
            InlineKeyboardButton(
                text=config.btn_cancel_label,
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ])
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
        )
        await state.set_state(config.states.waiting_date)
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=title,
            reply_markup=kb,
        )

    @router.callback_query(config.states.waiting_date, SimpleCalendarCallback.filter())
    async def _on_calendar_step(
        cb: CallbackQuery, callback_data: SimpleCalendarCallback,
        state: FSMContext,
    ) -> None:
        assert cb.from_user is not None and cb.bot is not None
        lang = _lang_var.get()
        calendar = SimpleCalendar(locale=f"{lang}_RU" if lang == "ru" else "uz_UZ")
        selected, chosen_date = await calendar.process_selection(cb, callback_data)
        if not selected:
            return
        data = await state.get_data()
        entry_msg_id = int(data["entry_msg_id"])
        thread_id = int(data["entry_thread_id"])
        await state.clear()
        await config.on_selected(
            cb.bot, cb.from_user.id, thread_id, entry_msg_id, chosen_date,
        )

    @router.callback_query(config.states.waiting_date, FlowStepCb.filter())
    async def _on_cancel(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None and cb.bot is not None
        data = await state.get_data()
        msg_id = int(data.get("entry_msg_id", 0))
        thread_id = int(data.get("entry_thread_id", 0))
        await state.clear()
        await config.cancel_to(cb.bot, cb.from_user.id, thread_id, msg_id)

    return router
```

- [ ] **Step 6.4: Re-export from `libs/flows/__init__.py`**

Edit `libs/flows/__init__.py` to extend `__all__` and add:

```python
from libs.flows.date_picker import DatePickerConfig, create_date_picker_router

__all__ = [
    "DatePickerConfig",
    "SaveContext",
    "TextInputLLMConfig",
    "create_date_picker_router",
    "create_text_input_llm_router",
]
```

- [ ] **Step 6.5: Run — expect PASS**

Run: `uv run pytest tests/libs/flows/test_date_picker.py -v`
Expected: all 5 scenarios pass.

- [ ] **Step 6.6: Commit**

```bash
git add libs/flows/date_picker.py libs/flows/__init__.py tests/libs/flows/test_date_picker.py
git commit -m "feat(s3): DatePickerFlow constructor -- aiogram-calendar wrapper with bilingual title + cancel"
```

---

## Task 7: `PreconfirmTextInputFlow` constructor

**Files:**
- Create: `libs/flows/preconfirm.py`, `tests/libs/flows/test_preconfirm.py`
- Modify: `libs/flows/__init__.py` (re-exports)

Contract:
- Two distinct FSM states on the consumer's StatesGroup: `step0_suggestions` + all 4 from `TextInputLLMConfig`.
- Step-0 renders suggestion buttons (N ≤ 5) + `[✏️ Своя причина]` + `[◀ Отмена]`.
- Clicking a `Suggestion` → `on_suggestion_picked(ctx, suggestion)` → flow ends.
- Clicking `✏️` → switches to nested `TextInputWithLLMFlow` (its `waiting_input` state).
- Cancel from step-0 → `cancel_to(...)` directly.
- Cancel from any inner step → inner flow cancel logic (already handled in Task 5).

- [ ] **Step 7.1: Write failing tests**

Create `tests/libs/flows/test_preconfirm.py` with scenarios:
1. Step-0 renders N suggestion buttons + manual + cancel — assert button count.
2. Click suggestion → `on_suggestion_picked` awaited with `(SaveContext + suggestion)`, LLM not called.
3. Click `✏️` → state transitions into nested `waiting_input`.
4. Cancel from step-0 → `cancel_to` called, LLM not called.
5. Fall-through: clicking a stale suggestion for a different flow (entry_filter miss) does nothing.
6. Parametrized over 2 consumer shapes (archive-like, callback-like).

- [ ] **Step 7.2: Run — expect FAIL**

Run: `uv run pytest tests/libs/flows/test_preconfirm.py -v`
Expected: FAIL (`ImportError`).

- [ ] **Step 7.3: Implement**

Create `libs/flows/preconfirm.py`:

```python
"""PreconfirmTextInputFlow -- step-0 suggestion chooser + nested TextInputWithLLMFlow.

Used by archive-flow and callback-flow. Step 0 lets trainee pick a ready
reason (auto-criteria for archive, history-last for callback) -- instant
save. Otherwise `[✏️ Своя причина]` falls through to a standard
TextInputWithLLMFlow.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, TypedDict

import structlog
from aiogram import Bot, F, Router
from aiogram.filters import Filter
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)
from libs.i18n import _lang_var
from libs.telegram.edit_message import edit_message

if TYPE_CHECKING:
    from potential.services.protocols import LLMNormalizer

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Suggestion:
    code: str
    label: str
    reason_ru: str
    reason_uz: str


class _SuggestionDict(TypedDict):
    """FSM-data shape for persisted suggestions -- survives Redis round-trip."""

    code: str
    label: str
    reason_ru: str
    reason_uz: str


class _SugAction(StrEnum):
    PICK = "pick"
    MANUAL = "manual"


class SugCb(CallbackData, prefix="sug"):
    action: _SugAction
    idx: int = 0   # index into Suggestions list; 0 for MANUAL (ignored)


AsyncSuggestionBuilder = Callable[[int, int, str], Awaitable[list[Suggestion]]]
AsyncPromptGetter = Callable[[int, int, str], Awaitable[str]]
OnSuggestionPicked = Callable[[SaveContext, Suggestion], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class PreconfirmConfig:
    states: type[StatesGroup]                # must define step0_suggestions + 4 inner states
    entry_filter: Filter
    prompt_text: AsyncPromptGetter           # "Возможные причины..."
    suggestion_builder: AsyncSuggestionBuilder
    manual_button_label: str                 # "✏️ Своя причина"
    btn_cancel_label: str
    on_suggestion_picked: OnSuggestionPicked
    text_input: TextInputLLMConfig           # inner config (re-used)
    cancel_to: Callable[[Bot, int, int, int], Awaitable[None]]
    entity_id_key: str = "contact_id"


def create_preconfirm_router(
    config: PreconfirmConfig, *, llm: LLMNormalizer,
) -> Router:
    router = Router(name=f"preconfirm:{config.states.__full_group_name__}")
    # Include the inner TextInputWithLLMFlow as a child router -- FSM states
    # must be unique between step-0 and inner states (enforced by the config
    # author using the same StatesGroup with disjoint state names).
    router.include_router(create_text_input_llm_router(config.text_input, llm=llm))

    def _kb(suggestions: list[Suggestion]) -> InlineKeyboardMarkup:
        rows: list[list[InlineKeyboardButton]] = []
        for idx, s in enumerate(suggestions):
            rows.append([
                InlineKeyboardButton(
                    text=s.label,
                    callback_data=SugCb(action=_SugAction.PICK, idx=idx).pack(),
                ),
            ])
        rows.append([
            InlineKeyboardButton(
                text=config.manual_button_label,
                callback_data=SugCb(action=_SugAction.MANUAL).pack(),
            ),
        ])
        rows.append([
            InlineKeyboardButton(
                text=config.btn_cancel_label,
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    @router.callback_query(config.entry_filter)
    async def _on_entry(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None and cb.bot is not None and cb.message is not None
        data = await state.get_data()
        entity_id = int(data[config.entity_id_key])
        lang = _lang_var.get()
        suggestions = await config.suggestion_builder(
            cb.from_user.id, entity_id, lang,
        )
        text = await config.prompt_text(cb.from_user.id, entity_id, lang)
        # Persist suggestions so PICK callback can look up by index across restarts.
        await state.update_data(
            entry_thread_id=cb.message.message_thread_id or 0,
            entry_msg_id=cb.message.message_id,
            suggestions=[
                {"code": s.code, "label": s.label,
                 "reason_ru": s.reason_ru, "reason_uz": s.reason_uz}
                for s in suggestions
            ],
        )
        await state.set_state(config.states.step0_suggestions)
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=cb.message.message_id,
            text=text,
            reply_markup=_kb(suggestions),
        )

    @router.callback_query(
        config.states.step0_suggestions,
        SugCb.filter(F.action == _SugAction.PICK),
    )
    async def _on_pick(
        cb: CallbackQuery, callback_data: SugCb, state: FSMContext,
    ) -> None:
        assert cb.from_user is not None
        data = await state.get_data()
        raw = data["suggestions"]
        if callback_data.idx >= len(raw):
            logger.warning(
                "preconfirm_stale_pick",
                telegram_id=cb.from_user.id,
                idx=callback_data.idx,
                available=len(raw),
            )
            return
        s_raw = raw[callback_data.idx]
        suggestion = Suggestion(
            code=s_raw["code"], label=s_raw["label"],
            reason_ru=s_raw["reason_ru"], reason_uz=s_raw["reason_uz"],
        )
        lang = str(data.get("source_lang") or _lang_var.get())
        ctx = SaveContext(
            telegram_id=cb.from_user.id,
            entity_id=int(data[config.entity_id_key]),
            thread_id=int(data["entry_thread_id"]),
            entry_msg_id=int(data["entry_msg_id"]),
            reason_ru=suggestion.reason_ru,
            reason_uz=suggestion.reason_uz,
            original_lang=lang,
            normalized_by_llm=False,
        )
        await state.clear()
        await config.on_suggestion_picked(ctx, suggestion)

    @router.callback_query(
        config.states.step0_suggestions,
        SugCb.filter(F.action == _SugAction.MANUAL),
    )
    async def _on_manual_fallthrough(cb: CallbackQuery, state: FSMContext) -> None:
        # Switch state to inner flow's waiting_input; inner router owns the rest.
        assert cb.from_user is not None and cb.bot is not None
        data = await state.get_data()
        lang = _lang_var.get()
        text = await config.text_input.prompt_text(
            cb.from_user.id, int(data["contact_id"]), lang,
        )
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(
                text=config.btn_cancel_label,
                callback_data=FlowStepCb(step=FlowStepAction.CANCEL).pack(),
            ),
        ]])
        await state.set_state(config.text_input.states.waiting_input)
        await edit_message(
            cb.bot,
            chat_id=cb.from_user.id,
            message_id=int(data["entry_msg_id"]),
            text=text,
            reply_markup=kb,
        )

    @router.callback_query(
        config.states.step0_suggestions,
        FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    )
    async def _on_cancel_step0(cb: CallbackQuery, state: FSMContext) -> None:
        assert cb.from_user is not None and cb.bot is not None
        data = await state.get_data()
        msg_id = int(data.get("entry_msg_id", 0))
        thread_id = int(data.get("entry_thread_id", 0))
        await state.clear()
        await config.cancel_to(cb.bot, cb.from_user.id, thread_id, msg_id)

    return router
```

- [ ] **Step 7.4: Re-export + run tests**

Extend `libs/flows/__init__.py`:

```python
from libs.flows.preconfirm import PreconfirmConfig, Suggestion, create_preconfirm_router

__all__ = [
    "DatePickerConfig",
    "PreconfirmConfig",
    "SaveContext",
    "Suggestion",
    "TextInputLLMConfig",
    "create_date_picker_router",
    "create_preconfirm_router",
    "create_text_input_llm_router",
]
```

Run: `uv run pytest tests/libs/flows/test_preconfirm.py -v`
Expected: 6 scenarios pass.

- [ ] **Step 7.5: Commit**

```bash
git add libs/flows/preconfirm.py libs/flows/__init__.py tests/libs/flows/test_preconfirm.py
git commit -m "feat(s3): PreconfirmTextInputFlow constructor -- step-0 suggestions + nested TextInputWithLLMFlow"
```

---

## Task 7.4: Pre-mortem hardening (cover known fragilities)

Before declaring the phase done, verify these pre-emptive mitigations are in place:

- [ ] **PM-S3-1: `events_isolation` invariant**
  Add a module-level import-time assertion in `libs/flows/text_input_llm.py`:
  ```python
  # Safety: the flow relies on Dispatcher(events_isolation=...) serializing
  # concurrent clicks per FSM key. main.py enables this (S1b). If a future
  # refactor disables isolation for throughput, parallel LLM calls + double
  # state writes corrupt the flow -- document this with a WARNING comment at
  # the top of _on_input.
  ```
  Separately, `tests/call_bot/test_main.py` already asserts `events_isolation` on the Dispatcher — reference the test id in the comment so the linkage is traceable.

- [ ] **PM-S3-2: StatesGroup four-name invariant**
  `TextInputLLMConfig.__post_init__` checks for 4 required state names. The failure mode is early (at config construction), which is good. To shorten the blast radius for S4–S6 consumers, add an example in the config docstring showing the exact 4 required names. S4+ plans MUST include a test per consumer: `test_build_config_raises_on_missing_state`.

- [ ] **PM-S3-3: NormalizedPair schema drift**
  Gemini JSON schema mode **guarantees** the output matches `NormalizedPair` per Google docs. If a future SDK version relaxes this, our fallback is `NormalizedPair.model_validate_json(response.text)` — this raises `ValidationError` on bad JSON. `ValidationError` is NOT in the stamina retry list. Add `pydantic.ValidationError` to the `retryable` tuple in `_call_with_retry` so drift triggers retries (cheap enough for 3 attempts) and eventually falls through to graceful degradation.

- [ ] **PM-S3-4: `on_save` + `state.clear()` ordering**
  Current order: `await state.clear(); await config.on_save(ctx)`. If `on_save` raises, FSM is already cleared — trainee taps the card, sees fresh flow entry (safe). If we swapped the order and `state.clear` failed after a successful DB write, we'd double-save on retry. **Lock this in** via a comment on `_on_save_llm` + `_on_save_manual` + preconfirm `_on_pick` explaining why state.clear goes first.

- [ ] **PM-S3-5: aiogram-calendar version pin**
  Pin `aiogram-calendar>=0.6.0,<0.8.0` in `pyproject.toml` to guard against breaking API changes. Add a migration checklist entry to `.claude/rules/development-plan.md` for "after aiogram-calendar upgrade: re-run `tests/libs/flows/test_date_picker.py`".

- [ ] **PM-S3-6: AsyncMock(spec=) drift**
  When the LLM Protocol grows a method (future fallback provider), `AsyncMock(spec=GeminiLLMNormalizer)` keeps passing `isinstance(mock, LLMNormalizer)` only if `GeminiLLMNormalizer` is updated first. Add a test `test_protocol_method_count_matches_concrete` that asserts `len({m for m in dir(LLMNormalizer) if not m.startswith("_")}) == len({m for m in dir(GeminiLLMNormalizer) if not m.startswith("_")})` — fails if the Protocol grows without the concrete class updating.

---

## Task 7.5: Async-safety audit (explicit checkpoint)

**Why:** S3 introduces LLM network calls + FSM state transitions + message deletions. Each crosses an `await` and is a potential cancellation / ordering bug. Verify before post-work.

- [ ] **Step 7.5.1: No bare `create_task`** — grep `libs/flows/` + `potential/services/llm_normalizer.py` for `create_task` without an enclosing `TaskGroup` or `_pending.add`. Expected: zero hits.
- [ ] **Step 7.5.2: No `wait_for`** — `grep -r "asyncio.wait_for" libs/flows/ potential/services/`. Expected: zero hits (stamina timeout replaces it; otherwise use `asyncio.timeout`).
- [ ] **Step 7.5.3: No `time.sleep` / sync file I/O** — `grep -rE "time\.sleep|\.read_text\(|\.write_text\(|open\(" libs/flows/`. Expected: zero hits.
- [ ] **Step 7.5.4: `CancelledError` re-raised in every `try/except`** — inspect every `try` block in S3 files. Each must either catch specific aiogram/httpx/genai exceptions, or catch `asyncio.CancelledError` with a bare `raise`. No `except Exception:` / `except:` / `except BaseException:`.
- [ ] **Step 7.5.5: contextvars preserved** — `_lang_var` is read inside handlers. Since aiogram calls handlers via `create_task`, the context is auto-copied. Document this in the plan's final commit message as a known assumption.
- [ ] **Step 7.5.6: FSM restart-resilience covered** — confirm `test_restart_resilience_state_preserved` in `test_text_input_llm.py` exists and asserts state survives a new `Dispatcher` + fresh `RedisStorage` pointing at the same `FakeRedis`.

---

## Task 8: Confirm no dead code, no stray imports, mypy/ruff clean

**Files:**
- All files touched by Tasks 1–7.

- [ ] **Step 8.1: Run ruff**

Run: `uv run ruff check libs/flows/ potential/models/llm.py potential/services/llm_normalizer.py potential/providers/llm_normalizer.py tests/libs/flows/ tests/potential/models/test_llm.py tests/potential/services/test_llm_normalizer.py tests/potential/providers/test_llm_normalizer_provider.py`
Expected: 0 issues.

- [ ] **Step 8.2: Run ruff format**

Run: same paths with `ruff format --check`. Expected 0 changes; if any, run `ruff format` and commit as `chore(s3): apply ruff format`.

- [ ] **Step 8.3: Run mypy**

Run: `uv run mypy libs/flows/ potential/models/llm.py potential/services/llm_normalizer.py potential/providers/llm_normalizer.py`
Expected: 0 errors.

- [ ] **Step 8.4: Full suite**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ -x -q`
Expected: ≥1548 + all S3 new tests green.

- [ ] **Step 8.5: Commit if any formatting applied**

```bash
git status
# commit only if dirty
git commit -am "chore(s3): ruff format pass"
```

---

## Task 9: Spec + rules updates (MANDATORY per dev-plan 1.1)

**Files:**
- Modify: `docs/potential/architecture.md`, `docs/potential/potential-pipeline.md`, `.claude/rules/project-structure.md`, `.claude/rules/dependency-injection.md`, `.claude/rules/development-plan.md`, `PROGRESS.md`

- [ ] **Step 9.1: architecture.md — mark §17 S3 DONE**

Replace in §17:

```markdown
5. 🔜 Phase S3 — LLM infrastructure + 3 FSM конструктора
```

with:

```markdown
5. ✅ **Phase S3 — DONE (2026-04-21).** План: `docs/plans/2026-04-21-phase-s3-llm-and-flow-constructors.md`. Реализовано: `LLMNormalizer` (Gemini 2.5 Flash-Lite, structured output ru+uz, stamina retry 3× + graceful degradation), три конструктора в `libs/flows/` (`TextInputWithLLMFlow`, `DatePickerFlow`, `PreconfirmTextInputFlow`), `NormalizedResult` + `NormalizedPair` модели, `LLMNormalizerProvider` (APP). `popup_if` + `compute_hint` из S2 переиспользуются. Вся логика FSM-флоу ложится в `RedisStorage` → бот рестартует, trainee возвращается к ровно тому же шагу с сохранёнными данными.
```

Re-read §3.12 + §4.1-4.3 side-by-side with implemented code. Fix **implementation** (not spec) on any drift except where the spec is wrong on facts (e.g. rename `source_lang` → `original_lang` in the code only if the spec also uses `original_lang`; otherwise no change).

- [ ] **Step 9.2: potential-pipeline.md — verify FSM+LLM section wording**

Open the "Общий паттерн: FSM ввод текста с LLM-нормализацией" section. Confirm the four-step mental model matches code:
- Шаг 1 → `waiting_input`
- Шаг 2 → `waiting_confirm`
- Шаг 2а → `waiting_manual`
- Шаг 2б → `waiting_manual_confirm`

Edit only on drift.

- [ ] **Step 9.3: project-structure.md — add S3 files**

Under the `libs/` block add:

```
libs/flows/                      # Generic FSM flow constructors (Phase S3)
  __init__.py                    # re-exports + __all__
  text_input_llm.py              # TextInputWithLLMFlow (4 states + LLM confirm + manual fallback)
  date_picker.py                 # DatePickerFlow (aiogram_calendar wrapper + cancel)
  preconfirm.py                  # PreconfirmTextInputFlow (step-0 suggestions + nested text_input_llm)
```

Under `potential/services/` add `llm_normalizer.py`. Under `potential/models/` add `llm.py`. Under `potential/providers/` add `llm_normalizer.py`.

- [ ] **Step 9.4: dependency-injection.md — add §21**

Append under "MEDIUM" (after §20):

```markdown
21. **LLMNormalizerProvider (Phase S3)** — `potential/providers/llm_normalizer.py`: APP scope, `LLMNormalizerProvider` provides single `LLMNormalizer` instance. Reads `Settings.gemini_api_key`. Non-yield provider (no teardown — google-genai client is stateless). Raises `ValueError` at first resolution if `gemini_api_key` is empty; the startup healthcheck surfaces this before any trainee interaction. Used by all 14 FSM+LLM flows (12 `TextInputWithLLMFlow` + 2 `PreconfirmTextInputFlow`) in S4–S6.
```

- [ ] **Step 9.5: development-plan.md — move Phase S3 out of pending**

Move the "Phase S3" block out of "### potential" pending and add a one-liner under the completed S2 reference in §17.

- [ ] **Step 9.6: PROGRESS.md — append Phase S3 section**

Use the S2 Phase entry as a template: Goal, Plan, Created files, Modified files, How It Works, Key Decisions, Test Results.

- [ ] **Step 9.7: Commit**

```bash
git add docs/potential/architecture.md docs/potential/potential-pipeline.md .claude/rules/project-structure.md .claude/rules/dependency-injection.md .claude/rules/development-plan.md PROGRESS.md
git commit -m "docs(s3): sync specs + rules + PROGRESS.md for Phase S3 completion"
```

---

## Task 10: Post-work sequence (MANDATORY — never skip, never reorder)

Per `CLAUDE.md` + `.claude/rules/development-plan.md` §3.2:

- [ ] **Step 10.1: `/lint`** — ruff + mypy + PyCharm diagnostics on changed Python files. Fix all issues.
- [ ] **Step 10.2: `/test-quality`** — hypothesis + manual mutation analysis. Kill ≥80% of mutations; document surviving mutations as intentional (defensive code, error logging, etc.). Focus manual mutation on:
  - `potential/services/llm_normalizer.py` — flip `if not stripped` to `if stripped`, flip `normalized_by_llm=True/False`, swap `reason_ru` / `reason_uz` assignment, change `attempts=3` to `attempts=1`, remove the `except asyncio.CancelledError: raise` branch — each MUST break a test.
  - `libs/flows/text_input_llm.py` — flip `config.llm_failed_text if result.llm_failed else config.confirm_text` ternary, swap `SAVE` vs `EDIT` handlers, remove `state.clear()` before `on_save` — each MUST break a test.
  - `libs/flows/preconfirm.py` — change `if callback_data.idx >= len(raw)` boundary, remove the `state.clear()` before `on_suggestion_picked` — each MUST break a test.
  Surviving mutants are acceptable only when they correspond to defensive code (error-path logging, fire-and-forget set.add, no-op branches). Document each in the commit message.
- [ ] **Step 10.3: `/audit`** — complexity, dead code, security, typing, error handling audit on S3-touched files.
- [ ] **Step 10.4: `/pr-review-toolkit:review-pr`** — multi-agent diff review. Fix findings.
- [ ] **Step 10.5: `/commit`** — final commit if any fixes from 10.1–10.4 remain uncommitted.
- [ ] **Step 10.6: `/progress`** — refresh `PROGRESS.md` if the review cycle revised anything material.

---

## Task 11: Manual verification (cannot be automated — pre-merge gate)

- [ ] **Step 11.1: Phase 0.5 quality + latency sanity (architecture.md §14.4)**

Write a throwaway script `scripts/s3_llm_sanity.py` (DO NOT COMMIT — delete after run) that:
1. Instantiates `LLMNormalizer` from `Settings()`.
2. Iterates over 50 pre-defined uz/ru phrases (mix of: medical terms, casual slang, long complaint sentences, one-word labels, mixed-script).
3. For each phrase, measures latency (monotonic perf_counter) and records `reason_ru`, `reason_uz`, `normalized_by_llm`, `llm_failed`.
4. Owner / trainee sample reviewer rates each output as OK / Not OK.
5. Gate: ≥70% OK across both languages **AND** median latency ≤2.5s, p95 ≤5s. If either fails, pause S3 merge and escalate per §14.4 (try full Flash, then Claude Haiku — alternate `LLMNormalizer` implementation wired via `LLMNormalizerProvider` swap).

- [ ] **Step 11.2: Containerized smoke (optional if `.env` has key)**

`docker compose up -d` locally, exec into `api` container, run `python -c "from potential.services.llm_normalizer import LLMNormalizer; import os, asyncio; n = LLMNormalizer(api_key=os.environ['GEMINI_API_KEY']); print(asyncio.run(n.normalize_bilingual('плохо себя чувствую', source_lang='ru')))"`. Expect bilingual output within ≤5s.

- [ ] **Step 11.3: Document smoke results in PROGRESS.md** under "Test Results".

---

## Task 12: Final commit + cleanup

- [ ] **Step 12.1: Delete `scripts/s3_llm_sanity.py` if still present**

```bash
rm -f scripts/s3_llm_sanity.py
git status
```

- [ ] **Step 12.2: Verify all Phase S3 acceptance criteria**

Checklist:
- [ ] `LLMNormalizer.normalize_bilingual()` returns `NormalizedResult` on success and degradation paths.
- [ ] `TextInputWithLLMFlow` cycles full 4-state machine + LLM + manual fallback + cancel; state survives Dispatcher restart.
- [ ] `DatePickerFlow` shows bilingual title, invokes `on_selected(date)`, supports cancel.
- [ ] `PreconfirmTextInputFlow` shows suggestions, fast-save via pick, falls through to `TextInputWithLLMFlow` on `✏️`.
- [ ] `LLMNormalizerProvider` is APP scope, one instance per process; rejects empty key.
- [ ] Full test suite green: `tests/call_bot/ tests/libs/ tests/potential/`.
- [ ] Ruff + mypy clean on S3 files.
- [ ] `docs/potential/architecture.md §17` marks S3 DONE.
- [ ] `docs/potential/potential-pipeline.md` FSM+LLM section matches code.
- [ ] `.claude/rules/project-structure.md`, `dependency-injection.md`, `development-plan.md` updated.
- [ ] `PROGRESS.md` has a Phase S3 entry.
- [ ] Phase 0.5 quality + latency gate passed (Task 11).

- [ ] **Step 12.3: Tag the phase in `git log`**

```bash
git log --oneline -5
# Confirm S3 commits are all on master.
```

---

## Skill Review Provenance (development-plan.md §2.1 + §2.2 compliance)

This plan was authored and then refined against each of the mandatory skills listed in `.claude/rules/development-plan.md` §2.1 and §2.2 in order. Refinement notes:

| Skill | Resulting change |
|---|---|
| `python-design-patterns` | Added `LLMNormalizer` Protocol + `GeminiLLMNormalizer` concrete pair per Strategy + architecture §14.4 swap-provider plan; `AnyOf` in provider. |
| `python-performance` | Added `asyncio.Semaphore(5)` to cap concurrent Gemini requests + dedicated bounded-concurrency test. |
| `postgres-patterns` | Confirmed no DB changes; documented short-transaction discipline (LLM call outside transaction boundary). |
| `python-layered-architecture` | Renamed `contact_id` → `entity_id` in `SaveContext` to keep `libs/flows/` domain-agnostic; only cross-boundary import is `potential.services.protocols.LLMNormalizer`. |
| `python-idioms` | Narrowed `except Exception` around `msg.delete()` to `TelegramAPIError`. |
| `async-python-patterns` | Added explicit async-safety audit checkpoint (Task 7.5) — no bare `create_task`, no `wait_for`, `CancelledError` always re-raised. |
| `error-handling-patterns` | Switched `logger.error("llm_failed", ...)` → `logger.exception(...)` for traceback; documented graceful degradation vs silent-default distinction. |
| `fastapi-patterns` | N/A — no new HTTP routes in S3. |
| `docker-patterns` | Verified `GEMINI_API_KEY` already plumbed via `.github/workflows/deploy.yml:134`. |
| `docker-networking-images` | Verified outbound to `generativelanguage.googleapis.com` works on default bridge. |
| `redis-patterns` | Added `fake_redis_storage` fixture using `FakeRedis` + `DefaultKeyBuilder(with_destiny=True, with_bot_id=True)` for production-parity restart-resilience test. |
| `telegram-features` | Switched all `bot.edit_message_text(...)` calls to `libs.telegram.edit_message.edit_message(...)` — inherits "not modified" debug-log swallow + topic-dead recovery. |
| `structured-logging` | Added `llm_call_succeeded` (INFO, latency_ms) and `llm_call_retried` (WARNING, attempt) via `stamina.retry_context` per arch §3.13. |
| `tighten-types` | Added class-attribute type annotations on `GeminiLLMNormalizer` alongside `__slots__`; introduced `_SuggestionDict` TypedDict for preconfirm FSM data. |
| `try-except` | Verified every try/except is minimally scoped with specific exception types; no KeyError/AttributeError/TypeError by-catches. |
| `pre-mortem` | Added Task 7.4 with six pre-mortem hardenings: events_isolation comment, StatesGroup invariant example, `ValidationError` added to retryable, state.clear-before-on_save comment, `aiogram-calendar>=0.6.0,<0.8.0` pin, Protocol/concrete parity test. |
| `python-testing-strategies` | Added `_enable_retries` autouse fixture for `TestGracefulDegradation` class so stamina retries actually run (root conftest flattens them). |
| `test-quality` | Added `test_property_llm_failed_always_equalizes_ru_uz` hypothesis invariant test + `test_logs_llm_call_succeeded_with_latency` log-assertion test; enumerated manual-mutation targets in Task 10.2. |

All reviews executed in the main context as required by `.claude/rules/development-plan.md` §2.1 rule "Never delegate skill reading to subagents".
