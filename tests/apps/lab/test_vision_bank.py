"""Opt-in vision regression bank (design §7).

`@pytest.mark.vision` → EXCLUDED from the default run (`-m 'not vision'` in
pyproject); run with `pytest -m vision tests/lab`. It hits the REAL Opus reader
(the $200/mo Agent-SDK pool), so it also SKIPS when the bundle is unconfigured or
the bank is empty — never a false green, never an accidental spend.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from libs.core.config import get_settings
from libs.llm.engine.claude_pool import DEFAULT_CONCURRENCY, LabPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.engine.normalizer_surface import build_document_reader_config

_BANK = Path(__file__).parent / "fixtures" / "documents"
_SAMPLES = sorted(
    p for p in _BANK.glob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".pdf"}
)


@pytest.mark.vision
@pytest.mark.skipif(not _SAMPLES, reason="no documents in the bank yet")
@pytest.mark.asyncio
async def test_bank_documents_are_read() -> None:
    settings = get_settings()
    if not settings.document_reader_project_path:
        pytest.skip("DOCUMENT_READER_PROJECT_PATH unset — cannot run real vision")
    pool = LabPool("lab", asyncio.Semaphore(DEFAULT_CONCURRENCY))
    cfg = build_document_reader_config(
        brain_dir=settings.document_reader_project_path, lab_pool=pool
    )
    reader = ClaudeProcessManager(
        cwd=cfg.brain_dir,
        brain_dir=cfg.brain_dir,
        common=cfg.common,
        disallowed_tools=cfg.disallowed_tools,
        tools=cfg.tools,
        model=cfg.model,
        session_store=None,
        pool=cfg.pool,
    )
    service = DocumentReaderService(reader)
    sample = _SAMPLES[0]
    facts = await service.read(
        telegram_id=0,
        prompt=f"Read the document at {sample} and return the structured JSON.",
    )
    assert facts.parse_ok
    assert facts.doc_type != "unreadable"
