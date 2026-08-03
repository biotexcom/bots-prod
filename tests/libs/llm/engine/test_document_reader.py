import dataclasses
import json
from unittest.mock import AsyncMock

import pytest
import structlog
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis
from hypothesis import given, settings
from hypothesis import strategies as st

from libs.files.model import FileRecord
from libs.llm.engine.document_reader import (
    DocumentFacts,
    DocumentReaderService,
    parse_document_reply,
)

# lab-one §4.19: the LAB arm is Gemini-ONLY now, so these fallback-mechanics
# tests run on MANAGER_ANALYSES — the surface that still has a fallback. The
# lab's no-fallback rule has its own tests in tests/libs/vision/test_route.py.
from libs.models.enums import FileCategory, FileSource, Surface
from libs.vision.errors import InfraErrorCause

_BASE_RECORD = FileRecord(
    id=1,
    contact_id=None,
    category=FileCategory.UNCLASSIFIED,
    telegram_file_id="F",
    gs_uri="gs://b/k",
    content_hash="h",
    mime="image/jpeg",
    size_bytes=1,
    source=FileSource.LAB,
    created_by=1,
)


def _reader(facts: DocumentFacts) -> AsyncMock:
    r = AsyncMock()
    r.read.return_value = facts
    return r


def _record(**over: object) -> FileRecord:
    return dataclasses.replace(_BASE_RECORD, **over)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "raw",
    [
        '{"doc_type": "analysis_form", '
        '"fields": {"name": "Karimova", "hemoglobin": "120"}}',
        '```json\n{"doc_type": "analysis_form", '
        '"fields": {"name": "Karimova", "hemoglobin": "120"}}\n```',
        "Here is the result:\n```\n"
        '{"doc_type":"analysis_form",'
        '"fields":{"name":"Karimova","hemoglobin":"120"}}\n```',
    ],
)
def test_parse_recovers_fenced_and_prefixed_json(raw: str) -> None:
    facts = parse_document_reply(raw)
    assert facts.parse_ok is True
    assert facts.doc_type == "analysis_form"
    assert facts.fields["hemoglobin"] == "120"


@pytest.mark.parametrize("raw", ["", "not json at all", "{broken", "[]", "null"])
def test_parse_survives_malformed_reply(raw: str) -> None:
    facts = parse_document_reply(raw)
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"
    assert facts.fields == {}
    assert facts.raw == raw


def test_second_object_in_tail_recovered() -> None:
    facts = parse_document_reply(
        '{"doc_type": "passport", "fields": {}} Дополнительно: {"note": "x"}'
    )
    assert facts.parse_ok and facts.doc_type == "passport"


def test_stray_closing_brace_recovered() -> None:
    facts = parse_document_reply('{"doc_type": "passport"}}')
    assert facts.parse_ok and facts.doc_type == "passport"


def test_truncated_json_still_unreadable() -> None:
    facts = parse_document_reply('{"doc_type": "passp')
    assert not facts.parse_ok and facts.doc_type == "unreadable"


def test_parse_valid_dict_without_doc_type_defaults_to_unknown() -> None:
    # A well-formed JSON object that simply omits doc_type still parses OK; the
    # type defaults to "unknown" (NOT "unreadable" — the doc WAS read).
    facts = parse_document_reply('{"fields": {"name": "Karimova"}}')
    assert facts.parse_ok is True
    assert facts.doc_type == "unknown"
    assert facts.fields == {"name": "Karimova"}


@pytest.mark.parametrize(
    "raw",
    [
        '{"doc_type": "passport"}',  # fields key absent
        '{"doc_type": "passport", "fields": "oops"}',  # fields not an object
        '{"doc_type": "passport", "fields": [1, 2]}',  # fields a list
    ],
)
def test_parse_valid_dict_with_bad_fields_yields_empty_fields(raw: str) -> None:
    # Missing or wrongly-typed "fields" → parse still succeeds with no fields,
    # never a crash and never a silent "unreadable".
    facts = parse_document_reply(raw)
    assert facts.parse_ok is True
    assert facts.doc_type == "passport"
    assert facts.fields == {}


# ---- parser properties (Post-work /test-quality) ----------------------------


@given(text=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=400))
@settings(max_examples=200, deadline=None)
def test_parse_never_raises_and_failure_is_always_unreadable(text: str) -> None:
    facts = parse_document_reply(text)
    assert facts.raw == text
    if not facts.parse_ok:
        assert facts.doc_type == "unreadable"
        assert facts.fields == {}


