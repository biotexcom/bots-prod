"""Drift-lock: the 100% behavioural-capture wiring cannot silently regress.

Asserts (a) BehaviourLogMiddleware is wired LAST into get_global_middleware();
(b) it is actually attached to dp.update.outer_middleware with a live resolver
when Redis-backed; (c) ManagerAccessMiddleware binds manager_id+manager;
(d) LoggingContextMiddleware binds flow_run_id.
"""

import inspect
from pathlib import Path

from aiogram.fsm.storage.memory import MemoryStorage
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from libs.middleware import get_global_middleware
from libs.middleware.dispatcher.behaviour_log import BehaviourLogMiddleware
from main import create_dp

_SRC = Path(__file__).resolve().parents[3]


def test_behaviour_log_is_last_global_middleware() -> None:
    mws = get_global_middleware()
    assert isinstance(mws[-1], BehaviourLogMiddleware), (
        "BehaviourLogMiddleware MUST be the last global middleware "
        "(on dp.update.outer, above ThrottleMiddleware)"
    )


def test_behaviour_log_attached_to_update_outer_chain() -> None:
    dp = create_dp(storage=MemoryStorage())
    chain = list(dp.update.outer_middleware._middlewares)
    assert any(isinstance(mw, BehaviourLogMiddleware) for mw in chain), (
        "BehaviourLogMiddleware MUST be on dp.update.outer_middleware"
    )


def test_create_dp_injects_resolver_when_redis_backed() -> None:
    """Given the canonical Redis client, create_dp builds a live contact resolver."""
    dp = create_dp(
        storage=MemoryStorage(),
        open_contact_redis=FakeRedis(server=FakeServer(), decode_responses=True),
    )
    behaviour = next(
        mw
        for mw in dp.update.outer_middleware._middlewares
        if isinstance(mw, BehaviourLogMiddleware)
    )
    assert isinstance(behaviour, BehaviourLogMiddleware)  # narrow for the type checker
    assert behaviour._resolve_contact is not None


def test_create_dp_without_redis_binds_no_resolver() -> None:
    """No Redis (unit tests / MemoryStorage) → no contact_id binding."""
    dp = create_dp(storage=MemoryStorage())
    behaviour = next(
        mw
        for mw in dp.update.outer_middleware._middlewares
        if isinstance(mw, BehaviourLogMiddleware)
    )
    assert isinstance(behaviour, BehaviourLogMiddleware)
    assert behaviour._resolve_contact is None


def test_manager_access_binds_manager_id_and_manager() -> None:
    src = (_SRC / "libs/middleware/feature/manager_access.py").read_text()
    assert "bind_contextvars(" in src
    assert "manager_id=user_id" in src
    assert "manager=manager.pseudonym" in src


def test_logging_context_binds_flow_run_id() -> None:
    src = (_SRC / "libs/middleware/dispatcher/logging_context.py").read_text()
    assert "flow_run_id=str(uuid4())" in src


def test_handlers_do_not_raw_log_buttons_or_messages() -> None:
    """No handler emits button_pressed / message_received / popup_shown — those
    are OWNED by the central BehaviourLogMiddleware (no double-logging)."""
    behaviour_src = inspect.getsourcefile(BehaviourLogMiddleware)
    raw_events = ('"button_pressed"', '"message_received"', '"popup_shown"')
    offenders: list[str] = []
    for project in ("call_bot", "potential", "ad_telegram", "qa"):
        root = _SRC / project
        if not root.exists():
            continue
        for path in root.rglob("*.py"):
            if str(path) == behaviour_src:
                continue
            text = path.read_text()
            if any(ev in text for ev in raw_events):
                offenders.append(str(path.relative_to(_SRC)))
    assert not offenders, (
        f"raw capture events emitted outside the central layer: {offenders}"
    )
