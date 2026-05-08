"""S19b §9 — filter pick/reset must render list keyboard, not filter overlay."""

import inspect


def test_filter_pick_calls_list_render_not_filter_render() -> None:
    from potential.features.potential_pipeline.handlers.filter_menu import (
        handle_pot_filter_pick,
    )

    source = inspect.getsource(handle_pot_filter_pick)
    assert "fire_and_forget_list_render" in source
    assert "fire_and_forget_filter_with_list" not in source


def test_filter_reset_calls_list_render_not_filter_render() -> None:
    from potential.features.potential_pipeline.handlers.filter_menu import (
        handle_pot_filter_reset,
    )

    source = inspect.getsource(handle_pot_filter_reset)
    assert "fire_and_forget_list_render" in source
    assert "fire_and_forget_filter_with_list" not in source
