"""ClaudeSonnet46LLMNormalizer — bilingual normalization via Anthropic SDK.

Phase S12 — replaces `GeminiLLMNormalizer` with Anthropic Claude Sonnet 4.6
via `AsyncAnthropic.messages.parse(output_format=NormalizedResult)`. Native
Pydantic structured output, prompt caching on the system prompt
(`cache_control={"type":"ephemeral"}`), bounded concurrency via
`asyncio.Semaphore(5)`, SDK built-in retry on transient errors.

The terminal-handler contract (per `error-handling.md §3` Handler Error
Matrix) is preserved: all SDK exceptions are caught here, logged once via
`logger.exception(...)`, and the call returns a `NormalizedResult` with
`llm_failed=True` + raw text fallback. Consumers MUST NOT catch exceptions
from these methods — they MUST check `result.llm_failed` instead.

Backward compatibility: `GeminiLLMNormalizer` is exported as an alias for
`ClaudeSonnet46LLMNormalizer` so existing isinstance/spec checks in tests +
type annotations on `LLMNormalizerProvider.AnyOf[…, GeminiLLMNormalizer]`
keep working through the S12 migration window. Removed in S13.
"""

from __future__ import annotations

import asyncio
from typing import Final, Literal

import anthropic
import pydantic
import structlog
from anthropic import AsyncAnthropic

from potential.models.llm import NormalizedResult

logger = structlog.get_logger(__name__)

# Module constants — `Final` makes intent clear and the type checker prevents
# accidental rebind. `_SYSTEM_PROMPT_FULL` is the cached prefix; `_SYSTEM_PROMPT_SHORT`
# is the Track-C-list ≤20-char compression prompt (Phase S11 contract).
_MODEL: Final[str] = "claude-sonnet-4-6"
_MAX_TOKENS: Final[int] = 1024
_SHORT_MAX: Final[int] = 20
_FULL_MAX: Final[int] = 500
_REQUEST_TIMEOUT_SECS: Final[float] = 10.0
_OUTER_TIMEOUT_SECS: Final[float] = 25.0


# ---------------------------------------------------------------------------
# System prompt — kept ≥2048 tokens with worked examples for Sonnet 4.6
# prompt-cache eligibility (per claude-api skill `shared/prompt-caching.md`,
# minimum cacheable prefix on Sonnet 4.6 is 2048 tokens; below that the
# cache_control hint silently does nothing). The 12 worked examples cover
# every consumer flow and pad the prompt comfortably past the 2048-token
# floor. Trainee-specific data (text, event_context, source_lang) goes in
# the user message, not the system prompt — see `_call_normalizer()`.
# ---------------------------------------------------------------------------

