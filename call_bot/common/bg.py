"""Module-level BgManagerFactory accessor — set once at startup, read anywhere."""

from aiogram_dialog.api.protocols.manager import BgManagerFactory

_bg_factory: BgManagerFactory | None = None


def set_bg_factory(factory: BgManagerFactory) -> None:
    global _bg_factory
    _bg_factory = factory


def get_bg_factory() -> BgManagerFactory:
    if _bg_factory is None:
        msg = "BgManagerFactory not set — call set_bg_factory() at startup"
        raise RuntimeError(msg)
    return _bg_factory
