"""The daemon's profile — every value from the environment, none from a repo file.

The MTProto credentials and the account file live OUTSIDE the tree (dev:
`/root/.tg_rooms/dev/`, chmod 600) and reach the process only as environment
variables, so nothing secret is ever committed, printed, or recorded.

Missing configuration fails LOUD at startup: a daemon that boots with half a
profile would fail later, on a live bootstrap, in front of the owner.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

type Profile = str  # "dev" | "prod" — the env supplies it, the daemon never guesses

_REQUIRED: Final[tuple[str, ...]] = (
    "TG_ROOMS_PROFILE",
    "TG_ROOMS_API_ID",
    "TG_ROOMS_API_HASH",
    "TG_ROOMS_SESSION_DIR",
    "TG_ROOMS_SOCKET_PATH",
    "TG_ROOMS_DSN",
)

# The account file's basename inside TG_ROOMS_SESSION_DIR is `tg_rooms_<profile>`
# — fixed, not configurable: one daemon per environment holds exactly one account,
# and the dev file already on the LAB box is `tg_rooms_dev.session`.
SESSION_PREFIX: Final[str] = "tg_rooms"

HEARTBEAT_SECONDS: Final[int] = 60


class ConfigError(Exception):
    """The environment does not describe a runnable daemon."""


@dataclass(frozen=True, slots=True)
class DaemonConfig:
    """Everything the daemon needs to run, resolved once at startup."""

    profile: Profile
    api_id: int
    api_hash: str
    session_dir: Path
    socket_path: Path
    dsn: str
    bot_token: str
    error_topic_group_id: int
    error_topic_id: int

    @property
    def session_name(self) -> str:
        """The account file's basename, without its suffix."""
        return f"{SESSION_PREFIX}_{self.profile}"

    @property
    def session_path(self) -> Path:
        """Where the account file lives. Never rendered into any output."""
        return self.session_dir / f"{self.session_name}.session"


def _int_or_zero(raw: str | None) -> int:
    return int(raw) if raw and raw.lstrip("-").isdigit() else 0


def load_config(env: Mapping[str, str] | None = None) -> DaemonConfig:
    """Build the profile from the environment, or raise `ConfigError`.

    `env` is injectable so tests never touch the real process environment.
    """
    source = os.environ if env is None else env
    missing = [name for name in _REQUIRED if not source.get(name)]
    if missing:
        raise ConfigError(f"missing environment: {', '.join(missing)}")
    api_id = source["TG_ROOMS_API_ID"]
    if not api_id.isdigit():
        raise ConfigError("TG_ROOMS_API_ID must be digits")
    return DaemonConfig(
        profile=source["TG_ROOMS_PROFILE"],
        api_id=int(api_id),
        api_hash=source["TG_ROOMS_API_HASH"],
        session_dir=Path(source["TG_ROOMS_SESSION_DIR"]),
        socket_path=Path(source["TG_ROOMS_SOCKET_PATH"]),
        dsn=source["TG_ROOMS_DSN"],
        bot_token=source.get("TG_ROOMS_BOT_TOKEN", ""),
        error_topic_group_id=_int_or_zero(source.get("TG_ROOMS_ERROR_GROUP_ID")),
        error_topic_id=_int_or_zero(source.get("TG_ROOMS_ERROR_TOPIC_ID")),
    )