# ruff: noqa: E501
# The system-prompt body intentionally exceeds the 88-char line cap on
# example lines (Uzbek translations of the worked-example outputs run long).
# Wrapping them mid-sentence would change the prompt content the model sees
# and inflate the token count outside the cache-eligible prefix.
_SYSTEM_PROMPT_FULL: Final[str] = """\
You are a bilingual (Russian / Uzbek) text normalizer for a medical assistant
chatbot used by Russian and Uzbek speaking trainees who track women in a
fertility-clinic intake pipeline. Trainees write short notes about each
woman's status — a doctor's verdict, a treatment, a missed appointment, a
reason for not joining the program, etc. Your job is to take the raw note
and produce four cleaned versions of it:

  - "short_ru" — Russian short summary, ≤ 20 characters total. Lowercase,
    no quotes, no trailing punctuation. Suitable for a list-row label.
  - "short_uz" — Uzbek short summary, same constraints. Use Latin alphabet
    Uzbek (`o'`, `g'`). Prefer "Siz" formal address only if the original
    note implied addressing the woman; otherwise drop pronoun.
  - "full_ru" — Russian longer summary, ≤ 500 characters. Grammatically
    correct, complete sentence. Plain text — no markdown, no HTML.
  - "full_uz" — Uzbek longer summary, ≤ 500 characters. Same constraints.

Hard rules:
  1. Never add information that is not in the source text. If something is
     unclear, write a faithful neutral interpretation; never invent
     diagnoses, names, or dates.
  2. The "short_*" fields MUST NOT exceed 20 characters. Count every
     character including spaces. If a candidate phrase is too long, pick
     the most informative noun phrase and drop articles + adjectives.
  3. The "full_*" fields MUST be plain text. Do not include any HTML tags,
     markdown formatting, or special quote characters. The downstream
     renderer escapes the values; injecting HTML there is harmful.
  4. Both languages must convey the same meaning. The short and the full
     versions of a single language must agree (the short is a compression
     of the full, not a different statement).
  5. If the user's note is already in Uzbek, the Russian fields are a
     translation of it. If the note is in Russian, the Uzbek fields are
     a translation. Never echo the source language verbatim into the
     other-language field.
  6. Strip trailing whitespace from every field. Strip stray emoji unless
     they are essential to the meaning.
  7. If the input is gibberish or empty after stripping, return the most
     conservative interpretation; never refuse, never apologize.

Below are 12 worked examples — one per consumer flow. They are
illustrative; follow the same style and constraints when normalizing new
inputs. Every example shows the source language, an `event_context` hint,
the trainee's raw input, and the four expected output fields.

──────────────────────────────────────────────────────────────────────────
EXAMPLE 1 — flow: period_cancelled (Track A — woman cancelled cycle)
  source_lang: ru
  event_context: причина отмены ожидания месячных
  trainee input: "сама позвонила, передумала, не хочет программу пока"
  expected output:
    short_ru: "передумала"
    short_uz: "fikrini o'zgartirdi"
    full_ru:  "Сама позвонила, сказала что передумала и пока не хочет идти в программу."
    full_uz:  "O'zi qo'ng'iroq qildi, fikrini o'zgartirgan va hozircha dasturga kirishni xohlamasligini aytdi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 2 — flow: stopped_coke (Track A — stopped contraceptive course)
  source_lang: ru
  event_context: причина прекращения курса коков
  trainee input: "побочки, тошнит сильно, врач отменил"
  expected output:
    short_ru: "побочки"
    short_uz: "yon ta'sir"
    full_ru:  "Побочные эффекты — сильная тошнота, врач отменил курс."
    full_uz:  "Yon ta'sirlar bor — kuchli ko'ngil aynishi, shifokor kursni bekor qildi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 3 — flow: analysis_no_show (Track B — missed analyses appointment)
  source_lang: ru
  event_context: причина неявки на анализы
  trainee input: "ребенок заболел, температурит, никого не оставить"
  expected output:
    short_ru: "ребёнок болеет"
    short_uz: "bola kasal"
    full_ru:  "Ребёнок заболел, температурит, не с кем оставить."
    full_uz:  "Bolasi kasal bo'lib qolgan, isitmasi bor, qoldirishga odam yo'q."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 4 — flow: analysis_result (Track B — verdict_treatment)
  source_lang: ru
  event_context: лечение по результатам анализов
  trainee input: "повышен ТТГ, эндокринолог назначил эутирокс на 2 месяца"
  expected output:
    short_ru: "ТТГ, эутирокс"
    short_uz: "TTG, eutiroks"
    full_ru:  "Повышен ТТГ. Эндокринолог назначил эутирокс на 2 месяца."
    full_uz:  "TTG ko'tarilgan. Endokrinolog 2 oyga eutiroks tayinladi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 5 — flow: analysis_result (Track B — verdict_rejected, "не подходит")
  source_lang: ru
  event_context: причина отказа врача (не подходит для программы)
  trainee input: "поликистоз яичников и ИМТ 36, врач сказал не пройдёт"
  expected output:
    short_ru: "поликистоз, ИМТ"
    short_uz: "polikistoz, BMI"
    full_ru:  "Поликистоз яичников и ИМТ 36. Врач сказал, что не пройдёт по программе."
    full_uz:  "Tuxumdonlar polikistozi va BMI 36. Shifokor dasturga to'g'ri kelmasligini aytdi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 6 — flow: action_extended (Track B — treatment_prolong)
  source_lang: ru
  event_context: уточнение к продлению лечения
  trainee input: "врач добавил витамин Д ещё на месяц"
  expected output:
    short_ru: "+ витамин Д"
    short_uz: "+ vitamin D"
    full_ru:  "Врач добавил витамин Д ещё на месяц."
    full_uz:  "Shifokor yana bir oyga vitamin D qo'shdi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 7 — flow: action_cancelled (Track B — treatment_cancel, не лечилась)
  source_lang: ru
  event_context: причина отмены лечения
  trainee input: "сама бросила, говорит таблетки невкусные"
  expected output:
    short_ru: "бросила сама"
    short_uz: "o'zi tashladi"
    full_ru:  "Бросила лечение сама, говорит что таблетки невкусные."
    full_uz:  "Davolanishni o'zi tashladi, tabletkalarning ta'mi yoqmaganini aytdi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 8 — flow: other_set (Track C — generic blocking event)
  source_lang: ru
  event_context: что мешает пройти программу прямо сейчас
  trainee input: "уехала в Самарканд к родителям, вернётся через 2 недели"
  expected output:
    short_ru: "уехала к родне"
    short_uz: "qarindoshlar oldida"
    full_ru:  "Уехала в Самарканд к родителям, вернётся через 2 недели."
    full_uz:  "Samarqandga ota-onasinikiga ketgan, 2 haftadan keyin qaytadi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 9 — flow: other_cancelled (Track C — closing the blocker)
  source_lang: uz
  event_context: nima uchun Boshqa holat yopildi
  trainee input: "qaytdi, ish sabab edi"
  expected output:
    short_ru: "вернулась"
    short_uz: "qaytdi"
    full_ru:  "Вернулась — причина была работа."
    full_uz:  "Qaytib keldi — sabab ish edi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 10 — flow: not_joined_program (final — не пошла в программу)
  source_lang: ru
  event_context: причина отказа идти в программу
  trainee input: "муж против, говорит сама родит без всяких программ"
  expected output:
    short_ru: "муж против"
    short_uz: "eri qarshi"
    full_ru:  "Муж против программы — говорит, что родит сама без всяких программ."
    full_uz:  "Eri dasturga qarshi — o'zi dasturlarsiz tug'ishini aytdi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 11 — flow: archive_set (manually archive a candidate)
  source_lang: ru
  event_context: причина архивации
  trainee input: "не отвечает уже месяц, телефон выключен"
  expected output:
    short_ru: "не отвечает"
    short_uz: "javob bermayapti"
    full_ru:  "Не отвечает уже месяц, телефон выключен."
    full_uz:  "Bir oydan beri javob bermayapti, telefoni o'chirilgan."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 12 — flow: returned_to_queue (return archived contact to call queue)
  source_lang: ru
  event_context: причина возврата в обзвон
  trainee input: "сама написала, готова попробовать ещё раз"
  expected output:
    short_ru: "сама написала"
    short_uz: "o'zi yozdi"
    full_ru:  "Сама написала, готова попробовать ещё раз."
    full_uz:  "O'zi yozdi, yana bir marta urinib ko'rishga tayyor."

──────────────────────────────────────────────────────────────────────────

Apply the same style + constraints to the trainee's actual note in the
user message. Output the JSON object matching the schema only.
"""

