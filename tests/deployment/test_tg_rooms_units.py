"""The daemon's two deployment units (plan T19).

Nothing here deploys anything — it reads the committed unit files and asserts the
properties that decide whether the daemon survives a reboot, a redeploy and a
`docker compose down`. A unit is only ever wrong once, on the day it matters.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

_ROOT = Path(__file__).resolve().parents[2]
_COMPOSE = _ROOT / "deployment/prod/compose.yaml"
_UNIT = _ROOT / "tooling/mcp/tg_rooms/systemd/tg-rooms-daemon.service"
_SERVICE = "tg-rooms-daemon"
_SESSION_MOUNT = "/var/lib/tg_rooms"


@pytest.fixture(scope="module")
def compose() -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load(_COMPOSE.read_text(encoding="utf-8"))
    return loaded


@pytest.fixture(scope="module")
def service(compose: dict[str, Any]) -> dict[str, Any]:
    assert _SERVICE in compose["services"], "the daemon has no prod service"
    entry: dict[str, Any] = compose["services"][_SERVICE]
    return entry


@pytest.fixture(scope="module")
def unit() -> dict[str, str]:
    lines = _UNIT.read_text(encoding="utf-8").splitlines()
    pairs: dict[str, str] = {}
    for line in lines:
        if "=" in line and not line.startswith("#") and not line.startswith("["):
            key, _, value = line.partition("=")
            # Environment= repeats; keep them joined so the assertions can search.
            pairs[key] = pairs.get(key, "") + " " + value if key in pairs else value
    return pairs


def test_the_service_restarts_itself(service: dict[str, Any]) -> None:
    assert service["restart"] == "unless-stopped"


def test_the_command_is_exec_form(service: dict[str, Any]) -> None:
    # A string command goes through a shell, which swallows SIGTERM and turns
    # the 30-second grace period into a 30-second wait followed by SIGKILL.
    assert isinstance(service["command"], list)
    assert service["command"][:3] == [
        "python",
        "-m",
        "tooling.mcp.tg_rooms.daemon.main",
    ]


def test_pid_one_is_an_init(service: dict[str, Any]) -> None:
    assert service["init"] is True


def test_the_daemon_gets_time_to_close_the_account_file(
    service: dict[str, Any],
) -> None:
    assert service["stop_grace_period"] == "30s"


def test_the_account_file_lives_on_a_named_volume(
    service: dict[str, Any], compose: dict[str, Any]
) -> None:
    mounts = {m.split(":")[1]: m.split(":")[0] for m in service["volumes"]}
    assert _SESSION_MOUNT in mounts, "no volume at the session path"
    volume = mounts[_SESSION_MOUNT]
    assert volume in compose["volumes"], "the session volume is not declared"


def test_the_socket_lives_on_its_own_volume(service: dict[str, Any]) -> None:
    mounts = {m.split(":")[1] for m in service["volumes"]}
    assert "/run/tg_rooms" in mounts


def test_logs_are_rotated_by_journald_like_every_sibling(
    service: dict[str, Any], compose: dict[str, Any]
) -> None:
    # The whole prod stack logs to journald with a tag; journald owns rotation.
    # A json-file driver here would be the one service journald never rotates.
    assert service["logging"]["driver"] == "journald"
    assert service["logging"]["options"]["tag"]
    drivers = {
        s["logging"]["driver"] for s in compose["services"].values() if "logging" in s
    }
    assert drivers == {"journald"}


def test_memory_is_capped(service: dict[str, Any]) -> None:
    assert service["deploy"]["resources"]["limits"]["memory"] == "512M"


def test_secrets_come_from_the_env_file_never_baked(service: dict[str, Any]) -> None:
    assert service["env_file"] == ".env"
    # Nothing that looks like a credential is written into the compose file.
    rendered = yaml.safe_dump(service)
    for smell in ("API_HASH:", "BOT_TOKEN:", "api_hash", "bot_token"):
        assert smell not in rendered


def test_the_daemon_reuses_the_app_image(
    service: dict[str, Any], compose: dict[str, Any]
) -> None:
    assert service["image"] == compose["services"]["api"]["image"]


def test_the_dev_unit_restarts_forever(unit: dict[str, str]) -> None:
    assert unit["Restart"] == "always"


def test_the_dev_unit_starts_the_daemon_entrypoint(unit: dict[str, str]) -> None:
    assert "tooling.mcp.tg_rooms.daemon.main" in unit["ExecStart"]


def test_the_dev_workdir_is_outside_the_repo(unit: dict[str, str]) -> None:
    # The account file must never sit where a checkout or `git clean` can reach.
    assert unit["WorkingDirectory"] == "/root/.tg_rooms/dev"
    assert not unit["WorkingDirectory"].startswith("/root/clinic-bot")


def test_the_dev_unit_points_at_the_account_directory(unit: dict[str, str]) -> None:
    assert "/root/.tg_rooms/dev" in unit["Environment"]


def test_the_dev_unit_carries_no_credential() -> None:
    text = _UNIT.read_text(encoding="utf-8")
    assert "TG_ROOMS_API_HASH=" not in text
    assert "TG_ROOMS_BOT_TOKEN=" not in text
    # …they arrive from a file outside the repo instead.
    assert "EnvironmentFile=" in text


def test_the_dev_unit_stops_gracefully(unit: dict[str, str]) -> None:
    assert unit["KillSignal"] == "SIGTERM"
    assert unit["TimeoutStopSec"] == "30"
