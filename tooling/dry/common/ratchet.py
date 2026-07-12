"""Shared baseline shell for the three dry ratchets (dry-3-fix №16).

FUNCTIONS ONLY — the three baselines have different schemas; an ABC over the
measure bodies is the Metz wrong abstraction (owner Q4, pinned — do not
"improve").
"""

import argparse
import json
from pathlib import Path


def load_json_baseline(path: Path, *, schema: int) -> dict[str, object]:
    """Parsed baseline payload; raises ValueError on schema mismatch."""
    data: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != schema:
        raise ValueError(f"unknown baseline schema: {data.get('schema')!r}")
    return data


def write_json_baseline(
    path: Path, payload: dict[str, object], *, ensure_ascii: bool = True
) -> None:
    """Write a baseline JSON with the house format (indent 2, trailing newline)."""
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=ensure_ascii) + "\n",
        encoding="utf-8",
    )


def refuse_existing_snapshot(path: Path, tool: str) -> bool:
    """True (message printed) when a baseline exists — rebaseline is owner-reviewed."""
    if not path.exists():
        return False
    print(
        f"{tool}: {path} exists — rebaseline is an "
        "owner-reviewed commit: delete the file first"
    )
    return True


def add_ratchet_modes(parser: argparse.ArgumentParser, *modes: str) -> None:
    """Mutually-exclusive required ``--<mode>`` store_true flags on the parser."""
    group = parser.add_mutually_exclusive_group(required=True)
    for mode in modes:
        group.add_argument(f"--{mode}", action="store_true")
