"""Auto-discover visa_bot feature routers."""

import importlib
import pkgutil
from pathlib import Path

from aiogram import Router

PRIORITY: dict[str, int] = {}


def auto_discover() -> list[Router]:
    """Auto-discover routers from feature subpackages."""
    routers: list[Router] = []
    package_path = str(Path(__file__).parent)
    for module_info in pkgutil.iter_modules([package_path]):
        if not module_info.ispkg:
            continue
        module = importlib.import_module(f".{module_info.name}", __package__)
        setup_fn = getattr(module, "setup", None)
        if callable(setup_fn):
            router = setup_fn()
            if isinstance(router, Router):
                routers.append(router)
    routers.sort(key=lambda r: PRIORITY.get(r.name or "", 0))
    return routers
