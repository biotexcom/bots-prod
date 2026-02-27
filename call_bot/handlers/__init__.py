"""Handler auto-discovery — finds all routers in handler subpackages."""

import importlib
import pkgutil
from pathlib import Path

from aiogram import Router


def get_all_routers() -> list[Router]:
    """Auto-discover routers from handler subpackages.

    Each subpackage must export a ``router`` attribute of type ``Router``.
    """
    routers: list[Router] = []
    package_path = str(Path(__file__).parent)

    for module_info in pkgutil.iter_modules([package_path]):
        if not module_info.ispkg:
            continue
        module = importlib.import_module(f".{module_info.name}", __package__)
        router = getattr(module, "router", None)
        if isinstance(router, Router):
            routers.append(router)

    return routers
