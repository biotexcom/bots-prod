"""S19b §9 / S22c §13 — filter pick renders filter keyboard with data;
filter reset renders list keyboard."""

import inspect


def test_filter_pick_renders_filter_keyboard_with_data() -> None:
    from apps.potential.features.potential_pipeline.handlers.filter_menu import (
        handle_pot_filter_pick,
    )

    source = inspect.getsource(handle_pot_filter_pick)
    assert "fire_and_forget_filter_with_list" in source
    assert "data=page_data" in source


def test_filter_reset_calls_list_render_not_filter_render() -> None:
    from apps.potential.features.potential_pipeline.handlers.filter_menu import (
        handle_pot_filter_reset,
    )

    source = inspect.getsource(handle_pot_filter_reset)
    assert "fire_and_forget_list_render" in source
    assert "fire_and_forget_filter_with_list" not in source