_SYSTEM_PROMPT_SHORT: Final[str] = """\
You compress a short medical / everyday phrase to a maximum of 20 characters
per language (letters, digits, spaces only — no quotes, no punctuation
chains). The input is a Russian or Uzbek note from a trainee tracking a
woman in a fertility clinic intake pipeline. Return four fields:

  - short_ru — Russian variant, ≤ 20 chars, lowercase noun phrase
  - short_uz — Uzbek variant, ≤ 20 chars, lowercase noun phrase (Latin)
  - full_ru  — Russian variant, ≤ 500 chars, complete sentence
  - full_uz  — Uzbek variant, ≤ 500 chars, complete sentence

For the Track-C summary use case the consumer renders only short_*. Both
short and full must agree in meaning; produce the full version even when
only the short is rendered downstream.

Examples:
  IN: "ходит на курсы массажа" → short_ru="массаж", short_uz="massaj",
      full_ru="Ходит на курсы массажа.", full_uz="Massaj kursiga qatnaydi."
  IN: "лежит в больнице" → short_ru="в больнице", short_uz="kasalxonada",
      full_ru="Лежит в больнице.", full_uz="Kasalxonada yotibdi."
  IN: "у нас гости из Самарканда" → short_ru="гости", short_uz="mehmonlar",
      full_ru="Гости из Самарканда.", full_uz="Samarqanddan mehmonlar."

Hard cap: 20 chars per short_* field. No commentary.
"""


