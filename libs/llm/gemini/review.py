"""The single Gemini reviewer call (design §4.6 step 2 — the ONLY code seam of
the orchestration loop). Everything around it (package/verify/synthesize/
owner-decide) is Claude-Code skill prose, not code."""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import replace
from pathlib import Path

import stamina
import structlog
from google.genai import errors, types
from pydantic import ValidationError

from libs.llm.gemini.client import REVIEW_SEMAPHORE
from libs.llm.gemini.config import GeminiConfig
from libs.llm.gemini.cost import (
    CostBreakdown,
    LedgerRow,
    append_ledger_row,
    usage_to_cost,
)
from libs.llm.gemini.schema import (
    GeminiReviewError,
    GeminiSchemaError,
    GeminiTruncatedError,
    ReviewInput,
    ReviewResult,
)
from libs.templates.claude_banners import ClaudeBannerTemplates, log_claude_error

logger = structlog.get_logger(__name__)

# Every HARM category OFF for internal medical text (design §4.1). BLOCK_NONE is
# the OFF threshold; the category list is the Vertex harm-category set.
_OFF_CATEGORIES: tuple[str, ...] = (
    "HARM_CATEGORY_HATE_SPEECH",
    "HARM_CATEGORY_DANGEROUS_CONTENT",
    "HARM_CATEGORY_HARASSMENT",
    "HARM_CATEGORY_SEXUALLY_EXPLICIT",
)

# thinking_level is a ThinkingLevel ENUM, not a str — map the config's string
# (kept str so config.py stays SDK-free, Clarify #4) to the enum here.
_THINKING: dict[str, types.ThinkingLevel] = {
    "high": types.ThinkingLevel.HIGH,
    "low": types.ThinkingLevel.LOW,
}


def _error_signal(exc: Exception) -> str:
    """A classification string for classify_error. For an SDK APIError use its
    numeric code + status (precise: 429/503/401 route correctly); otherwise the
    message text."""
    code = getattr(exc, "code", None)
    status = getattr(exc, "status", None)
    return f"{code} {status} {exc}" if code is not None else str(exc)


def build_contents(inp: ReviewInput) -> str:
    """The labelled prompt body — long inputs first (prompt-engineering
    baseline). The reviewer persona/rubric lives in the brain, not here."""
    return (
        f"ARTIFACT:\n{inp.document}\n\n"
        f"DIFF:\n{inp.diff}\n\n"
        f"RULES:\n{inp.rules}\n\n"
        f"SELF_REVIEW:\n{inp.self_review}\n"
    )


def build_generate_config(
    config: GeminiConfig,
    *,
    response_schema: type[ReviewResult],
    brain: str | None,
    cached_content: str | None,
) -> types.GenerateContentConfig:
    """Translate GeminiConfig primitives to the SDK config. Exactly one of
    `brain` (inline system_instruction) / `cached_content` must be set —
    passing both is a Vertex API error (design §4.3); passing neither leaves the
    reviewer with no persona."""
    if brain is not None and cached_content is not None:
        raise ValueError("pass brain OR cached_content, never both (Vertex API error)")
    if brain is None and cached_content is None:
        raise ValueError("either brain or cached_content is required")
    safety = (
        [
            types.SafetySetting(category=c, threshold="BLOCK_NONE")
            for c in _OFF_CATEGORIES
        ]
        if config.safety_off
        else None
    )
    # response_schema=<PydanticModel> is the documented path and the SDK
    # converts the nested ReviewResult (list[Finding] + Literal enums) to a
    # Gemini schema. IF a real Vertex call 400s with INVALID_ARGUMENT on the
    # schema (nested-model/$defs limitation), switch to the newer explicit path:
    # drop response_schema and pass
    #   response_json_schema=ReviewResult.model_json_schema()
    # (context7-confirmed alternative). A 400 degrades safely → GeminiReviewError
    # → skip-with-banner (never silent). Verify with the owner-manual GCP smoke
    # call in scripts/gemini-reviewer-setup.md.
    return types.GenerateContentConfig(
        system_instruction=brain,
        cached_content=cached_content,
        response_mime_type="application/json",
        response_schema=response_schema,
        temperature=config.temperature,
        seed=config.seed,
        candidate_count=config.candidate_count,
        max_output_tokens=config.max_output_tokens,
        thinking_config=types.ThinkingConfig(
            thinking_level=_THINKING[config.thinking_level]
        ),
        safety_settings=safety,
    )


