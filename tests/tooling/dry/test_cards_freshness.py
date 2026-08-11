"""Card scope parsing + the freshness back wall (dry-3 row 6)."""

import subprocess
from pathlib import Path

import pytest

from tooling.dry.cards_freshness import check_freshness
from tooling.dry.registry.cards import CardScope, parse_cards

_CARD_WITH_SCOPE = """\
### libs.demo.x
`libs/demo/x.py`
**Card scope:** paths `a.py`, `b.py` · verified `abc1234`
- **Use when:** testing.
"""

_CARD_LEGACY = """\
### libs.demo.y
`libs/demo/y.py`
- **Use when:** testing legacy shape.
"""


def _skill_dir(tmp_path: Path, body: str) -> Path:
    skill = tmp_path / "skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text(body)
    return skill


def test_scope_line_roundtrips(tmp_path: Path) -> None:
    cards = parse_cards(_skill_dir(tmp_path, _CARD_WITH_SCOPE))
    assert len(cards) == 1
    assert cards[0].scope is not None
    assert cards[0].scope.paths == ("a.py", "b.py")
    assert cards[0].scope.sha == "abc1234"


def test_legacy_card_defaults_unstamped(tmp_path: Path) -> None:
    cards = parse_cards(_skill_dir(tmp_path, _CARD_LEGACY))
    assert len(cards) == 1
    assert cards[0].scope is None


# ── freshness against a throwaway git repo ────────────────────────────────────


def _git(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )
    return proc.stdout.strip()


def _make_repo(tmp_path: Path) -> tuple[Path, str]:
    """Repo with one committed libs/demo/x.py; returns (repo, its short sha)."""
    repo = tmp_path / "repo"
    (repo / "libs/demo").mkdir(parents=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t")
    _git(repo, "config", "user.name", "t")
    (repo / "libs/demo/x.py").write_text("X = 1\n")
    _git(repo, "add", "libs/demo/x.py")
    _git(repo, "commit", "-q", "-m", "seed")
    return repo, _git(repo, "rev-parse", "--short", "HEAD")


def _card(sha: str | None) -> str:
    scope = (
        f"**Card scope:** paths `libs/demo/x.py` · verified `{sha}`\n" if sha else ""
    )
    return f"### libs.demo.x\n`libs/demo/x.py`\n{scope}- **Use when:** testing.\n"


def test_untouched_paths_stay_fresh(tmp_path: Path) -> None:
    repo, sha = _make_repo(tmp_path)
    skill = _skill_dir(tmp_path, _card(sha))
    report = check_freshness(repo, skill)
    assert [c.key for c in report.fresh] == ["libs.demo.x"]
    assert not report.stale and not report.unstamped


def test_changed_paths_flag_stale(tmp_path: Path) -> None:
    repo, sha = _make_repo(tmp_path)
    (repo / "libs/demo/x.py").write_text("X = 2\n")
    _git(repo, "add", "libs/demo/x.py")
    _git(repo, "commit", "-q", "-m", "change x")
    report = check_freshness(repo, _skill_dir(tmp_path, _card(sha)))
    assert [e.card.key for e in report.stale] == ["libs.demo.x"]
    assert report.stale[0].reason == f"changed since {sha}"
    assert not report.fresh and not report.unstamped


def test_gone_scope_path_flags_stale(tmp_path: Path) -> None:
    repo, sha = _make_repo(tmp_path)
    card = (
        f"### libs.demo.x\n`libs/demo/x.py`\n"
        f"**Card scope:** paths `libs/demo/GONE.py` · verified `{sha}`\n"
        "- **Use when:** testing.\n"
    )
    report = check_freshness(repo, _skill_dir(tmp_path, card))
    assert len(report.stale) == 1
    assert report.stale[0].reason == "path gone: libs/demo/GONE.py"


def test_check_mode_reds_on_a_stale_card(tmp_path: Path) -> None:
    # check.sh step 7c calls `--check`: a stale stamp must exit non-zero, so a
    # card documenting code that moved after its verified sha blocks the gate.
    from tooling.dry.cards_freshness import main

    repo, sha = _make_repo(tmp_path)
    (repo / "libs/demo/x.py").write_text("X = 2\n")
    _git(repo, "add", "libs/demo/x.py")
    _git(repo, "commit", "-q", "-m", "change x")
    skill = _skill_dir(tmp_path, _card(sha))
    assert main(["--root", str(repo), "--skill-dir", str(skill), "--check"]) == 1


def test_check_mode_stays_green_when_every_card_is_fresh(tmp_path: Path) -> None:
    from tooling.dry.cards_freshness import main

    repo, sha = _make_repo(tmp_path)
    skill = _skill_dir(tmp_path, _card(sha))
    assert main(["--root", str(repo), "--skill-dir", str(skill), "--check"]) == 0


def test_zero_cards_prints_warning(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from tooling.dry.cards_freshness import main

    repo, _ = _make_repo(tmp_path)
    empty = tmp_path / "empty-skill"
    empty.mkdir()
    (empty / "SKILL.md").write_text("# no cards here\n")
    rc = main(["--root", str(repo), "--skill-dir", str(empty)])
    out = capsys.readouterr().out
    assert rc == 0  # nothing stale to red
    assert "WARNING — 0 cards parsed" in out


def test_real_skill_dir_parses_stamped_cards() -> None:
    _ROOT = Path(__file__).resolve().parents[3]
    cards = parse_cards(_ROOT / ".claude/skills/dry")
    assert len(cards) >= 4, "0/few cards parsed — parser or skill-dir breakage"
    assert sum(1 for c in cards if c.scope is not None) >= 4  # be9f6869 set


def test_missing_scope_line_reports_unstamped(tmp_path: Path) -> None:
    repo, _ = _make_repo(tmp_path)
    report = check_freshness(repo, _skill_dir(tmp_path, _card(None)))
    assert [c.key for c in report.unstamped] == ["libs.demo.x"]
    assert not report.fresh and not report.stale


def test_scope_line_without_backticked_paths_stays_unstamped(tmp_path: Path) -> None:
    # `git log <sha>..HEAD --` with ZERO pathspecs is UNRESTRICTED log — a
    # degenerate scope must never reach the git check as an empty CardScope.
    card = (
        "### libs.demo.x\n`libs/demo/x.py`\n"
        "**Card scope:** paths none · verified `abc1234`\n"
        "- **Use when:** testing.\n"
    )
    skill = tmp_path / "skill"
    skill.mkdir()
    (skill / "SKILL.md").write_text(card)
    cards = parse_cards(skill)
    assert len(cards) == 1
    assert cards[0].scope is None


def test_cardscope_rejects_empty_paths() -> None:
    with pytest.raises(ValueError, match="empty paths"):
        CardScope(paths=(), sha="abc1234")
