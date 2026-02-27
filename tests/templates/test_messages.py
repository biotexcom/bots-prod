"""Tests for manager message templates."""

import dataclasses

from call_bot.templates.messages import ManagerTemplates


class TestManagerTemplates:
    def test_is_frozen_dataclass(self) -> None:
        assert dataclasses.is_dataclass(ManagerTemplates)
        assert ManagerTemplates.__dataclass_params__.frozen is True  # type: ignore[attr-defined]

    def test_batch_header(self) -> None:
        result = ManagerTemplates.batch_header(count=10)
        assert "10" in result

    def test_batch_header_zero(self) -> None:
        result = ManagerTemplates.batch_header(count=0)
        assert "0" in result

    def test_batch_empty(self) -> None:
        result = ManagerTemplates.batch_empty()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_contact_card(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name="Anna",
            city="Moscow",
            age=28,
            height=170,
            weight=60,
            children_count=1,
            cesarean_count="0",
            blood_type="II+",
        )
        assert "+79001234567" in result
        assert "Anna" in result
        assert "Moscow" in result
        assert "28" in result

    def test_contact_card_minimal(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )
        assert "+79001234567" in result

    def test_contact_card_omits_none_fields(self) -> None:
        result = ManagerTemplates.contact_card(
            phone="+79001234567",
            name=None,
            city=None,
            age=None,
            height=None,
            weight=None,
            children_count=None,
            cesarean_count=None,
            blood_type=None,
        )
        # Should not contain labels for None fields
        lines = result.strip().split("\n")
        # Only phone line should be present (plus maybe a header)
        assert len(lines) <= 2

    def test_call_result_saved(self) -> None:
        result = ManagerTemplates.call_result_saved(reached=True)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_call_result_saved_not_reached(self) -> None:
        result = ManagerTemplates.call_result_saved(reached=False)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_call_result_reached_differs_from_not_reached(self) -> None:
        reached = ManagerTemplates.call_result_saved(reached=True)
        not_reached = ManagerTemplates.call_result_saved(reached=False)
        assert reached != not_reached
