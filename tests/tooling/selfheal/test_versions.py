"""The current-versions fact sheet: extracted mechanically, never generated.

Every payload below is a VERBATIM shrink of a live probe run 2026-08-05
against PyPI / npm / GitHub releases / endoflife.date / the Telegram
changelog (captured in the phase plan, commit `2ccad1830` — the plan file
itself dies at phase close, git log is the archive). The suite never touches
the network: `build_fact_sheet` always gets a fake fetcher here.
"""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest

from tooling.selfheal.versions import (
    SUBJECTS,
    FactSheet,
    SubjectReading,
    VersionSubject,
    build_fact_sheet,
)

_AIOGRAM = VersionSubject(name="aiogram", kind="pypi", locator="aiogram")
_BIOME = VersionSubject(name="biome", kind="npm", locator="@biomejs/biome")
_CADDY = VersionSubject(
    name="caddy", kind="github_releases", locator="caddyserver/caddy"
)
_PYTHON = VersionSubject(name="python", kind="endoflife", locator="python")
_BOT_API = VersionSubject(name="telegram-bot-api", kind="telegram_bot_api", locator="")

_CANNED: dict[str, object] = {
    "https://pypi.org/pypi/aiogram/json": {"info": {"version": "3.30.0"}},
    "https://registry.npmjs.org/@biomejs/biome/latest": {"version": "2.5.7"},
    "https://api.github.com/repos/caddyserver/caddy/releases/latest": {
        "tag_name": "v2.11.4"
    },
    "https://endoflife.date/api/v1/products/python": {
        "result": {"releases": [{"name": "3.14", "latest": {"name": "3.14.6"}}]}
    },
    "https://core.telegram.org/bots/api-changelog": (
        "<h4>Bot API 10.2</h4> ... <h4>Bot API 10.1</h4> ... <h4>Bot API 9.6</h4>"
    ),
}


def _canned_fetch(url: str) -> object:
    return _CANNED[url]


@pytest.mark.parametrize(
    ("subject", "want_version"),
    [
        (_AIOGRAM, "3.30.0"),
        (_BIOME, "2.5.7"),
        (_CADDY, "v2.11.4"),
        (_PYTHON, "3.14.6 (cycle 3.14)"),
        (_BOT_API, "10.2"),
    ],
)
def test_each_source_kind_reads_its_field(
    subject: VersionSubject, want_version: str
) -> None:
    sheet = build_fact_sheet(fetch=_canned_fetch, subjects=(subject,))

    (reading,) = sheet.readings
    assert reading.version == want_version
    assert reading.note is None
    assert reading.source_url.startswith("https://")


def test_an_unreadable_subject_degrades_to_unknown() -> None:
    # A dead or rate-limited source may never kill the sheet, and may never
    # disappear silently either: the row stays, saying it could not be read.
    def _fetch(url: str) -> object:
        if "caddy" in url:
            raise httpx.HTTPStatusError(
                "rate limited",
                request=httpx.Request("GET", url),
                response=httpx.Response(403),
            )
        return _canned_fetch(url)

    sheet = build_fact_sheet(fetch=_fetch, subjects=(_AIOGRAM, _CADDY))

    by_name = {r.subject.name: r for r in sheet.readings}
    assert by_name["aiogram"].version == "3.30.0"
    assert by_name["caddy"].version is None
    assert by_name["caddy"].note is not None
    assert "403" in by_name["caddy"].note
    rendered = sheet.render()
    assert "caddy = unknown — could not read (HTTP 403" in rendered


def test_a_payload_of_the_wrong_shape_degrades_that_subject_only() -> None:
    sheet = build_fact_sheet(
        fetch=lambda url: {"nothing": "useful"}, subjects=(_AIOGRAM,)
    )

    (reading,) = sheet.readings
    assert reading.version is None
    assert reading.note is not None


def test_render_states_the_extraction_time_and_bans_memory() -> None:
    sheet = FactSheet(
        built_at=datetime(2026, 8, 5, 3, 14, tzinfo=UTC),
        readings=(
            SubjectReading(
                subject=_AIOGRAM,
                version="3.30.0",
                source_url="https://pypi.org/pypi/aiogram/json",
            ),
        ),
    )

    rendered = sheet.render()

    assert rendered.startswith("CURRENT VERSIONS — extracted mechanically ")
    assert "2026-08-05T03:14:00" in rendered
    assert "NOT from memory" in rendered
    assert "aiogram = 3.30.0" in rendered
    assert "(https://pypi.org/pypi/aiogram/json)" in rendered


def test_every_subject_has_a_unique_name() -> None:
    names = [s.name for s in SUBJECTS]

    assert len(names) == len(set(names))
    assert len(SUBJECTS) >= 42
    assert {s.kind for s in SUBJECTS} == {
        "pypi",
        "npm",
        "github_releases",
        "endoflife",
        "telegram_bot_api",
    }


def test_every_source_kind_has_a_parser() -> None:
    # `_url_for`'s match is mypy-exhaustive, but a dict literal is not: a 6th
    # SourceKind with a URL and no parser would only fail at runtime. This
    # guard makes the pairing an always-checked invariant, independent of the
    # mypy scope (step-6 review, type-design finding 6).
    from typing import get_args

    from tooling.selfheal.versions import _PARSERS, SourceKind

    assert set(_PARSERS) == set(get_args(SourceKind))


def test_an_endoflife_payload_with_empty_releases_degrades() -> None:
    payload: dict[str, object] = {"result": {"releases": []}}

    sheet = build_fact_sheet(fetch=lambda url: payload, subjects=(_PYTHON,))

    (reading,) = sheet.readings
    assert reading.version is None
    assert reading.note is not None


def test_a_changelog_without_a_bot_api_heading_degrades() -> None:
    telegram = next(s for s in SUBJECTS if s.kind == "telegram_bot_api")

    sheet = build_fact_sheet(
        fetch=lambda url: "a page that never names the API version",
        subjects=(telegram,),
    )

    (reading,) = sheet.readings
    assert reading.version is None
    assert reading.note is not None