@given(
    doc_type=st.text(
        alphabet=st.characters(blacklist_categories=["Cs"], blacklist_characters="{}"),
        min_size=1,
        max_size=30,
    ),
    prefix=st.text(
        alphabet=st.characters(blacklist_categories=["Cs"], blacklist_characters="{}"),
        max_size=60,
    ),
    suffix=st.text(alphabet=st.characters(blacklist_categories=["Cs"]), max_size=60),
)
@settings(max_examples=200, deadline=None)
def test_parse_extracts_first_object_under_any_wrapping(
    doc_type: str, prefix: str, suffix: str
) -> None:
    # Any prose prefix (no braces) + any tail after the FIRST complete object —
    # raw_decode-first must still recover the object (1c §4.12).
    payload = json.dumps({"doc_type": doc_type, "fields": {}}, ensure_ascii=False)
    facts = parse_document_reply(f"{prefix}{payload}{suffix}")
    assert facts.parse_ok is True
    assert facts.doc_type == doc_type


async def test_read_resolves_fileref_and_uses_primary() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(
        contact_id=7, telegram_file_id="F1", mime="application/pdf", size_bytes=9
    )
    primary = _reader(DocumentFacts(doc_type="analysis_form", parse_ok=True))
    fallback = _reader(DocumentFacts(doc_type="unreadable"))
    svc = DocumentReaderService(gemini=primary, claude=fallback, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F1", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "analysis_form"
    fallback.read.assert_not_awaited()
    ref = primary.read.call_args.kwargs["ref"]
    assert ref.gs_uri == "gs://b/k"
    assert ref.mime == "application/pdf"
    assert primary.read.call_args.kwargs["contact_id"] == 7


async def test_read_falls_back_when_primary_unreadable() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    primary = _reader(DocumentFacts(doc_type="unreadable"))
    fallback = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    svc = DocumentReaderService(gemini=primary, claude=fallback, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "passport"
    fallback.read.assert_awaited_once()


async def test_read_dead_letters_when_both_unreadable() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts(doc_type="unreadable")),
        claude=_reader(DocumentFacts(doc_type="unreadable")),
        files_repo=files,
    )
    with structlog.testing.capture_logs() as logs:
        facts = await svc.read(
            telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
        )
    assert facts.doc_type == "unreadable"
    # A genuinely-unreadable document is a WARNING business outcome, NOT an
    # error-topic page (regression guard — it used to page via log_claude_error).
    dead_letter = [log for log in logs if log["event"] == "document_read_dead_letter"]
    assert dead_letter and all(log["log_level"] == "warning" for log in dead_letter)


async def test_read_missing_file_id_is_error_not_silent() -> None:
    svc = DocumentReaderService(
        gemini=AsyncMock(), claude=AsyncMock(), files_repo=AsyncMock()
    )
    with structlog.testing.capture_logs() as logs:
        facts = await svc.read(
            telegram_id=1, prompt="x", file_id=None, surface=Surface.MANAGER_ANALYSES
        )
    assert facts.doc_type == "unreadable"
    assert any(log["log_level"] == "error" for log in logs)


async def test_read_unknown_file_id_is_error_not_silent() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = None
    svc = DocumentReaderService(
        gemini=AsyncMock(), claude=AsyncMock(), files_repo=files
    )
    with structlog.testing.capture_logs() as logs:
        facts = await svc.read(
            telegram_id=1, prompt="x", file_id="ghost", surface=Surface.MANAGER_ANALYSES
        )
    assert facts.doc_type == "unreadable"
    assert any(log["log_level"] == "error" for log in logs)


def test_parse_keeps_full_structured_object() -> None:
    raw = (
        '```json\n{"doc_type":"analysis_form","patient":"Rahmonova",'
        '"form_date":"2026-06-20","is_result":true,'
        '"analyses":[{"name":"TSH","value":"2.1","unit":"mIU/L",'
        '"reference":"0.4-4.0","flag":"normal"}]}\n```'
    )
    facts = parse_document_reply(raw)
    assert facts.parse_ok
    assert facts.structured["patient"] == "Rahmonova"
    assert facts.structured["analyses"][0]["flag"] == "normal"


def test_leading_stray_object_is_skipped_for_the_facts_object() -> None:
    # Silent-failure review [4]: a prose-echoed snippet before the real facts
    # must not masquerade as a successful "unknown" read — the scan skips
    # non-facts-shaped objects and still finds the real one.
    facts = parse_document_reply(
        'Например: {"note": "пример"} — вот результат: '
        '{"doc_type": "passport", "fields": {"name": "Karimova"}}'
    )
    assert facts.parse_ok is True
    assert facts.doc_type == "passport"