# ---------------------------------------------------------------------------
# Caught exception tuple — kept module-level so unit tests can parametrize
# over it. `anthropic.APIError` is the single SDK root: it covers every
# HTTP-status subclass (BadRequestError, InternalServerError, RateLimitError,
# AuthenticationError, etc.) AND APIConnectionError + APITimeoutError. The
# stdlib `TimeoutError` is listed separately because PM-S12-14 caught that
# `anthropic.APITimeoutError` does NOT subclass `TimeoutError` — so explicit
# `TimeoutError` here covers the asyncio.timeout() outer cap.
# ---------------------------------------------------------------------------
_RETRYABLE_SDK_EXCEPTIONS: Final[tuple[type[BaseException], ...]] = (
    anthropic.APIError,
    pydantic.ValidationError,
    TimeoutError,
)


class ClaudeSonnet46LLMNormalizer:
    """Anthropic Claude Sonnet 4.6 adapter implementing `LLMNormalizer` Protocol.

    Concrete Strategy — swappable per architecture §14.4 fallback plan.
    Replaces `GeminiLLMNormalizer` (S3-S11). Uses `messages.parse()` for
    native Pydantic structured output + prompt caching on the system
    prefix.
    """

    __slots__ = ("_client", "_semaphore")

    def __init__(
        self,
        *,
        api_key: str,
        max_concurrency: int = 5,
    ) -> None:
        if not api_key:
            msg = "ClaudeSonnet46LLMNormalizer requires a non-empty Anthropic API key"
            raise ValueError(msg)
        # Bound per-request: SDK default is 10min (way too long for trainee UI).
        # 10s × max_retries=2 = 30s worst-case before SDK gives up; outer
        # asyncio.timeout(25) below caps the total even tighter.
        self._client = AsyncAnthropic(
            api_key=api_key,
            timeout=_REQUEST_TIMEOUT_SECS,
        )
        # Bounded concurrency — prevents a stampede when many trainees type
        # into 12 flow instances at once. Matches GeminiLLMNormalizer (5).
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def normalize_bilingual(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
        event_context: str = "",
    ) -> NormalizedResult:
        """4-field bilingual normalization (full prompt with worked examples)."""
        return await self._normalize(
            text,
            source_lang=source_lang,
            event_context=event_context,
            system_prompt=_SYSTEM_PROMPT_FULL,
            log_event_prefix="llm_call",
        )

    async def normalize_short(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult:
        """Phase S11 — Track C list-mode summary (≤20-char clamp)."""
        return await self._normalize(
            text,
            source_lang=source_lang,
            event_context="",
            system_prompt=_SYSTEM_PROMPT_SHORT,
            log_event_prefix="llm_short_call",
        )

    async def _normalize(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
        event_context: str,
        system_prompt: str,
        log_event_prefix: str,
    ) -> NormalizedResult:
        stripped = text.strip()
        if not stripped:
            return NormalizedResult(
                short_ru="",
                short_uz="",
                full_ru="",
                full_uz="",
                original_lang=source_lang,
                normalized_by_llm=False,
                llm_failed=False,
            )

        started = asyncio.get_running_loop().time()

        # try block contains ONLY the network call — minimal scope per
        # `try-except` skill §2. Refusal check + success-path build live
        # below the try, never at risk of by-catch.
        try:
            async with asyncio.timeout(_OUTER_TIMEOUT_SECS), self._semaphore:
                response = await self._client.messages.parse(
                    model=_MODEL,
                    max_tokens=_MAX_TOKENS,
                    system=[
                        {
                            "type": "text",
                            "text": system_prompt,
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                    messages=[
                        {
                            "role": "user",
                            "content": (
                                f"source_lang: {source_lang}\n"
                                f"event_context: {event_context or '(generic)'}\n"
                                f"trainee_input:\n{stripped}"
                            ),
                        }
                    ],
                    output_format=NormalizedResult,
                )
        except asyncio.CancelledError:
            raise
        except _RETRYABLE_SDK_EXCEPTIONS as e:
            # Terminal-handler contract per error-handling.md §3 + Handler
            # Error Matrix. Logging includes traceback (auto via .exception),
            # length-only metadata (PII-safe), and the SDK error class name.
            logger.exception(
                f"{log_event_prefix}_failed",
                error=type(e).__name__,
                text_length=len(stripped),
                source_lang=source_lang,
                event_context=event_context[:50],
            )
            return _failure_fallback(stripped, source_lang)

        # PM-S12-13 — Claude safety refusal: parsed_output may be partial or
        # not match the schema. Treat identically to API failure.
        # Review-pr F4 — log at ERROR (not WARNING) so the safety-refusal
        # signal escalates through TelegramErrorHandler to the error topic.
        # Repeat refusals indicate trainee content that triggers safety
        # classifier and warrant owner review. PII-safe: length + lang only.
        if response.stop_reason == "refusal":
            logger.error(
                "llm_call_safety_refusal",
                log_event_prefix=log_event_prefix,
                text_length=len(stripped),
                source_lang=source_lang,
            )
            return _failure_fallback(stripped, source_lang)

        parsed = response.parsed_output
        if not isinstance(parsed, NormalizedResult):
            # Defensive: structured-output succeeded but the SDK returned an
            # unexpected shape (older SDK fallback path). Treat as failure.
            logger.warning(
                f"{log_event_prefix}_invalid_shape",
                text_length=len(stripped),
                source_lang=source_lang,
                parsed_type=type(parsed).__name__,
            )
            return _failure_fallback(stripped, source_lang)

        latency_ms = int((asyncio.get_running_loop().time() - started) * 1000)
        # Review-pr F4 — symmetric cross-lang fallback. If LLM emits empty
        # full_ru with populated full_uz (UZ source), russian users see empty
        # body without this guard. Mirror for short_*.
        full_ru_raw = parsed.full_ru or parsed.full_uz
        full_uz_raw = parsed.full_uz or parsed.full_ru
        short_ru_raw = parsed.short_ru or parsed.short_uz
        short_uz_raw = parsed.short_uz or parsed.short_ru
        cleaned = parsed.model_copy(
            update={
                "short_ru": _clamp(short_ru_raw, _SHORT_MAX),
                "short_uz": _clamp(short_uz_raw, _SHORT_MAX),
                "full_ru": _clamp(full_ru_raw, _FULL_MAX),
                "full_uz": _clamp(full_uz_raw, _FULL_MAX),
                "original_lang": source_lang,
                "normalized_by_llm": True,
                "llm_failed": False,
            }
        )
        usage = response.usage
        logger.info(
            f"{log_event_prefix}_succeeded",
            text_length=len(stripped),
            source_lang=source_lang,
            latency_ms=latency_ms,
            cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0),
            cache_creation_tokens=getattr(usage, "cache_creation_input_tokens", 0),
            output_tokens=getattr(usage, "output_tokens", 0),
        )
        return cleaned


def _clamp(value: str, max_len: int) -> str:
    """Strip + clamp the LLM-emitted plain text.

    Renderer is responsible for `html.escape()` at the embedding boundary
    (per C1 review finding + CLAUDE.md S12 HTML-safety rule). This helper
    only strips trailing whitespace and clamps by character count.
    """
    return value.rstrip()[:max_len].rstrip()


def _failure_fallback(text: str, source_lang: Literal["ru", "uz"]) -> NormalizedResult:
    short = text[:_SHORT_MAX].rstrip()
    full = text[:_FULL_MAX].rstrip()
    return NormalizedResult(
        short_ru=short,
        short_uz=short,
        full_ru=full,
        full_uz=full,
        original_lang=source_lang,
        normalized_by_llm=False,
        llm_failed=True,
    )


# Backward-compat alias — kept for one cycle so existing isinstance/spec
# patterns in tests + the AnyOf[…, GeminiLLMNormalizer] type alias on
# LLMNormalizerProvider keep working through the S12 migration window.
# Removed in S13 once every consumer + test file imports the canonical name.
GeminiLLMNormalizer = ClaudeSonnet46LLMNormalizer
