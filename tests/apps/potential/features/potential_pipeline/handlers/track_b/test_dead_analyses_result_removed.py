from pathlib import Path


def test_dead_modules_deleted() -> None:
    for rel in (
        "apps/potential/features/potential_pipeline/render/sub_analyses_result.py",
        "apps/potential/features/potential_pipeline/handlers/track_b/analyses_result_reschedule_flow.py",
        "apps/potential/features/potential_pipeline/handlers/track_b/dispatcher.py",
    ):
        assert not Path(rel).exists(), f"{rel} must be deleted (Bug 4)"


def test_result_reschedule_callback_removed() -> None:
    from apps.potential.features.potential_pipeline.callbacks import TrackBSubAction

    assert not hasattr(TrackBSubAction, "RESULT_RESCHEDULE")


def test_card_has_no_bare_analyses_action_branch() -> None:
    src = Path("apps/potential/features/potential_pipeline/handlers/card.py").read_text()  # noqa: E501
    assert "handle_analyses_entry" not in src
