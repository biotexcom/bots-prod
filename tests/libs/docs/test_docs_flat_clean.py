"""Manager-level docs (flat docs/<project>/*.md) carry NO technical content.

MAXIMALLY STRICT: beyond an explicit keyword list it forbids snake_case
identifiers, function-call patterns, CamelCase identifiers, dotted code idents,
file paths, SCREAMING_SNAKE constants, and fenced ```lang code blocks. `_ALLOW`
strips the SPECIFIC tokens it lists (WhatsApp/WebApp/wa.me/t.me + the on-screen
string foydalanuvchi_nomi) before the scan — it is NOT a general guarantee: any
OTHER CamelCase or dotted brand name must be added to `_ALLOW` or it will be
flagged.

Deliberately NOT forbidden, because they are legitimate manager-spec idioms:
bare ``` fences (screen mock-ups), inline-backtick button labels like
`[🔄 Передать]`, and single-token ALL-CAPS words (RU/UZ/HTML). Only ALL-CAPS
tokens WITH an underscore (SCREAMING_SNAKE) are treated as code constants —
single-word capitals stay allowed so RU/UZ table headers never false-positive.

Files are auto-discovered (glob) — new flat files are covered automatically.
system/ is excluded by the non-recursive glob. There is NO exemption set: a
SHRINKING `_KNOWN_DIRTY` baseline + ratchet existed only while the manager/system
split was in progress, and was removed once every flat spec became clean (the
potential-skills phase). Every flat spec is now held clean unconditionally; the
per-clause probes below are the positive lock that no `_FORBIDDEN` clause was lost.
"""

import re
from collections.abc import Iterator
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_DOCS = _ROOT / "docs"
_PROJECTS = ("potential", "call", "ad_telegram", "qa", "webapp")

# Genuine manager-facing product tokens — stripped before the strict scan.
# `foydalanuvchi_nomi` is an ON-SCREEN string (the webapp username placeholder,
# verbatim from the JS i18n), not a code identifier — without stripping it the
# snake_case clause would flag the webapp skill's "All strings" table.
# `ad_telegram-<stem>` is the MANDATORY skill frontmatter name (`{proj}-{stem}`,
# enforced below) — the project dir itself is snake_case, so the name token is
# stripped or the frontmatter would trip the snake_case clause.
_ALLOW = re.compile(
    r"\bWhatsApp\b|\bWebApp\b|\bwa\.me\b|\bt\.me\b|\bfoydalanuvchi_nomi\b"
    r"|\bad_telegram-[a-z-]+\b"
)

_FORBIDDEN = re.compile(
    r"""(?xm)
      ^```[A-Za-z]+                          # fenced code block with a language
    | \b[a-z]+_[a-z0-9_]+\b                  # snake_case identifier (x_y)
    | \b[a-z_][a-z0-9_]*\(                   # function-call pattern  name(
    | \b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b   # CamelCase identifier
    | \b[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]+   # dotted code ident  a.b
    | \b[\w-]+/[\w/.-]*\.\w+                 # file path  a/b.ext
    | \b[A-Z][A-Z0-9]*_[A-Z0-9_]+\b         # SCREAMING_SNAKE constant (WAITING_COKE)
    | \bRedis\b | \bDishka\b | \bjsonb\b | \bRPC\b
    | ^\#\#\s*Файлы                          # "## Файлы" tech heading
    """
)

# A flat manager spec IS a Claude Code SKILL.md, so it MUST carry valid skill
# frontmatter. Covers every project that ships as Skills. New SKILL_PROJECTS
# add themselves here.
_FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
_SKILL_PROJECTS = ("call", "potential", "qa", "webapp", "ad_telegram", "lab")


def _flat_md_files() -> Iterator[Path]:
    for proj in _PROJECTS:
        d = _DOCS / proj
        if not d.is_dir():
            continue
        yield from sorted(d.glob("*.md"))  # non-recursive: system/ excluded


def _hits(path: Path) -> list[str]:
    text = _ALLOW.sub(" ", path.read_text(encoding="utf-8"))
    return _FORBIDDEN.findall(text)


def test_skill_projects_ship_flat_specs() -> None:
    # Drift-lock floor: every glob-driven test here iterates files, so an emptied
    # or renamed docs/<proj>/ would silently iterate ZERO files and pass green.
    # Assert each skill project actually ships flat specs so emptiness fails loud.
    for proj in _SKILL_PROJECTS:
        d = _DOCS / proj
        assert d.is_dir(), f"docs/{proj}/ is missing"
        assert list(d.glob("*.md")), f"docs/{proj}/ ships no flat specs"