def _write_ledger(
    ledger_path: Path,
    usage: object,
    model: str,
    phase: str,
    stage: str,
    *,
    findings_count: int,
    status: str,
) -> CostBreakdown:
    """usage → cost → one ledger row. A write failure (read-only mount, full
    disk) is logged (→ error topic) but NEVER propagated: the ledger is
    bookkeeping and must not discard a billed result."""
    breakdown = usage_to_cost(usage, model)
    try:
        append_ledger_row(
            ledger_path,
            LedgerRow(
                phase=phase,
                stage=stage,
                model=model,
                prompt_tok=breakdown.prompt_tok,
                candidates_tok=breakdown.candidates_tok,
                thoughts_tok=breakdown.thoughts_tok,
                cached_tok=breakdown.cached_tok,
                cost_usd=breakdown.cost_usd,
                findings_count=findings_count,
                status=status,
            ),
        )
    except OSError:
        logger.exception("gemini_ledger_write_failed", ledger_path=str(ledger_path))
    return breakdown


def _record_billed_failures(
    ledger_path: Path,
    usages: list[object],
    model: str,
    phase: str,
    stage: str,
) -> None:
    """Each unparseable 200 was billed (tokens produced) — record its cost so
    the ledger never undercounts real spend, whether the review ultimately
    failed or a later retry succeeded. One row per billed attempt."""
    for usage in usages:
        _write_ledger(
            ledger_path,
            usage,
            model,
            phase,
            stage,
            findings_count=0,
            status="unparseable",
        )