def test_only_non_facts_object_stays_unreadable_when_wrapped() -> None:
    # No facts-shaped object anywhere + garbage around → LOUD unreadable
    # (fallback eye / dead-letter), never a silent parse_ok="unknown".
    facts = parse_document_reply('prose {"note": "x"} more prose')
    assert facts.parse_ok is False
    assert facts.doc_type == "unreadable"


# ---- 1d Task 19: infra-error taxonomy + unreadable() factory + kill-switch ----


def test_unreadable_factory_identity() -> None:
    facts = DocumentFacts.unreadable()
    assert facts.doc_type == "unreadable"
    assert facts.parse_ok is False
    assert facts.infra_error is None
    caused = DocumentFacts.unreadable(cause=InfraErrorCause.GEMINI_API, raw="boom")
    assert caused.infra_error is InfraErrorCause.GEMINI_API
    assert caused.raw == "boom"


def _fake_redis() -> FakeRedis:
    return FakeRedis(server=FakeServer(), decode_responses=True)


def _svc_with_escalation(gemini_facts: DocumentFacts, claude_facts: DocumentFacts):  # type: ignore[no-untyped-def]
    from libs.vision.escalation import VisionEscalator

    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    redis = _fake_redis()
    return DocumentReaderService(
        gemini=_reader(gemini_facts),
        claude=_reader(claude_facts),
        files_repo=files,
        redis=redis,
        escalator=VisionEscalator(redis),
    )


async def test_taxonomy_degraded_pages_but_read_succeeds() -> None:
    # Case 1: Gemini infra-failed, Claude READ it → one throttled ERROR line;
    # the read still returns the facts.
    good = DocumentFacts(doc_type="analysis_form", parse_ok=True)
    svc = _svc_with_escalation(
        DocumentFacts.unreadable(cause=InfraErrorCause.GEMINI_API), good
    )
    with structlog.testing.capture_logs() as logs:
        out = await svc.read(
            telegram_id=1, prompt="p", file_id="F", surface=Surface.MANAGER_ANALYSES
        )
    assert out.doc_type == "analysis_form"
    errors = [e for e in logs if e["log_level"] == "error"]
    assert len(errors) == 1  # exactly one page per window
    assert "degraded" in str(errors[0])


async def test_taxonomy_both_down_pages_combined_line() -> None:
    # Case 3: both eyes down with causes → ONE "document not read" ERROR.
    svc = _svc_with_escalation(
        DocumentFacts.unreadable(cause=InfraErrorCause.GEMINI_API),
        DocumentFacts.unreadable(cause=InfraErrorCause.CREDIT),
    )
    with structlog.testing.capture_logs() as logs:
        await svc.read(
            telegram_id=1, prompt="p", file_id="F", surface=Surface.MANAGER_ANALYSES
        )
    errors = [e for e in logs if e["log_level"] == "error"]
    assert len(errors) == 1  # the double-page risk pin
    assert "document not read" in str(errors[0])
    assert "credit" in str(errors[0])


