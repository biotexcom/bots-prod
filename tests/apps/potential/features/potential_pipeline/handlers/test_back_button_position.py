"""§19: back/cancel button always in left position of its row."""

from __future__ import annotations

from apps.potential.features.potential_pipeline.handlers.archive.archive_flow import (
    build_preconfirm_keyboard,
)
from apps.potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)


class TestArchivePreconfirmBackLeft:
    def test_cancel_button_is_first_in_last_row(self) -> None:
        kb = build_preconfirm_keyboard(
            has_negative_event=False,
            age_out_of_range=False,
            cesarean_too_many=False,
            no_children=False,
        )
        last_row = kb.inline_keyboard[-1]
        assert len(last_row) == 2
        assert last_row[0].text == ArchiveFlowTemplates.btn_cancel()
