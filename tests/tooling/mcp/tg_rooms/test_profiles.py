"""dev and prod are two complete, disjoint quadruples (plan T18 test 1)."""

from __future__ import annotations

import inspect

import pytest

from tooling.mcp.tg_rooms.profiles import PROFILE_NAMES, ProfileError, load_profile
from tooling.mcp.tg_rooms.server import TOOL_CORES

_ENV = {
    "TG_ROOMS_DEV_API_ID": "34193717",
    "TG_ROOMS_DEV_API_HASH": "devhash",
    "TG_ROOMS_DEV_SESSION_DIR": "/root/.tg_rooms/dev",
    "TG_ROOMS_DEV_SOCKET_PATH": "/run/tg_rooms/dev.sock",
    "TG_ROOMS_DEV_DSN": "postgresql://localhost/bots_dev",
    "TG_ROOMS_DEV_BOT_TOKEN": "111:dev",
    "TG_ROOMS_PROD_API_ID": "99999999",
    "TG_ROOMS_PROD_API_HASH": "prodhash",
    "TG_ROOMS_PROD_SESSION_DIR": "/root/.tg_rooms/prod",
    "TG_ROOMS_PROD_SOCKET_PATH": "/run/tg_rooms/prod.sock",
    "TG_ROOMS_PROD_DSN": "postgresql://prod/bots",
    "TG_ROOMS_PROD_BOT_TOKEN": "222:prod",
}


def test_both_profiles_load() -> None:
    assert load_profile("dev", _ENV).name == "dev"
    assert load_profile("prod", _ENV).is_prod is True


def test_dev_and_prod_share_no_field_value() -> None:
    dev, prod = load_profile("dev", _ENV), load_profile("prod", _ENV)
    for field in (
        "api_id",
        "api_hash",
        "session_dir",
        "socket_path",
        "dsn",
        "bot_token",
    ):
        assert getattr(dev, field) != getattr(prod, field), field


def test_an_unnamed_profile_is_an_error_not_a_default() -> None:
    with pytest.raises(ProfileError, match="unknown profile"):
        load_profile("", _ENV)


def test_a_misspelled_profile_is_refused() -> None:
    with pytest.raises(ProfileError, match="unknown profile"):
        load_profile("production", _ENV)


def test_a_half_configured_environment_fails_loud() -> None:
    partial = {k: v for k, v in _ENV.items() if k != "TG_ROOMS_PROD_DSN"}
    with pytest.raises(ProfileError, match="TG_ROOMS_PROD_DSN"):
        load_profile("prod", partial)


def test_there_are_exactly_two_environments() -> None:
    assert set(PROFILE_NAMES) == {"dev", "prod"}


@pytest.mark.parametrize("tool", sorted(TOOL_CORES))
def test_every_tool_takes_profile_first_and_never_defaults_it(tool: str) -> None:
    params = inspect.signature(TOOL_CORES[tool]).parameters  # type: ignore[arg-type]
    first = next(iter(params.values()))
    assert first.name == "profile"
    assert first.default is inspect.Parameter.empty
