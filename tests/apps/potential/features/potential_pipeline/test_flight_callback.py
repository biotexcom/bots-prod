from __future__ import annotations

from apps.potential.features.potential_pipeline.callbacks import CardAction, PotCard


class TestCardActionFlight:
    def test_flight_enum_exists(self) -> None:
        assert CardAction.FLIGHT.value == "flight"

    def test_flight_callback_data_packs(self) -> None:
        cd = PotCard(action=CardAction.FLIGHT)
        packed = cd.pack()
        assert "flight" in packed

    def test_flight_in_track_actions(self) -> None:
        from apps.potential.features.potential_pipeline.handlers.card import (
            _TRACK_ACTIONS,
        )

        assert CardAction.FLIGHT in _TRACK_ACTIONS
