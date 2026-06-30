"""S25 drift-lock: every fire_and_forget_card_render call must pass webapp_url."""

from __future__ import annotations

import re
from pathlib import Path

_HANDLERS_DIR = Path("apps/potential/features/potential_pipeline/handlers")
_RENDER_CALL_RE = re.compile(
    r"fire_and_forget_card_render\([\s\S]*?\)",
)


class TestWebappUrlDrift:
    def test_all_card_render_calls_pass_webapp_url(self) -> None:
        violations: list[str] = []
        for py_file in _HANDLERS_DIR.rglob("*.py"):
            source = py_file.read_text()
            for match in _RENDER_CALL_RE.finditer(source):
                call_text = match.group(0)
                if "webapp_url" not in call_text:
                    line_no = source[: match.start()].count("\n") + 1
                    violations.append(f"{py_file.relative_to('.')}:{line_no}")
        assert not violations, (
            "fire_and_forget_card_render must pass webapp_url=:\n"
            + "\n".join(violations)
        )
