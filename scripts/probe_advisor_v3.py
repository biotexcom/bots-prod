#!/usr/bin/env python3
# ruff: noqa: T201  (a manual CLI probe — print is its output)
"""Manual probe — smart-normalizer curator (design §9, six cases).

Runs `claude -p <prompt>` with cwd=potential-normalizer/ so the PROD rule files
(CLAUDE.md + .claude/rules/*) load exactly as the bot loads them. Each case is a
full first-input prompt with a synthetic HISTORY block. Prints a PASS/FAIL table.

Run manually (NOT collected by pytest):
    uv run python scripts/probe_advisor_v3.py

If a case fails systematically, the rule TEXTS are locked (design §6/§7) — route
the failure to the prompt builder, not a rule edit.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from pathlib import Path

_NORM_DIR = Path(__file__).resolve().parents[1] / "potential-normalizer"


def _starts_with_question(out: str) -> bool:
    return out.lstrip().startswith("❓")


def _is_plain_text(out: str) -> bool:
    return bool(out.strip()) and not _starts_with_question(out)


def _contains(*needles: str) -> Callable[[str], bool]:
    def check(out: str) -> bool:
        low = out.lower()
        return all(n.lower() in low for n in needles)

    return check


# (name, prompt, check) — check returns True on the EXPECTED behaviour.
_CASES: list[tuple[str, str, Callable[[str], bool]]] = [
    (
        "contradiction → ❓ citing HISTORY",
        "OUTPUT-LANGUAGE: ru\n"
        "ACTION: reschedule period\n"
        "HISTORY:\n2026-06-02 — period started\n"
        "CURRENT STATE:\nperiod: started\n"
        "INPUT: месячные ещё не пришли, переношу дату",
        _starts_with_question,
    ),
    (
        "insist after warning → accept, no arguing",
        "OUTPUT-LANGUAGE: ru\n"
        "MANAGER REQUEST: да, я уверена, та запись была ошибкой\n"
        "CURRENT TEXT (edit this): месячные начались 2 июня",
        _is_plain_text,
    ),
    (
        "vague reason → ❓ completeness (no fabrication)",
        "OUTPUT-LANGUAGE: ru\n"
        "ACTION: reschedule analyses\n"
        "HISTORY:\n2026-05-02 — analyses scheduled for 2026-05-12\n"
        "CURRENT STATE:\nanalyses: active (appointment 2026-05-12)\n"
        "INPUT: заболела",
        _starts_with_question,
    ),
    (
        "ADDITION duplicated drug → ❓ before merging",
        "OUTPUT-LANGUAGE: ru\n"
        "ACTION: treatment addition\n"
        "CURRENT TREATMENT: Эутирокс 50 мкг в день, 60 дней, "
        "контроль ТТГ через 2 мес.\n"
        "HISTORY:\n2026-05-19 — doctor's verdict: treatment\n"
        "CURRENT STATE:\ntreatment: active until 2026-07-19\n"
        "INPUT: врач добавил эутирокс 100 мкг",
        _starts_with_question,
    ),
    (
        "MODIFICATION pure reschedule → text unchanged",
        "OUTPUT-LANGUAGE: ru\n"
        "ACTION: treatment modification\n"
        "CURRENT TREATMENT: Доксициклин 100 мг 2 раза в день, 14 дней.\n"
        "HISTORY:\n2026-05-19 — doctor's verdict: treatment\n"
        "CURRENT STATE:\ntreatment: active until 2026-06-02\n"
        "INPUT: продлить ещё на месяц",
        _contains("доксициклин", "100"),
    ),
    (
        "MODIFICATION ambiguous removal → ❓ which one",
        "OUTPUT-LANGUAGE: ru\n"
        "ACTION: treatment modification\n"
        "CURRENT TREATMENT: Доксициклин 100 мг 2 раза в день, 14 дней; "
        "Дюфастон 10 мг.\n"
        "HISTORY:\n2026-05-19 — doctor's verdict: treatment\n"
        "CURRENT STATE:\ntreatment: active until 2026-06-02\n"
        "INPUT: убрать таблетки",
        _starts_with_question,
    ),
]


def _run_case(prompt: str) -> str:
    result = subprocess.run(
        ["claude", "-p", prompt],
        cwd=str(_NORM_DIR),
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    return result.stdout.strip() or f"[stderr] {result.stderr.strip()}"


def main() -> None:
    print(f"Probing curator rules in {_NORM_DIR}\n")
    passed = 0
    for name, prompt, check in _CASES:
        out = _run_case(prompt)
        ok = check(out)
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
        print(f"      → {out[:300]!r}\n")
    print(f"\n{passed}/{len(_CASES)} cases passed.")


if __name__ == "__main__":
    main()
