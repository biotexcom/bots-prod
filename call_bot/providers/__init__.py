"""Provider auto-discovery — finds all Dishka providers in this package."""

import importlib
import inspect
import pkgutil
from pathlib import Path

from dishka import Provider


def get_all_providers() -> list[Provider]:
    """Auto-discover Provider subclasses from all modules in this package."""
    providers: list[Provider] = []
    for module_info in pkgutil.iter_modules([str(Path(__file__).parent)]):
        module = importlib.import_module(f".{module_info.name}", __package__)
        for _name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, Provider) and obj is not Provider:
                providers.append(obj())
    return providers
