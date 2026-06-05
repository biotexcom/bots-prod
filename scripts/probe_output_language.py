"""Manual probe: does the normalizer OBEY the OUTPUT-LANGUAGE directive?

Mirrors the retired scripts/probe_full_text_format_v2.py. NOT a pytest test — it
spawns the REAL `claude` CLI in the potential-normalizer/ project, so it needs
that dir present (run scripts/setup_potential_normalizer.sh first) and working
CLI auth. Run AFTER the `## Language` prompt edit (optionally BEFORE too, to
capture the bug as a baseline).

Matrix: input ∈ {Russian, Uzbek-Latin, Uzbek-Cyrillic} × UI ∈ {ru, uz} (6 sends).
For each it prints the normalized result and a PASS/FAIL on:
  - uz output: 100% Latin (no U+0400–U+04FF)
  - ru output: contains Cyrillic (i.e. actually Russian, not pass-through Uzbek)
"""

from __future__ import annotations

import asyncio
import re

from libs.config import get_settings
from libs.services.claude_process_manager import ClaudeProcessManager

_CYRILLIC = re.compile(r"[Ѐ-ӿ]")

_INPUTS = {
    "russian": (
        "На узи и анализах нашли хламидиоз, назначили доксициклин 100 мг "
        "2 раза в день 14 дней"
    ),
    "uzbek_latin": (
        "Tahlillarda xlamidioz topildi, doksiklin 100 mg kuniga 2 mahal "
        "14 kun buyurildi"
    ),
    "uzbek_cyrillic": (
        "Таҳлилларда хламидиоз топилди, доксиклин 100 мг кунига 2 махал 14 кун буюрилди"
    ),
}


async def _probe_one(
    mgr: ClaudeProcessManager, tid: int, label: str, ui: str, text: str
) -> None:
    prompt = f"OUTPUT-LANGUAGE: {ui}\nКОНТЕКСТ: причина\nВВОД: {text}"
    result = ""
    async for ev in mgr.send(tid, prompt):
        if ev.kind == "text":
            result = ev.text
        elif ev.kind == "end":
            result = ev.text or result
            break
        elif ev.kind == "error":
            result = f"<ERROR: {ev.text}>"
            break
    await mgr.stop(tid, reason="fresh_start")

    has_cyrillic = bool(_CYRILLIC.search(result))
    if ui == "uz":
        verdict = "PASS (Latin)" if not has_cyrillic else "FAIL (Cyrillic in UZ)"
    else:
        verdict = "PASS (Russian)" if has_cyrillic else "FAIL (not Russian?)"
    print(f"\n=== input={label} → UI={ui} | {verdict} ===\n{result}\n")  # noqa: T201


async def main() -> None:
    settings = get_settings()
    mgr = ClaudeProcessManager(cwd=settings.potential_normalizer_project_path)
    tid = 999_999
    try:
        for ui in ("ru", "uz"):
            for label, text in _INPUTS.items():
                await _probe_one(mgr, tid, label, ui, text)
    finally:
        await mgr.stop_all()


if __name__ == "__main__":
    asyncio.run(main())
