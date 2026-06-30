"""S25 drift-lock: cancel labels MUST use FlowPrompts cancel methods."""

from __future__ import annotations

import re
from pathlib import Path

from libs.core.i18n import _lang_var
from libs.templates.flows import FlowPrompts

_HANDLERS_DIR = Path("apps/potential/features/potential_pipeline/handlers")

_BTN_CANCEL_LABEL_RE = re.compile(r"btn_cancel_label\s*=\s*(.+)")
_CANCEL_LABEL_RE = re.compile(r"(?<!btn_)cancel_label\s*=\s*(.+)")

_VALID_LABELS = frozenset(
    {
        "FlowPrompts.flow_cancel_label()",
        "FlowPrompts.calendar_cancel_label()",
    }
)


class TestFlowCancelLabel:
    def test_ru(self) -> None:
        token = _lang_var.set("ru")
        text = FlowPrompts.flow_cancel_label()
        _lang_var.reset(token)
        assert "◀" in text
        assert "Отмена" in text

    def test_uz(self) -> None:
        token = _lang_var.set("uz")
        text = FlowPrompts.flow_cancel_label()
        _lang_var.reset(token)
        assert "◀" in text
        assert "Bekor" in text


class TestCancelLabelDriftLock:
    def test_all_btn_cancel_labels_use_flow_prompts(self) -> None:
        """btn_cancel_label must use FlowPrompts cancel methods."""
        violations: list[str] = []
        for py_file in _HANDLERS_DIR.rglob("*.py"):
            source = py_file.read_text()
            for match in _BTN_CANCEL_LABEL_RE.finditer(source):
                value = match.group(1).strip().rstrip(",")
                if value not in _VALID_LABELS:
                    violations.append(f"{py_file.relative_to('.')}:{match.group(0)}")
        assert not violations, (
            "btn_cancel_label must use FlowPrompts.flow_cancel_label() or "
            "FlowPrompts.calendar_cancel_label():\n" + "\n".join(violations)
        )

    def test_all_compound_cancel_labels_use_calendar_prompt(self) -> None:
        """S25: compound flow stage-2 cancel_label= MUST use calendar_cancel_label."""
        violations: list[str] = []
        for py_file in _HANDLERS_DIR.rglob("*.py"):
            source = py_file.read_text()
            for match in _CANCEL_LABEL_RE.finditer(source):
                value = match.group(1).strip().rstrip(",")
                if "FlowPrompts.calendar_cancel_label()" not in value:
                    violations.append(f"{py_file.relative_to('.')}:{match.group(0)}")
        assert not violations, (
            "cancel_label must use FlowPrompts.calendar_cancel_label():\n"
            + "\n".join(violations)
        )