def test_flat_manager_specs_have_no_technical_content() -> None:
    # Every flat manager spec is now clean (the migration ratchet emptied out in
    # the potential-skills phase); there is no exemption set any more.
    offenders: dict[str, list[str]] = {}
    for f in _flat_md_files():
        hits = _hits(f)
        if hits:
            offenders[str(f.relative_to(_ROOT))] = sorted(set(hits))
    assert not offenders, f"technical content in manager specs: {offenders}"


def test_skill_specs_under_500_lines() -> None:
    # A SKILL.md must stay ≤500 lines (no bundled files — the read-only assistant
    # cannot Read). An oversized spec is split into more manager skills, never
    # trimmed into system/.
    for proj in _SKILL_PROJECTS:
        d = _DOCS / proj
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            n = len(f.read_text(encoding="utf-8").splitlines())
            assert n <= 500, (
                f"{proj}/{f.name}: {n} lines > 500 (skill limit) — split it"
            )


# One probe per _FORBIDDEN clause, each crafted to hit ONLY its own clause
# (verified isolated). The real specs are clean, so the no-technical-content test
# never exercises a single clause. These probes are the per-clause positive lock:
# silently dropping any one clause from _FORBIDDEN turns this test RED. The four
# tech-keyword literals get one probe each so losing any single literal (not just
# the whole clause) is also caught.
_CLAUSE_PROBES = {
    "fenced code block": "```python\n",
    "snake_case": "foo_bar",
    "function call": "render(",
    "CamelCase": "CamelCase",
    "dotted ident": "obj.attr",
    "file path": "x/Y.Z",
    "SCREAMING_SNAKE": "WAITING_COKE",
    "tech keyword Redis": "Redis",
    "tech keyword Dishka": "Dishka",
    "tech keyword jsonb": "jsonb",
    "tech keyword RPC": "RPC",
    "Файлы heading": "## Файлы",
}

# Legitimate manager-spec idioms that MUST stay allowed. Locks against the inverse
# regression: a clause turning greedy, or _ALLOW silently becoming a no-op (which
# would let WhatsApp/WebApp trip the CamelCase clause).
_ALLOWED_IDIOMS = (
    "```",  # bare mock-up fence (no language)
    "[🔄 Передать]",  # inline button label
    "СТРОГО",  # single-word ALL-CAPS RU header
    "HTML",  # single-word ALL-CAPS
    "WhatsApp wa.me t.me WebApp",  # stripped product tokens
    "foydalanuvchi_nomi",  # on-screen UZ username placeholder (stripped)
    "ad_telegram-ad-intake",  # skill frontmatter name of a snake_case project
)


def test_forbidden_regex_catches_each_technical_category() -> None:
    for label, probe in _CLAUSE_PROBES.items():
        assert _FORBIDDEN.findall(probe), (
            f"{label}: {probe!r} no longer flagged — a _FORBIDDEN clause was lost"
        )


def test_forbidden_regex_allows_manager_idioms() -> None:
    for idiom in _ALLOWED_IDIOMS:
        cleaned = _ALLOW.sub(" ", idiom)
        assert not _FORBIDDEN.findall(cleaned), (
            f"manager idiom wrongly flagged: {idiom!r}"
        )


def test_flat_specs_have_skill_frontmatter() -> None:
    for proj in _SKILL_PROJECTS:
        proj_dir = _DOCS / proj
        if not proj_dir.is_dir():
            continue
        for f in sorted(proj_dir.glob("*.md")):
            text = f.read_text(encoding="utf-8")
            m = _FRONTMATTER.match(text)
            assert m, f"{proj}/{f.name}: missing YAML frontmatter (a SKILL.md needs it)"
            fm = m.group(1)
            name = re.search(r"^name:\s*(\S+)\s*$", fm, re.MULTILINE)
            assert name, f"{proj}/{f.name}: frontmatter missing 'name'"
            assert name.group(1) == f"{proj}-{f.stem}", (
                f"{proj}/{f.name}: name must be '{proj}-{f.stem}', "
                f"got '{name.group(1)}'"
            )
            desc = re.search(r"^description:\s*(.+\S)\s*$", fm, re.MULTILINE)
            assert desc, (
                f"{proj}/{f.name}: frontmatter missing a non-empty 'description'"
            )
            # setup_qa_assistant.sh builds the specs-index title from the first
            # '# ' heading under `set -euo pipefail`; no H1 aborts the deploy build.
            assert re.search(r"(?m)^# \S", text), (
                f"{proj}/{f.name}: missing a '# ' H1 heading"
            )
