"""S25 drift-lock: no handler may pass context_ru/context_uz to flow screen builders."""

from __future__ import annotations

import re
from pathlib import Path

_HANDLERS_DIR = Path("apps/potential/features/potential_pipeline/handlers")
_CONTEXT_RE = re.compile(r"\bcontext_(ru|uz)\s*=")


class TestNoContextDrift:
    def test_no_context_params_in_handlers(self) -> None:
        violations: list[str] = []
        for py_file in _HANDLERS_DIR.rglob("*.py"):
            source = py_file.read_text()
            for match in _CONTEXT_RE.finditer(source):
                line_no = source[: match.start()].count("\n") + 1
                violations.append(f"{py_file.relative_to('.')}:{line_no}")
        assert not violations, (
            "context_ru/context_uz must not be passed to flow screen builders:\n"
            + "\n".join(violations)
        )
