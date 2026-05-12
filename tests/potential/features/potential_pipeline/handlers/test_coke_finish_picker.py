"""§17: Coke Готово opens calendar picker; COKE_FINISH removed from sub_card_buttons."""

from __future__ import annotations

import re
from pathlib import Path

from aiogram.fsm.state import StatesGroup


class TestCokeFinishSGExists:
    def test_states_group_has_waiting_date(self) -> None:
        from potential.features.potential_pipeline.handlers.track_a.coke_finish_picker import (
            CokeFinishSG,
        )
        assert issubclass(CokeFinishSG, StatesGroup)
        names = {s.split(":")[-1] for s in CokeFinishSG.__state_names__}
        assert "waiting_date" in names


class TestCokeFinishRouterRegistered:
    def test_coke_finish_no_longer_in_sub_card_buttons(self) -> None:
        source = Path(
            "potential/features/potential_pipeline/handlers/track_a/sub_card_buttons.py"
        ).read_text()
        assert "COKE_FINISH" not in source
        assert "CokeFinisher" not in source

    def test_coke_finish_picker_registered_in_handlers_init(self) -> None:
        source = Path(
            "potential/features/potential_pipeline/handlers/__init__.py"
        ).read_text()
        assert "create_coke_finish_picker_router" in source
        assert "CokeFinishSG" in source


class TestCokeFinisherEndDateRequired:
    def test_protocol_has_end_date_param(self) -> None:
        source = Path("potential/services/protocols.py").read_text()
        block = re.search(r"class CokeFinisher.*?\.\.\.", source, re.DOTALL)
        assert block is not None
        assert "end_date: date" in block.group()
