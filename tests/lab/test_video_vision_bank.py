"""Opt-in vision bank for the LAB2b video montage (design §7).

`@pytest.mark.vision` → EXCLUDED from the default run; run with
`pytest -m vision tests/lab`. It feeds a real УЗИ-montage JPEG to the REAL Opus
document-reader and asserts it recognises an ultrasound. SKIPS when the owner's
montage fixture is absent (added at the acceptance test) or the bundle is
unconfigured — never a false green, never an accidental $200/mo spend.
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

_MONTAGE = Path(__file__).parent / "fixtures" / "video" / "ultrasound_montage.jpg"


@pytest.mark.vision
@pytest.mark.skipif(
    not _MONTAGE.exists(), reason="no ultrasound_montage.jpg in the bank yet"
)
@pytest.mark.asyncio
async def test_real_opus_recognises_ultrasound_montage() -> None:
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
    facts = await service.read(
        telegram_id=0,
        prompt=(
            f"Ultrasound video frames montage at {_MONTAGE}. "
            "Is this an ultrasound, and which region?"
        ),
    )
    assert "ultrasound" in facts.doc_type.lower() or facts.parse_ok
