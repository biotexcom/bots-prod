from __future__ import annotations

import pathlib
import re

_FORBIDDEN = re.compile(
    r"^\s*(?:from|import)\s+apps\.(call_bot|potential|qa|ad_telegram|visa)\b",
    re.MULTILINE,
)


def test_libs_mcp_has_no_feature_project_import() -> None:
    mcp_dir = pathlib.Path(__file__).resolve().parents[4] / "libs" / "llm" / "mcp"
    offenders = [
        p.name
        for p in mcp_dir.glob("*.py")
        if _FORBIDDEN.search(p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], (
        f"libs/llm/mcp must not import feature projects: {offenders}"
    )
