"""Vertex google-genai client builder + a bare concurrency cap. First true
HTTP-SDK LLM client in the repo (the Claude engine is CLI-subprocess only).
Imported ONLY by the MCP server + tests — never by main.py / a Dishka
provider (Phase-1 scope, design §4.1)."""

from __future__ import annotations

import asyncio
import os
from typing import Final

import structlog
from google import genai
from google.genai import types

from libs.core.config import Settings

logger = structlog.get_logger(__name__)

# Concurrency cap for the reviewer's Gemini calls. A dev session issues one
# review at a time; 2 is small headroom (e.g. two dev sessions at once) — a
# bare semaphore, NOT ClaudePool (mirror that only at a 3rd consumer, YAGNI).
REVIEW_SEMAPHORE: Final[asyncio.Semaphore] = asyncio.Semaphore(2)

# Transient-HTTP retry is handled NATIVELY by the SDK (exp backoff + jitter) —
# so review.py does NOT stamina-retry HTTP errors, only schema-parse. Default
# retryable set is 408/429/5xx; we pin it explicitly so an SDK default change
# can't silently stop retrying. (google-genai 2.10.0: types.HttpRetryOptions.)
_RETRY_OPTIONS: Final[types.HttpRetryOptions] = types.HttpRetryOptions(
    attempts=3,
    http_status_codes=[408, 429, 500, 502, 503, 504],
)


def build_gemini_client(settings: Settings) -> genai.Client:
    """Build a headless Vertex client (service-account ADC). Fail-fast with a
    readable ValueError on empty project/creds (mirrors the DI §15 normalizer)
    → caught by the §4.6b skip-with-banner path."""
    if not settings.gemini_project:
        raise ValueError("GEMINI_PROJECT is empty — set it to the GCP project id")
    if not settings.google_application_credentials:
        raise ValueError(
            "GOOGLE_APPLICATION_CREDENTIALS is empty — set it to the "
            "service-account JSON key path"
        )
    # The SDK reads ADC from this env var; set it from Settings so a single
    # source (the config) drives the credential path.
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = (
        settings.google_application_credentials
    )
    # Log the build (NEVER the creds path/key) so a dev sees the client is up.
    logger.info(
        "gemini_client_built",
        project=settings.gemini_project,
        location=settings.gemini_location,
        model=settings.gemini_model,
    )
    return genai.Client(
        vertexai=True,
        project=settings.gemini_project,
        location=settings.gemini_location,
        http_options=types.HttpOptions(retry_options=_RETRY_OPTIONS),
    )
