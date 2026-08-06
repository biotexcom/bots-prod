"""dev and prod as two complete, separate quadruples.

Nothing here is defaulted and nothing is shared. A tool that forgets to say which
environment it means does not get a guess — it gets an error, because the two
environments differ only in values, and a value silently taken from the wrong one
is how a test action lands on real people.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, get_args

type ProfileName = Literal["dev", "prod"]

PROFILE_NAMES: Final[frozenset[str]] = frozenset(get_args(ProfileName.__value__))

# One env var per field, per environment: TG_ROOMS_DEV_API_ID, TG_ROOMS_PROD_DSN, …
_FIELDS: Final[tuple[str, ...]] = (
    "API_ID",
    "API_HASH",
    "SESSION_DIR",
    "SOCKET_PATH",
    "DSN",
    "BOT_TOKEN",
)


class ProfileError(Exception):
    """The named environment is unknown or not fully configured."""


@dataclass(frozen=True, slots=True)
class Profile:
    """One environment's complete quadruple: credentials, account, socket, database."""

    name: ProfileName
    api_id: int
    api_hash: str
    session_dir: Path
    socket_path: Path
    dsn: str
    bot_token: str
    ssh_host: str = ""
    remote_argv: tuple[str, ...] = ()

    @property
    def is_prod(self) -> bool:
        """Whether actions on this profile touch real people."""
        return self.name == "prod"


def _var(name: str, field: str) -> str:
    return "TG_ROOMS_" + name.upper() + "_" + field


def load_profile(name: str, env: Mapping[str, str] | None = None) -> Profile:
    """Build one environment's profile, or raise `ProfileError`.

    `env` is injectable so tests never read the real process environment.
    """
    import os

    if name not in PROFILE_NAMES:
        raise ProfileError("unknown profile: " + repr(name) + " (dev or prod)")
    source = os.environ if env is None else env
    missing = [_var(name, f) for f in _FIELDS if not source.get(_var(name, f))]
    if missing:
        raise ProfileError("missing environment: " + ", ".join(missing))
    api_id = source[_var(name, "API_ID")]
    if not api_id.isdigit():
        raise ProfileError(_var(name, "API_ID") + " must be digits")
    remote = source.get(_var(name, "REMOTE_CMD"), "")
    return Profile(
        name=name,  # type: ignore[arg-type]
        api_id=int(api_id),
        api_hash=source[_var(name, "API_HASH")],
        session_dir=Path(source[_var(name, "SESSION_DIR")]),
        socket_path=Path(source[_var(name, "SOCKET_PATH")]),
        dsn=source[_var(name, "DSN")],
        bot_token=source[_var(name, "BOT_TOKEN")],
        ssh_host=source.get(_var(name, "SSH_HOST"), ""),
        remote_argv=tuple(remote.split()) if remote else (),
    )
