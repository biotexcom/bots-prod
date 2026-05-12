"""§12 drift-lock: all cancel labels MUST use FlowPrompts.flow_cancel_label()."""

from __future__ import annotations

import re
from pathlib import Path

from libs.i18n import _lang_var
from libs.templates.flows import FlowPrompts

_HANDLERS_DIR = Path("potential/features/potential_pipeline/handlers")

_BTN_CANCEL_LABEL_RE = re.compile(r"btn_cancel_label\s*=\s*(.+)")
_CANCEL_LABEL_RE = re.compile(r"cancel_label\s*=\s*(.+)")


class TestFlowCancelLabel:
    def test_ru(self) -> None:
        token = _lang_var.set("ru")
        text = FlowPrompts.flow_cancel_label()
        _lang_var.reset(token)
        assert "❌" in text
        assert "Отмена" in text

    def test_uz(self) -> None:
        token = _lang_var.set("uz")
        text = FlowPrompts.flow_cancel_label()
        _lang_var.reset(token)
        assert "❌" in text
        assert "Bekor" in text


class TestCancelLabelDriftLock:
    def test_all_btn_cancel_labels_use_flow_prompts(self) -> None:
        """§12 drift-lock: every btn_cancel_label MUST use FlowPrompts.flow_cancel_label()."""
        violations: list[str] = []
        for py_file in _HANDLERS_DIR.rglob("*.py"):
            source = py_file.read_text()
            for match in _BTN_CANCEL_LABEL_RE.finditer(source):
                value = match.group(1).strip().rstrip(",")
                if "FlowPrompts.flow_cancel_label()" not in value:
                    violations.append(f"{py_file.relative_to('.')}:{match.group(0)}")
        assert not violations, (
            "btn_cancel_label must use FlowPrompts.flow_cancel_label():\n"
            + "\n".join(violations)
        )

    def test_all_compound_cancel_labels_use_flow_prompts(self) -> None:
        """§12 drift-lock: compound flow cancel_label= MUST use FlowPrompts."""
        violations: list[str] = []
        for py_file in _HANDLERS_DIR.rglob("*.py"):
            source = py_file.read_text()
            for match in _CANCEL_LABEL_RE.finditer(source):
                value = match.group(1).strip().rstrip(",")
                if "FlowPrompts.flow_cancel_label()" not in value:
                    violations.append(f"{py_file.relative_to('.')}:{match.group(0)}")
        assert not violations, (
            "cancel_label must use FlowPrompts.flow_cancel_label():\n"
            + "\n".join(violations)
        )
