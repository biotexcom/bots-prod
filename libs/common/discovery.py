"""Auto-discovery utilities for routers and Dishka providers."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from typing import TYPE_CHECKING, Any

import structlog
from aiogram import Router
from dishka import Provider

if TYPE_CHECKING:
    from dishka import AsyncContainer

    from libs.middleware import ContentFilterMiddleware

logger = structlog.get_logger(__name__)


async def discover_routers(
    package_path: str,
    package_name: str,
    priority: dict[str, int],
    *,
    container: AsyncContainer | None = None,
    content_mw: ContentFilterMiddleware | None = None,
) -> list[Router]:
    """Auto-discover routers from feature subpackages.

    Each subpackage must define a ``setup()`` function (sync or async) that
    returns a ``Router``. We pass kwargs by parameter NAME — only the kwargs
    whose names appear in setup's signature are forwarded:

        def setup(): ...                              # nothing forwarded
        def setup(container): ...                     # container only
        def setup(content_mw): ...                    # content_mw only
        def setup(container, content_mw): ...         # both
        async def setup(container): ...               # async, container only
        async def setup(container, content_mw): ...   # async, both

    Routers are sorted by *priority* (lower = first, default = 0).

    Note: ``setup_fn`` MUST not do blocking I/O. If a feature needs to
    resolve APP-scope async services (e.g. a Redis-backed session) it MUST
    declare ``async def setup(container)`` and await container.get().
    """
    available_kwargs: dict[str, Any] = {
        "container": container,
        "content_mw": content_mw,
    }

    routers: list[Router] = []
    for module_info in pkgutil.iter_modules([package_path]):
        if not module_info.ispkg:
            continue
        module = importlib.import_module(f".{module_info.name}", package_name)
        setup_fn = getattr(module, "setup", None)
        if not callable(setup_fn):
            continue
        sig = inspect.signature(setup_fn)
        kwargs = {
            name: value
            for name, value in available_kwargs.items()
            if name in sig.parameters
        }
        result: Any = setup_fn(**kwargs)
        if inspect.iscoroutine(result):
            result = await result
        if isinstance(result, Router):
            routers.append(result)

    # PM-S4b-7: warn if discovered routers have no explicit priority —
    # arbitrary ordering can mask handler-order bugs.
    for r in routers:
        if r.name and r.name not in priority:
            logger.warning(
                "router_missing_priority",
                package=package_name,
                router=r.name,
            )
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
