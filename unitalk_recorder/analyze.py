"""Analyze recordings — 3-way mapping: transcription x state/cause x disposition."""

import asyncio
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import asyncpg


async def _load_dispositions(db_url: str, contact_ids: set[int]) -> dict[int, str | None]:
    """Fetch disposition for each contact_id from Postgres."""
    if not contact_ids:
        return {}
    pool = await asyncpg.create_pool(dsn=db_url, min_size=1, max_size=2)
    try:
        rows = await pool.fetch(
            """
            SELECT id, disposition
            FROM call_bot.contacts
            WHERE id = ANY($1::bigint[])
            """,
            list(contact_ids),
        )
        return {row["id"]: row["disposition"] for row in rows}
    finally:
        await pool.close()


def _load_recordings(recordings_dir: Path) -> list[dict]:
    """Load all JSON recording metadata from directory tree."""
    records = []
    for json_file in sorted(recordings_dir.rglob("*.json")):
        try:
            data = json.loads(json_file.read_text())
            records.append(data)
        except (json.JSONDecodeError, OSError) as exc:
            print(f"[WARN] Skipping {json_file}: {exc}")
    return records


def _print_report(
    records: list[dict],
    dispositions: dict[int, str | None],
) -> None:
    """Print 3-way mapping table."""
    groups: dict[tuple[str, int | None], list[dict]] = defaultdict(list)
    for r in records:
        key = (r.get("state", "?"), r.get("cause"))
        groups[key].append(r)

    for (state, cause), items in sorted(groups.items()):
        cause_str = str(cause) if cause is not None else "?"
        print(f"\n=== {state} / {cause_str} ({len(items)} recordings) ===")

        text_counter: Counter[str] = Counter()
        text_dispositions: dict[str, Counter[str]] = defaultdict(Counter)

        for item in items:
            text = item.get("transcription", "[empty]")
            text_counter[text] += 1
            cid = item.get("contact_id")
            disp = dispositions.get(cid, "?") or "?"
            text_dispositions[text][disp] += 1

        for text, count in text_counter.most_common():
            disps = text_dispositions[text]
            disp_str = ", ".join(f"{d}({c})" for d, c in disps.most_common())
            print(f'  "{text}" — {count}x  |  dispositions: {disp_str}')

    print(f"\n--- Total: {len(records)} recordings ---")


async def main(recordings_path: str, db_url: str) -> None:
    recordings_dir = Path(recordings_path).expanduser()
    if not recordings_dir.exists():
        print(f"Directory not found: {recordings_dir}")
        sys.exit(1)

    records = _load_recordings(recordings_dir)
    if not records:
        print("No recordings found.")
        sys.exit(0)

    print(f"Loaded {len(records)} recordings")

    contact_ids = {r["contact_id"] for r in records if "contact_id" in r}
    dispositions = await _load_dispositions(db_url, contact_ids)
    print(f"Fetched {len(dispositions)} dispositions from DB")

    _print_report(records, dispositions)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python analyze.py <recordings_dir> <database_url>")
        print("Example: python analyze.py ~/recordings/ postgresql://bots:password@localhost:5432/bots")
        sys.exit(1)
    asyncio.run(main(sys.argv[1], sys.argv[2]))
