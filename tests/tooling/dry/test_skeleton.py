"""tooling/ is an importable dev-only package (dry-1 T1)."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def test_tooling_package_importable() -> None:
    import tooling.dry  # in-function on purpose: the import IS the assertion

    assert tooling.dry.__file__ is not None


def test_dockerignore_excludes_tooling() -> None:
    lines = (_ROOT / ".dockerignore").read_text().splitlines()
    assert "tooling" in lines


def test_readme_states_scaling_rule() -> None:
    text = (_ROOT / "tooling/dry/README.md").read_text()
    assert "1 mechanism = 1 folder" in text
