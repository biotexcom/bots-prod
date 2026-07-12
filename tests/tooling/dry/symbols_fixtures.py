"""Shared fixture tree for the dry-3 symbols tests (engine + shard generator)."""

from pathlib import Path

_FIXTURE_FILES = {
    "apps/demo/services/thing_service.py": '''
"""Service module."""


class ThingService:
    """Orchestrates things."""

    def build_report(self, day: str) -> str:
        """Builds the daily report."""
        return day

    def _private(self) -> None: ...


def build_thing(kind: str) -> str:
    return kind


MAX_THINGS = 5
''',
    "apps/demo/handlers/entry.py": '''
"""Handlers module."""


def on_click(payload: str) -> None:
    """Module-level handler — must be excluded (handlers FUNC rule)."""


class ClickCb:
    """Not a CallbackData subclass — stays (service class)."""
''',
    "apps/demo/providers/wiring.py": '''
"""Provider module — everything here is excluded (providers rule)."""


def provide_thing() -> int:
    """Wiring."""
    return 1
''',
    "apps/demo/states.py": '''
"""Flow states."""

from aiogram.fsm.state import State, StatesGroup


class FlowSG(StatesGroup):
    waiting = State()
''',
    "libs/demo/errors.py": '''
"""Errors."""


class ThingError(Exception):
    """Raised when the thing breaks."""
''',
    "apps/demo/templates.py": '''
"""Templates module."""

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, field_validator as fv, model_validator


@dataclass(frozen=True, slots=True)
class DemoTemplates:
    """Demo template texts."""

    @staticmethod
    def render_prompt(name: str) -> str:
        """Renders the demo prompt."""
        return name


class DemoPort(Protocol):
    """Demo DI port."""

    def fetch_thing(self, key: str) -> str: ...


class DemoRequest(BaseModel):
    """Demo request model."""

    name: str

    @fv("name", mode="before")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Pydantic plumbing — must be excluded from the index."""
        return v

    @model_validator(mode="after")
    def validate_whole(self) -> "DemoRequest":
        """Pydantic plumbing — must be excluded from the index."""
        return self


ANNOTATION_ONLY: int
''',
}


def make_tree(tmp_path: Path) -> Path:
    """Write the fixture apps/+libs tree (with package __init__s) under tmp_path."""
    for rel, body in _FIXTURE_FILES.items():
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body)
    for pkg_init in (
        "apps/__init__.py",
        "apps/demo/__init__.py",
        "apps/demo/services/__init__.py",
        "apps/demo/handlers/__init__.py",
        "apps/demo/providers/__init__.py",
        "libs/__init__.py",
        "libs/demo/__init__.py",
    ):
        (tmp_path / pkg_init).write_text("")
    return tmp_path
