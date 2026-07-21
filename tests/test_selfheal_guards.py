"""selfheal f1 drift-locks (design §3-J): gitignore guard, invisible-Unicode
scanner, settings/hooks owner-sha lock."""

from __future__ import annotations

import subprocess
from pathlib import Path

from tests.boundary_helpers import _REPO_ROOT, iter_repo_files
from tooling.selfheal.sanitize import find_invisible


def test_compact_snapshots_dir_is_gitignored_and_untracked() -> None:
    gitignore = (_REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "docs/compact-snapshots/" in gitignore.splitlines()
    assert "tooling/selfheal/backups/" in gitignore.splitlines()
    for guarded_dir in ("docs/compact-snapshots", "tooling/selfheal/backups"):
        tracked = subprocess.run(
            ["git", "ls-files", guarded_dir],
            cwd=_REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        assert tracked == "", f"tracked files under {guarded_dir}: {tracked}"


def test_estate_has_no_invisible_unicode(tmp_path: Path) -> None:
    # Non-vacuity: the detector fires on a poisoned synthetic file.
    poisoned = tmp_path / "x.md"
    poisoned.write_text("hello​world", encoding="utf-8")
    assert find_invisible(poisoned.read_text(encoding="utf-8"))

    # Root CLAUDE.md is a registered BRAIN artifact (seed_estate) yet lives
    # outside the walked areas — scan it explicitly.
    estate_files = [_REPO_ROOT / "CLAUDE.md"]
    for area in (".claude", "ai"):
        estate_files.extend(iter_repo_files(under=area))

    offenders: list[str] = []
    for path in estate_files:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binary or unreadable — not an instruction file
        hits = find_invisible(text)
        if hits:
            offenders.append(f"{path}: {sorted({h.codepoint for h in hits})}")
    assert offenders == [], (
        "invisible/trick Unicode inside the instruction estate (D29-C2) — "
        "strip it or, for a PROVEN-legit emoji ZWJ sequence, extend the "
        f"sanitize allowlist with owner sign-off: {offenders}"
    )


def _config_sha() -> str:
    """Recompute the manifest: sorted `relpath\\0bytes` over the governed set."""
    import hashlib

    parts: list[bytes] = []
    files = [
        _REPO_ROOT / ".claude/settings.json",
        _REPO_ROOT / ".claude/settings.local.json",
        *iter_repo_files(suffix=".sh", under=".claude/hooks"),
    ]
    for path in sorted(set(files)):
        rel = path.relative_to(_REPO_ROOT).as_posix()
        parts.append(rel.encode() + b"\x00" + path.read_bytes())
    return hashlib.sha256(b"".join(parts)).hexdigest()


def test_settings_and_hooks_match_owner_approved_sha() -> None:
    manifest = (
        (_REPO_ROOT / ".claude/approved-config.sha256")
        .read_text(encoding="utf-8")
        .strip()
    )
    assert manifest == _config_sha(), (
        "settings.json / settings.local.json / hooks changed without the "
        "owner's approval stamp (D29-C1). If the owner just approved a "
        "change: regenerate — bash .claude/hooks/lib-config-sha.sh > "
        ".claude/approved-config.sha256. (_config_sha here is a deliberate "
        "Python twin of that lib: two implementations, one contract.)"
    )
