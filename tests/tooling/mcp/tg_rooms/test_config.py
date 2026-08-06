"""The daemon profile (plan T17 — `daemon/config.py`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tooling.mcp.tg_rooms.daemon.config import ConfigError, load_config

_ENV = {
    "TG_ROOMS_PROFILE": "dev",
    "TG_ROOMS_API_ID": "34193717",
    "TG_ROOMS_API_HASH": "deadbeef",
    "TG_ROOMS_SESSION_DIR": "/root/.tg_rooms/dev",
    "TG_ROOMS_SOCKET_PATH": "/run/tg_rooms/dev.sock",
    "TG_ROOMS_DSN": "postgresql://localhost/bots_dev",
}


def test_a_complete_environment_builds_the_profile() -> None:
    config = load_config(_ENV)
    assert config.profile == "dev"
    assert config.api_id == 34193717
    assert config.session_dir == Path("/root/.tg_rooms/dev")
    # The name follows the profile — this exact file already exists on the LAB box.
    assert config.session_path == Path("/root/.tg_rooms/dev/tg_rooms_dev.session")


def test_the_prod_account_file_is_a_different_file() -> None:
    prod = load_config({**_ENV, "TG_ROOMS_PROFILE": "prod"})
    assert prod.session_name == "tg_rooms_prod"


def test_the_account_file_lives_outside_the_repo() -> None:
    # The volume-secret rule: nothing secret is ever inside the tree.
    assert not str(load_config(_ENV).session_path).startswith("/root/clinic-bot")


@pytest.mark.parametrize("missing", sorted(_ENV))
def test_every_required_variable_fails_loud_when_absent(missing: str) -> None:
    env = {k: v for k, v in _ENV.items() if k != missing}
    with pytest.raises(ConfigError, match=missing):
        load_config(env)


def test_a_non_numeric_api_id_is_refused() -> None:
    with pytest.raises(ConfigError, match="TG_ROOMS_API_ID must be digits"):
        load_config({**_ENV, "TG_ROOMS_API_ID": "34193717x"})


def test_the_error_topic_is_optional_and_defaults_to_silence() -> None:
    config = load_config(_ENV)
    assert config.error_topic_group_id == 0
    assert config.error_topic_id == 0


def test_a_negative_error_group_id_is_read_as_given() -> None:
    config = load_config({**_ENV, "TG_ROOMS_ERROR_GROUP_ID": "-1004349282840"})
    assert config.error_topic_group_id == -1004349282840
