"""Auto-discovery utilities for routers and Dishka providers."""

import importlib
import inspect
import pkgutil

from aiogram import Router
from dishka import Provider


def discover_routers(
    package_path: str,
    package_name: str,
    priority: dict[str, int],
) -> list[Router]:
    """Auto-discover routers from feature subpackages.

    Each subpackage must define a ``setup()`` function that returns a Router.
    Routers are sorted by *priority* (lower = first, default = 0).
    """
    routers: list[Router] = []
    for module_info in pkgutil.iter_modules([package_path]):
        if not module_info.ispkg:
            continue
        module = importlib.import_module(f".{module_info.name}", package_name)
        setup_fn = getattr(module, "setup", None)
        if callable(setup_fn):
            router = setup_fn()
            if isinstance(router, Router):
                routers.append(router)
    routers.sort(key=lambda r: priority.get(r.name or "", 0))
    return routers


def discover_providers(
    package_path: str,
    package_name: str,
) -> list[Provider]:
    """Auto-discover Provider subclasses from all modules in a package."""
    providers: list[Provider] = []
    for module_info in pkgutil.iter_modules([package_path]):
        module = importlib.import_module(f".{module_info.name}", package_name)
        for _name, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, Provider) and obj is not Provider:
                providers.append(obj())
    return providers
