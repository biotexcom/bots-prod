"""The current-versions fact sheet — EXTRACTED, never generated.

A passport audit asks one question: does this skill still tell the truth? The
expensive half of that question is "what IS the truth today", and a model
answering it from memory is exactly how a skill rots in the first place. So
the sheet is built here, mechanically, by reading five vendor endpoints, and
handed to every auditor VERBATIM as data with an explicit ban on overriding
it from memory (design f6, owner-locked 2026-08-05).

Built ONCE per run and shared by every auditor of that run: the GitHub API
allows 60 unauthenticated requests an hour and this sheet makes 15 of them.
A dead or rate-limited source degrades to an explicit `unknown` row — it
never raises, and it never silently disappears.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

import httpx
import stamina
import structlog

from libs.core.logging_config import setup_logging

logger = structlog.get_logger(__name__)

#: Where a subject's truth lives. One kind = one endpoint shape = one parser.
SourceKind = Literal["pypi", "npm", "github_releases", "endoflife", "telegram_bot_api"]

_TIMEOUT_S = 20.0
_HEADERS = {
    "User-Agent": "clinic-bot-selfheal/1.0 (estate passport audit)",
    "Accept": "application/json",
}
_CHANGELOG_URL = "https://core.telegram.org/bots/api-changelog"
#: The changelog lists newest first, so the FIRST match is the current one.
_BOT_API_RE = re.compile(r"Bot API (\d+\.\d+)")


@dataclass(frozen=True, slots=True)
class VersionSubject:
    """One thing a skill may make a version claim about, and where truth lives."""

    #: What the auditor reads in the sheet, e.g. "aiogram".
    name: str
    kind: SourceKind
    #: pypi/npm package · "owner/repo" · endoflife product · "" for telegram.
    locator: str


@dataclass(frozen=True, slots=True)
class SubjectReading:
    """What one subject read as, or why it could not be read."""

    subject: VersionSubject
    version: str | None
    source_url: str
    #: Why the version is unknown; None when it was read.
    note: str | None = None


@dataclass(frozen=True, slots=True)
class FactSheet:
    """Every subject's live version at one instant, as handed to an auditor."""

    built_at: datetime
    readings: tuple[SubjectReading, ...]

    def render(self) -> str:
        """The text an auditor prompt quotes — one subject per line."""
        stamp = self.built_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        head = f"CURRENT VERSIONS — extracted mechanically {stamp}, NOT from memory."
        bodies = [
            f"{r.subject.name} = "
            + (
                r.version
                if r.version is not None
                else f"unknown — could not read ({r.note})"
            )
            for r in self.readings
        ]
        width = max((len(b) for b in bodies), default=0)
        lines = [
            f"{body.ljust(width)}  ({reading.source_url})"
            for body, reading in zip(bodies, self.readings, strict=True)
        ]
        return "\n".join([head, *lines])


def _url_for(subject: VersionSubject) -> str:
    """The one endpoint that answers for this subject."""
    match subject.kind:
        case "pypi":
            return f"https://pypi.org/pypi/{subject.locator}/json"
        case "npm":
            return f"https://registry.npmjs.org/{subject.locator}/latest"
        case "github_releases":
            return f"https://api.github.com/repos/{subject.locator}/releases/latest"
        case "endoflife":
            # v1 deliberately: the legacy /api/<p>.json form still answers
            # today but is the deprecated one.
            return f"https://endoflife.date/api/v1/products/{subject.locator}"
        case "telegram_bot_api":
            return _CHANGELOG_URL


def _text_at(payload: object, *keys: str) -> str:
    """Dig a non-empty string out of nested mappings; ValueError otherwise.

    Every shape failure surfaces as ValueError on purpose: the caller's
    degrade-per-subject catch then covers the whole family, so an unexpected
    payload can only ever cost ONE unknown row, never the sheet.
    """
    trail = ".".join(keys)
    node: object = payload
    for key in keys:
        if not isinstance(node, Mapping) or key not in node:
            raise ValueError(f"payload has no '{trail}'")
        node = node[key]
    if not isinstance(node, str) or not node.strip():
        raise ValueError(f"'{trail}' is not a non-empty string")
    return node.strip()


def _read_pypi(payload: object) -> str:
    return _text_at(payload, "info", "version")


def _read_npm(payload: object) -> str:
    return _text_at(payload, "version")


def _read_github_releases(payload: object) -> str:
    # Kept VERBATIM, `v` prefix and all: the sheet reports what the source
    # says, and normalising it here would be this module editing its truth.
    return _text_at(payload, "tag_name")


def _read_endoflife(payload: object) -> str:
    if not isinstance(payload, Mapping):
        raise ValueError("payload is not an object")
    result = payload.get("result")
    if not isinstance(result, Mapping):
        raise ValueError("payload has no 'result'")
    releases = result.get("releases")
    if not isinstance(releases, list) or not releases:
        raise ValueError("payload has no 'result.releases'")
    newest = releases[0]
    latest = _text_at(newest, "latest", "name")
    cycle = _text_at(newest, "name")
    # "18.4 (cycle 18)": a skill may claim either number, so name both.
    return latest if latest == cycle else f"{latest} (cycle {cycle})"


def _read_telegram_bot_api(payload: object) -> str:
    if not isinstance(payload, str):
        raise ValueError("the changelog did not come back as text")
    match = _BOT_API_RE.search(payload)
    if match is None:
        raise ValueError("no 'Bot API <n>.<n>' heading in the changelog")
    return match.group(1)


