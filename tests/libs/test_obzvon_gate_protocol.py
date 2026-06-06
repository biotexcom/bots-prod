from libs.repositories.protocols import ObzvonGateReader


def test_protocol_surface() -> None:
    assert hasattr(ObzvonGateReader, "is_obzvon_locked")
    assert hasattr(ObzvonGateReader, "recompute")