async def test_taxonomy_claude_credit_uses_claude_throttle_key() -> None:
    # The claude-vs-gemini source axis MUST pick the correct throttle bucket: a
    # Claude-credit signal (serious, separately throttled §D-4.14) must not be
    # merged into the gemini bucket, or a real credit page gets suppressed as a
    # gemini repeat. Pins document_reader.py's `source` branch (collapsing it to
    # always-"gemini" flips the key and fails here).
    from libs.vision.escalation import VisionEscalator

    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    redis = _fake_redis()
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts.unreadable(cause=InfraErrorCause.GEMINI_API)),
        claude=_reader(DocumentFacts.unreadable(cause=InfraErrorCause.CREDIT)),
        files_repo=files,
        redis=redis,
        escalator=VisionEscalator(redis),
    )
    await svc.read(
        telegram_id=1, prompt="p", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert await redis.get("vision:err:claude:credit") is not None
    assert await redis.get("vision:err:gemini:credit") is None


async def test_taxonomy_business_unreadable_stays_warning() -> None:
    # Case 4 (owner F4): a blurry photo pages NOBODY — dead-letter WARNING.
    svc = _svc_with_escalation(DocumentFacts.unreadable(), DocumentFacts.unreadable())
    with structlog.testing.capture_logs() as logs:
        await svc.read(
            telegram_id=1, prompt="p", file_id="F", surface=Surface.MANAGER_ANALYSES
        )
    assert not [e for e in logs if e["log_level"] == "error"]
    assert any(e["event"] == "document_read_dead_letter" for e in logs)


async def test_kill_switch_short_circuits() -> None:
    # C20: `SET vision:kill 1` = the ops lever — no adapter call happens.
    from libs.vision.escalation import VisionEscalator

    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    primary = _reader(DocumentFacts(doc_type="analysis_form", parse_ok=True))
    redis = _fake_redis()
    await redis.set("vision:kill", "1")
    svc = DocumentReaderService(
        gemini=primary,
        claude=_reader(DocumentFacts.unreadable()),
        files_repo=files,
        redis=redis,
        escalator=VisionEscalator(redis),
    )
    out = await svc.read(
        telegram_id=1, prompt="p", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert out.doc_type == "unreadable"
    primary.read.assert_not_awaited()


# ---- fix-2b §4.2: per-read routing -----------------------------------------


async def test_known_passport_label_reads_gemini_first() -> None:
    # vision-speed: the passport rule flipped to Gemini (~3.4 s median at 100 %
    # field accuracy on the 2026-07-31 bench); Claude stays the fallback.
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(category=FileCategory.PASSPORT)
    gemini = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    claude = _reader(DocumentFacts(doc_type="analysis_form", parse_ok=True))
    svc = DocumentReaderService(gemini=gemini, claude=claude, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "passport"
    claude.read.assert_not_awaited()


async def test_manager_surface_unclassified_reads_gemini_first() -> None:
    # A FRESH still-unclassified photo attached in the producer dialog: the
    # label race is unchanged, but the eye it falls back to is now Gemini —
    # the manager waits on this read (vision-speed §4.1).
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()  # UNCLASSIFIED
    gemini = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    claude = _reader(DocumentFacts(doc_type="analysis_form", parse_ok=True))
    svc = DocumentReaderService(gemini=gemini, claude=claude, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "passport"
    claude.read.assert_not_awaited()


async def test_video_reads_gemini_first_even_on_manager_surface() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(mime="video/mp4")
    gemini = _reader(DocumentFacts(doc_type="ultrasound", parse_ok=True))
    claude = _reader(DocumentFacts(doc_type="unreadable"))
    svc = DocumentReaderService(gemini=gemini, claude=claude, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "ultrasound"
    claude.read.assert_not_awaited()


async def test_a_passport_read_falls_back_to_claude() -> None:
    # vision-speed: the direction reversed with the rule — Gemini leads the
    # passport route and Claude is the eye that catches an unreadable primary.
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(category=FileCategory.PASSPORT)
    gemini = _reader(DocumentFacts(doc_type="unreadable"))
    claude = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    svc = DocumentReaderService(gemini=gemini, claude=claude, files_repo=files)
    facts = await svc.read(
        telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
    )
    assert facts.doc_type == "passport"
    claude.read.assert_awaited_once()


@pytest.fixture
def claude_primary_route(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force a CLAUDE-primary route into `DocumentReaderService`.

    vision-speed flipped every `RouteRule` to Gemini, so `route_vision_read`
    cannot produce a Claude-primary route any more — but the service still
    carries the role-swap branches that serve one (`document_reader.py`: the
    reader-order tuple and the cause-axis swap). The design keeps them so a
    future per-rule flip back needs no new vocabulary; this fixture keeps them
    GUARDED rather than letting a working branch rot into a naked promise.
    """
    from libs.models.enums import LlmProvider
    from libs.vision.route import RouteRule, VisionRoute

    monkeypatch.setattr(
        "libs.llm.engine.document_reader.route_vision_read",
        lambda **_kw: VisionRoute(
            primary=LlmProvider.CLAUDE, rule=RouteRule.KNOWN_PASSPORT
        ),
    )


async def test_degradation_page_names_actual_primary_claude(
    claude_primary_route: None,
) -> None:
    # Claude primary infra-fails, Gemini fallback reads it → ONE throttled
    # ERROR on the CLAUDE axis, line names the actual roles.
    from libs.vision.escalation import VisionEscalator

    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(category=FileCategory.PASSPORT)
    redis = _fake_redis()
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts(doc_type="passport", parse_ok=True)),
        claude=_reader(DocumentFacts.unreadable(cause=InfraErrorCause.CLAUDE_STREAM)),
        files_repo=files,
        redis=redis,
        escalator=VisionEscalator(redis),
    )
    with structlog.testing.capture_logs() as logs:
        out = await svc.read(
            telegram_id=1, prompt="p", file_id="F", surface=Surface.MANAGER_ANALYSES
        )
    assert out.doc_type == "passport"
    errors = [e for e in logs if e["log_level"] == "error"]
    assert len(errors) == 1
    assert "degraded" in str(errors[0])
    assert "claude" in str(errors[0])
    assert await redis.get("vision:err:claude:claude_stream") is not None


async def test_double_page_invariant_holds_for_claude_primary_order(
    claude_primary_route: None,
) -> None:
    # Both eyes down on the Claude-primary route → exactly ONE combined ERROR,
    # claude:{cause} axis (CREDIT is serious regardless of position).
    from libs.vision.escalation import VisionEscalator

    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record(category=FileCategory.PASSPORT)
    redis = _fake_redis()
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts.unreadable(cause=InfraErrorCause.GEMINI_API)),
        claude=_reader(DocumentFacts.unreadable(cause=InfraErrorCause.CREDIT)),
        files_repo=files,
        redis=redis,
        escalator=VisionEscalator(redis),
    )
    with structlog.testing.capture_logs() as logs:
        await svc.read(
            telegram_id=1, prompt="p", file_id="F", surface=Surface.MANAGER_ANALYSES
        )
    errors = [e for e in logs if e["log_level"] == "error"]
    assert len(errors) == 1
    assert "document not read" in str(errors[0])
    assert await redis.get("vision:err:claude:credit") is not None


async def test_started_log_carries_route_and_rule() -> None:
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()  # UNCLASSIFIED, image
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts(doc_type="analysis_form", parse_ok=True)),
        claude=_reader(DocumentFacts(doc_type="unreadable")),
        files_repo=files,
    )
    with structlog.testing.capture_logs() as logs:
        await svc.read(
            telegram_id=1, prompt="x", file_id="F", surface=Surface.MANAGER_ANALYSES
        )
    started = [e for e in logs if e["event"] == "document_read_started"]
    assert started and started[0]["route"] == "gemini"
    assert started[0]["rule"] == "manager_surface"
    assert started[0]["file_id"] == "F"


async def test_kill_switch_without_escalator_still_speaks() -> None:
    # REGRESSION (fix-2b Post-work): `document_read_started` moved BELOW the kill
    # check (C4), so the kill branch became the only thing that logs. It used to
    # call `self._escalator.escalate` directly under an `is not None` guard —
    # meaning an escalator-less construction (which the ctor still blesses)
    # returned `unreadable` having logged NOTHING at all. Route it through
    # `_escalate`, whose no-escalator path emits the honest WARNING.
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    redis = _fake_redis()
    await redis.set("vision:kill", "1")
    svc = DocumentReaderService(
        gemini=_reader(DocumentFacts(doc_type="analysis_form", parse_ok=True)),
        claude=_reader(DocumentFacts.unreadable()),
        files_repo=files,
        redis=redis,
        escalator=None,  # pre-1d construction — blessed by the ctor comment
    )
    with structlog.testing.capture_logs() as logs:
        out = await svc.read(
            telegram_id=1, prompt="p", file_id="F", surface=Surface.MANAGER_ANALYSES
        )
    assert out.doc_type == "unreadable"
    assert logs, "the kill branch must never return silently"
    unescalated = [e for e in logs if e["event"] == "vision_infra_error_unescalated"]
    assert unescalated and unescalated[0]["cause"] is InfraErrorCause.KILLED


async def test_read_forwards_the_response_schema_to_both_readers() -> None:
    # lab-one §4.23 post-work: the seam must PASS the schema through — it was
    # once accepted nowhere, so the enum constraint lived only in a unit test.
    files = AsyncMock()
    files.by_telegram_file_id.return_value = _record()
    primary = _reader(DocumentFacts(doc_type="unreadable"))
    fallback = _reader(DocumentFacts(doc_type="passport", parse_ok=True))
    svc = DocumentReaderService(gemini=primary, claude=fallback, files_repo=files)
    marker = object()
    await svc.read(
        telegram_id=1,
        prompt="x",
        file_id="F",
        surface=Surface.MANAGER_ANALYSES,
        response_schema=marker,  # type: ignore[arg-type]
    )
    assert primary.read.call_args.kwargs["response_schema"] is marker
    assert fallback.read.call_args.kwargs["response_schema"] is marker