async def gemini_review(
    inp: ReviewInput,
    *,
    client: object,
    config: GeminiConfig,
    model: str,
    ledger_path: Path,
    phase: str,
    stage: str,
    brain: str | None = None,
    cached_content: str | None = None,
) -> ReviewResult:
    """Run ONE Level-2-lite review. Validate-and-retry on a bad parse (a 200
    whose JSON did not validate); transient 5xx are retried by the SDK client,
    NOT here. On retry exhaustion or a 4xx, classify + log once and raise
    GeminiReviewError (the caller surfaces 'review skipped')."""
    flow_run_id = uuid.uuid4().hex
    structlog.contextvars.bind_contextvars(flow_run_id=flow_run_id)
    contents = build_contents(inp)
    logger.info(
        "gemini_review_started",
        phase=phase,
        stage=stage,
        model=model,
        thinking_level=config.thinking_level,
        temperature=config.temperature,
        max_output_tokens=config.max_output_tokens,
        cached=cached_content is not None,
        doc_len=len(inp.document),
        diff_len=len(inp.diff),
        rules_len=len(inp.rules),
        self_review_len=len(inp.self_review),
    )
    logger.debug("gemini_review_payload", contents=contents)

    # Transient HTTP (408/429/5xx) is retried NATIVELY by the SDK (the client's
    # http_options retry_options, set in client.py). Here we retry ONLY a bad
    # parse: a 200 whose JSON didn't validate — re-calling may yield valid JSON.
    # Each such 200 is billed → stash its usage so its cost is still recorded.
    billed_failures: list[object] = []

    @stamina.retry(on=(GeminiSchemaError, ValidationError), attempts=2)
    async def _call() -> tuple[ReviewResult, object]:
        # Attempt-aware request (owner fix 2026-07-04): with a FIXED seed +
        # temperature 0.1 an identical retry is deterministic — the 16384-cap
        # incident re-billed the byte-identical truncation. A retry attempt
        # shifts the seed and pins the output to bare JSON; billed_failures
        # doubles as the attempt counter (one entry per prior unparseable 200).
        attempt = len(billed_failures)
        cfg = config if attempt == 0 else replace(config, seed=config.seed + attempt)
        body = (
            contents
            if attempt == 0
            else contents
            + "\n\nOutput ONLY the JSON object matching the response schema — "
            "no prose, no preamble."
        )
        gen_config = build_generate_config(
            cfg,
            response_schema=ReviewResult,
            brain=brain,
            cached_content=cached_content,
        )
        async with REVIEW_SEMAPHORE:
            resp = await client.aio.models.generate_content(  # type: ignore[attr-defined]
                model=model, contents=body, config=gen_config
            )
        candidates = getattr(resp, "candidates", None)
        finish_reason = (
            getattr(candidates[0], "finish_reason", None) if candidates else None
        )
        logger.debug(
            "gemini_review_raw",
            raw=getattr(resp, "text", None),
            finish_reason=str(finish_reason),
        )
        parsed = resp.parsed
        if parsed is None:
            billed_failures.append(resp.usage_metadata)
            truncated = finish_reason == types.FinishReason.MAX_TOKENS
            logger.warning(
                "gemini_review_retry",
                reason="truncated_max_tokens" if truncated else "unparseable_response",
                finish_reason=str(finish_reason),
                attempt=attempt,
                will_retry=not truncated,
            )
            if truncated:
                # Budget problem, not luck — an identical retry re-bills the
                # same truncation. Non-retryable by class (schema.py).
                raise GeminiTruncatedError(
                    "Gemini output truncated at max_output_tokens="
                    f"{cfg.max_output_tokens} (thinking counts against it)"
                )
            raise GeminiSchemaError("Gemini returned no parseable ReviewResult")
        return parsed, resp.usage_metadata

    try:
        result, usage = await _call()
    except (
        GeminiSchemaError,
        GeminiTruncatedError,
        ValidationError,
        errors.APIError,
    ) as exc:
        # Detailed + actionable: category + raw message + HTTP code/status so the
        # owner can diagnose from the Claude-Code session log (see the channel
        # note below). flow_run_id is already bound → all events correlate.
        log_claude_error(
            ClaudeBannerTemplates.classify_error(_error_signal(exc)),
            "gemini_review_failed",
            phase=phase,
            stage=stage,
            model=model,
            error=str(exc),
            code=getattr(exc, "code", None),
            status=getattr(exc, "status", None),
            kind=type(exc).__name__,
        )
        _record_billed_failures(ledger_path, billed_failures, model, phase, stage)
        raise GeminiReviewError(str(exc)) from exc

    # Enforce the mandatory-evidence discipline in Python (NOT via a schema
    # min_length, which risks a Vertex 400 on the nested response schema): a
    # finding with no verbatim quote is unverifiable → drop it and warn.
    kept = [f for f in result.findings if f.evidence_quote.strip()]
    if len(kept) != len(result.findings):
        logger.warning(
            "gemini_findings_without_evidence_dropped",
            dropped=len(result.findings) - len(kept),
        )
        result = result.model_copy(update={"findings": kept})

    # Record any billed-but-unparseable retries that preceded this success.
    _record_billed_failures(ledger_path, billed_failures, model, phase, stage)
    breakdown = _write_ledger(
        ledger_path,
        usage,
        model,
        phase,
        stage,
        findings_count=len(result.findings),
        status="ok",
    )
    sev = Counter(f.severity for f in result.findings)
    logger.info(
        "gemini_review_completed",
        phase=phase,
        stage=stage,
        findings_count=len(result.findings),
        verdict=result.verdict,
        critical=sev["critical"],
        warning=sev["warning"],
        suggestion=sev["suggestion"],
        prompt_tok=breakdown.prompt_tok,
        candidates_tok=breakdown.candidates_tok,
        thoughts_tok=breakdown.thoughts_tok,
        cached_tok=breakdown.cached_tok,
        cost_usd=breakdown.cost_usd,
        ledger_path=str(ledger_path),
    )
    return result
