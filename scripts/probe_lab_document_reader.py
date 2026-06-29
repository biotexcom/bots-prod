"""Probe the lab document-reader (design §7) — the vision-normalizer dev loop.

MANUAL tool: hits the REAL Opus reader (the $200/mo Agent-SDK pool), so run it on
demand, not in CI. Feed a document path → prints the doc_type, the structured
extraction, the freshness verdict (form date vs today), and the deviations. Check
the Usage "Agent SDK" line after a probe loop.

    ENV=test python scripts/probe_lab_document_reader.py <path-to-image-or-pdf>
"""

from __future__ import annotations

import asyncio
import sys
from datetime import date

from lab.services.slotting import classify_freshness
from libs.core.config import get_settings
from libs.core.timezone import business_today
from libs.llm.engine.claude_pool import DEFAULT_CONCURRENCY, LabPool
from libs.llm.engine.claude_process_manager import ClaudeProcessManager
from libs.llm.engine.document_reader import DocumentReaderService
from libs.llm.engine.normalizer_surface import build_document_reader_config


async def _run(path: str) -> None:
    settings = get_settings()
    bundle = settings.document_reader_project_path
    if not bundle:
        raise SystemExit("DOCUMENT_READER_PROJECT_PATH is empty — set it first")
    pool = LabPool("lab", asyncio.Semaphore(DEFAULT_CONCURRENCY))
    cfg = build_document_reader_config(bundle_dir=bundle, lab_pool=pool)
    reader = ClaudeProcessManager(
        cwd=cfg.bundle_dir,
        tools=cfg.tools,
        model=cfg.model,
        session_store=None,
        pool=cfg.pool,
    )
    service = DocumentReaderService(reader)
    facts = await service.read(
        telegram_id=0,
        prompt=f"Read the document at {path} and return the structured analysis JSON.",
    )
    print("doc_type :", facts.doc_type)
    print("parse_ok :", facts.parse_ok)
    print("structured:", facts.structured)
    form_date = facts.structured.get("form_date")
    if form_date:
        try:
            freshness = classify_freshness(
                date.fromisoformat(str(form_date)), business_today()
            )
            print("freshness:", freshness.value)
        except ValueError:
            print("freshness: (unparseable form_date)")
    analyses = facts.structured.get("analyses", [])
    deviations = [
        a
        for a in analyses
        if isinstance(a, dict) and a.get("flag") not in (None, "normal")
    ]
    print("deviations:", deviations)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: probe_lab_document_reader.py <path-to-image-or-pdf>")
    asyncio.run(_run(sys.argv[1]))
