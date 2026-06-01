"""Manager-level docs (flat docs/<project>/*.md) carry NO technical content.

MAXIMALLY STRICT: beyond an explicit keyword list it forbids snake_case
identifiers, function-call patterns, CamelCase identifiers, dotted code idents,
file paths, and fenced ```lang code blocks. `_ALLOW` strips genuine
manager-facing product tokens before the scan so they never false-positive.

Files are auto-discovered (glob) — new flat files are covered automatically.
system/ is excluded by the non-recursive glob. `_KNOWN_DIRTY` is a SHRINKING
baseline of files still awaiting a manager/system split (content phase); the
ratchet test forces each entry out the moment that file becomes clean.
"""
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_DOCS = _ROOT / "docs"
_PROJECTS = ("potential", "call", "ad_telegram")

# Heavy technical content, to be split into manager/system pairs in the content
# phase. This set may ONLY shrink (enforced by the ratchet test below).
_KNOWN_DIRTY = {"main-card.md", "terminal.md", "track-b.md"}

# Genuine manager-facing product tokens — stripped before the strict scan.
_ALLOW = re.compile(r"\bWhatsApp\b|\bWebApp\b|\bwa\.me\b|\bt\.me\b")

_FORBIDDEN = re.compile(
    r"""(?xm)
      ^```[A-Za-z]+                          # fenced code block with a language
    | \b[a-z]+_[a-z0-9_]+\b                  # snake_case identifier (x_y)
    | \b[a-z_][a-z0-9_]*\(                   # function-call pattern  name(
    | \b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b   # CamelCase identifier
    | \b[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]+   # dotted code ident  a.b
    | \b[\w-]+/[\w/.-]*\.\w+                 # file path  a/b.ext
    | \bRedis\b | \bDishka\b | \bjsonb\b | \bRPC\b
    | ^\#\#\s*Файлы                          # "## Файлы" tech heading
    """
)


def _flat_md_files():
    for proj in _PROJECTS:
        d = _DOCS / proj
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):  # non-recursive: system/ excluded
            yield f


def _hits(path: Path) -> list[str]:
    text = _ALLOW.sub(" ", path.read_text(encoding="utf-8"))
    return _FORBIDDEN.findall(text)


def test_flat_manager_specs_have_no_technical_content():
    offenders = {}
    for f in _flat_md_files():
        if f.name in _KNOWN_DIRTY:
            continue
        hits = _hits(f)
        if hits:
            offenders[str(f.relative_to(_ROOT))] = sorted(set(hits))
    assert not offenders, f"technical content in manager specs: {offenders}"


def test_known_dirty_baseline_only_shrinks():
    """Ratchet: a baseline file that is gone OR already clean must be removed."""
    for name in _KNOWN_DIRTY:
        matches = [f for f in _flat_md_files() if f.name == name]
        assert matches, f"{name} in _KNOWN_DIRTY but not a flat file — remove it"
        assert _hits(matches[0]), f"{name} is now clean — remove it from _KNOWN_DIRTY"