_PARSERS: Mapping[SourceKind, Callable[[object], str]] = {
    "pypi": _read_pypi,
    "npm": _read_npm,
    "github_releases": _read_github_releases,
    "endoflife": _read_endoflife,
    "telegram_bot_api": _read_telegram_bot_api,
}


def _pypi(name: str, locator: str | None = None) -> VersionSubject:
    return VersionSubject(name=name, kind="pypi", locator=locator or name)


def _eol(name: str, locator: str | None = None) -> VersionSubject:
    return VersionSubject(name=name, kind="endoflife", locator=locator or name)


def _gh(locator: str) -> VersionSubject:
    return VersionSubject(
        name=locator.split("/")[-1], kind="github_releases", locator=locator
    )


#: What the estate's skills actually make version claims about. A new row is
#: DATA — adding one needs no code change. Names are unique (guard test), so
#: the two Redis subjects say which one they are.
SUBJECTS: tuple[VersionSubject, ...] = (
    _pypi("aiogram"),
    _pypi("asyncpg"),
    _pypi("redis-py", "redis"),
    _pypi("fastapi"),
    _pypi("pydantic"),
    _pypi("dishka"),
    _pypi("structlog"),
    _pypi("pytest"),
    _pypi("pytest-asyncio"),
    _pypi("httpx"),
    _pypi("stamina"),
    _pypi("hypothesis"),
    _pypi("mutmut"),
    _pypi("ruff"),
    _pypi("mypy"),
    _pypi("uv"),
    _eol("python"),
    _eol("postgresql"),
    _eol("redis-server", "redis"),
    _eol("nginx"),
    _eol("mongodb"),
    _eol("alpine-linux"),
    _eol("nodejs"),
    _eol("elasticsearch"),
    # Kafka publishes TAGS, not GitHub releases: /releases/latest is a
    # permanent 404 (proven live 2026-08-05), so its truth is read here.
    _eol("kafka", "apache-kafka"),
    _gh("prometheus/prometheus"),
    _gh("prometheus/alertmanager"),
    _gh("prometheus/node_exporter"),
    _gh("google/cadvisor"),
    _gh("grafana/grafana"),
    _gh("grafana/loki"),
    _gh("traefik/traefik"),
    _gh("go-gitea/gitea"),
    _gh("ClickHouse/ClickHouse"),
    _gh("minio/minio"),
    _gh("fluent/fluent-bit"),
    _gh("nats-io/nats-server"),
    _gh("rabbitmq/rabbitmq-server"),
    _gh("caddyserver/caddy"),
    _gh("axllent/mailpit"),
    VersionSubject(name="biome", kind="npm", locator="@biomejs/biome"),
    VersionSubject(name="telegram-bot-api", kind="telegram_bot_api", locator=""),
)

#: url -> parsed JSON, or raw text when the body is not JSON.
Fetcher = Callable[[str], object]


@stamina.retry(on=httpx.TransportError, attempts=3)
def _get(client: httpx.Client, url: str) -> object:
    """One GET, retried on TRANSPORT failures only.

    A 4xx/5xx is `HTTPStatusError`, not a transport failure: retrying a 403
    from a rate-limited GitHub would just spend the next hour's budget too.
    """
    response = client.get(url)
    response.raise_for_status()
    try:
        return response.json()
    except ValueError:
        return response.text


def _why(exc: Exception) -> str:
    """One short line naming why a subject could not be read."""
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        rate_limited = ": rate-limited" if code in (403, 429) else ""
        return f"HTTP {code}{rate_limited}"
    return f"{type(exc).__name__}: {exc}"


def _read_all(
    fetch: Fetcher, subjects: tuple[VersionSubject, ...]
) -> tuple[SubjectReading, ...]:
    readings: list[SubjectReading] = []
    for subject in subjects:
        url = _url_for(subject)
        # The parser lookup is OUTSIDE the try on purpose, and KeyError is
        # NOT in the tuple below: every parser funnels shape failures through
        # `_text_at`'s ValueError, so any KeyError is a BUG (a missing kind,
        # a future parser indexing the payload directly) — to surface, never
        # a subject to degrade.
        parse = _PARSERS[subject.kind]
        try:
            version = parse(fetch(url))
        except (httpx.HTTPError, ValueError) as exc:
            note = _why(exc)
            logger.warning(
                "fact_sheet_subject_unknown",
                subject=subject.name,
                url=url,
                reason=note,
            )
            readings.append(
                SubjectReading(subject=subject, version=None, source_url=url, note=note)
            )
        else:
            readings.append(
                SubjectReading(subject=subject, version=version, source_url=url)
            )
    return tuple(readings)


def build_fact_sheet(
    *, fetch: Fetcher | None = None, subjects: tuple[VersionSubject, ...] = SUBJECTS
) -> FactSheet:
    """Read every subject's live version; a dead source degrades to unknown.

    `fetch=None` uses the real httpx client (one connection pool for the whole
    sheet). Tests always pass a fake, so the suite never touches the network.
    """
    logger.info("fact_sheet_started", subjects=len(subjects))
    if fetch is None:
        with httpx.Client(
            timeout=httpx.Timeout(_TIMEOUT_S),
            headers=_HEADERS,
            follow_redirects=True,
        ) as client:
            readings = _read_all(lambda url: _get(client, url), subjects)
    else:
        readings = _read_all(fetch, subjects)
    known = sum(1 for r in readings if r.version is not None)
    logger.info("fact_sheet_completed", known=known, total=len(subjects))
    return FactSheet(built_at=datetime.now(UTC), readings=readings)


def _main() -> None:
    setup_logging(json_logs=False)
    print(build_fact_sheet().render())


if __name__ == "__main__":
    _main()
