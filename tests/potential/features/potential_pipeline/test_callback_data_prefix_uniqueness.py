"""Every CallbackData class in `potential_pipeline.callbacks` MUST have a unique prefix.

Two classes sharing a prefix would mean aiogram dispatches a callback to the
wrong handler -- a silent dispatch bug, not a crash. This test guards against
collisions when a developer adds a new CallbackData class. See
`.claude/rules/handlers.md §11` for the project-wide prefix inventory.
"""

from __future__ import annotations

import inspect
from collections.abc import Iterator

from aiogram.filters.callback_data import CallbackData

from potential.features.potential_pipeline import callbacks as callbacks_mod


def _iter_callback_data_classes() -> Iterator[type[CallbackData]]:
    for _name, obj in inspect.getmembers(callbacks_mod, inspect.isclass):
        if obj is CallbackData:
            continue
        if issubclass(obj, CallbackData):
            yield obj


def test_all_callback_data_prefixes_distinct() -> None:
    seen: dict[str, str] = {}
    for cls in _iter_callback_data_classes():
        prefix = cls.__prefix__
        assert prefix, f"{cls.__name__} has empty prefix"
        if prefix in seen:
            raise AssertionError(
                f"prefix {prefix!r} reused by {cls.__name__} and {seen[prefix]}"
            )
        seen[prefix] = cls.__name__


def test_prefix_inventory_matches_handlers_md() -> None:
    """Documented prefixes from .claude/rules/handlers.md §11 must appear here.

    Catches drift if someone removes a class without updating handlers.md.
    Maps to the prefixes referenced by the handlers.md PM-S5c-6 inventory.
    """
    documented = {"lp", "lo", "flt", "flm", "c", "f", "psub", "trkb"}
    actual = {cls.__prefix__ for cls in _iter_callback_data_classes()}
    missing = documented - actual
    assert not missing, f"prefixes documented in handlers.md but missing: {missing}"
