"""Belt-coverage map — «модель отрабатывает всегда» (design §4.1 item 12).

EVERY mandatory brain duty on every surface sits in this table with its
belt tier; every ENFORCEABLE row's guard is source-asserted so it cannot
silently unwire. LIVING TABLE (rider R3): a later phase that adds or
changes a mandatory brain duty updates BELT_ROWS in the SAME commit.

Tiers (design §4.1-12): tool_boundary — the tool refuses incomplete input
(strongest, args visible) · outcome_seatbelt — the ✅ press verifies the
DB outcome (`outcome_ok`) · claim_guard — the Stop-hook said-vs-done belt ·
polygon_only — the code cannot SEE the failure (collapse into another
action, misclassification — no said-vs-done contradiction exists;
`libs/llm/hooks/claim_guard.py` docstring).

Escalation contract on every belt: one free in-turn retry, then exactly
ONE error-topic page — never a stream (owner «верно», 2026-07-24).
"""

from dataclasses import dataclass
from pathlib import Path

_TIERS = frozenset({"tool_boundary", "outcome_seatbelt", "claim_guard", "polygon_only"})


@dataclass(frozen=True)
class BeltRow:
    duty: str
    surface: str
    tier: str
    guard_file: str  # "" for polygon_only
    guard_marker: str  # substring proving the guard is wired


BELT_ROWS: tuple[BeltRow, ...] = (
    BeltRow(
        "record the verdict after ✅ (never words-only)",
        "doctor",
        "outcome_seatbelt",
        "apps/doctor/features/dialog/handlers.py",
        "outcome_ok",
    ),
    BeltRow(
        # fix-5 F2-68 case-3 (rider R3 — the belt map is a LIVING table): the
        # «donor answer» half of this duty retired with the donor-try node, so
        # the row follows the surviving decision tool.
        "record a decision after ✅",
        "doctor",
        "outcome_seatbelt",
        "apps/doctor/mcp_tools_decision.py",
        "decision_committed",
    ),
    BeltRow(
        "raise the relay for a hand-off (never claim it silently)",
        "doctor",
        "claim_guard",
        "apps/doctor/providers/operator.py",
        "[[SILENT: proposal posted",
    ),
    BeltRow(
        "never narrate a tool call as text",
        "doctor",
        "claim_guard",
        "apps/doctor/providers/operator.py",
        "[calling propose_relay",
    ),
    BeltRow(
        "never blame an invisible tool with zero attempts",
        "doctor",
        "claim_guard",
        "apps/doctor/providers/operator.py",
        "ExcuseClaim",
    ),
    BeltRow(
        "compose the live all-normal summary at collection",
        "lab",
        "tool_boundary",
        "apps/lab/services/lab_intake_service.py",
        "composed_summary_required",
    ),
    BeltRow(
        "compose the live bare-approved summary",
        "doctor",
        "tool_boundary",
        "apps/doctor/mcp_tools.py",
        "missing composed summary",
    ),
    BeltRow(
        "cite a rights holder for any verdict / decision",
        "doctor",
        "tool_boundary",
        "apps/doctor/mcp_tools.py",
        "uncited author",
    ),
    BeltRow(
        "motivation + evidence on every reject",
        "doctor",
        "tool_boundary",
        "apps/doctor/mcp_tools.py",
        "empty motivation",
    ),
    BeltRow(
        # fix-6 T5 Step 4b (owner 2026-07-28 «добавь»): the producer's
        # reschedule now refuses a reasonless call at the tool boundary.
        "carry the manager's reason on every reschedule (F2-36)",
        "producer",
        "tool_boundary",
        "apps/potential/mcp_producer_tools.py",
        "reason_required",
    ),
    BeltRow(
        # The CLI reschedule flows have NO tool boundary to refuse at — the
        # brain's ❓ gate plus the «Reason Quality» bar are the whole
        # enforcement, and the polygon owns their incidence. Recorded honestly
        # rather than left off the map (rider R3).
        "carry the manager's reason on a CLI reschedule (F2-36)",
        "normalizer-cli",
        "polygon_only",
        "",
        "",
    ),
    BeltRow(
        "deep-read a file before ANY verdict about it (F2-52)",
        "lab",
        "polygon_only",
        "",
        "",
    ),
    BeltRow(
        "deliver answers/asks to the manager — no silent pass (F2-49)",
        "lab",
        "polygon_only",
        "",
        "",
    ),
    BeltRow(
        "relay collapse into another action (F2-PRE1 family)",
        "doctor",
        "polygon_only",
        "",
        "",
    ),
    BeltRow(
        "anchor a reply when answering ONE concrete message (F2-12 smart reply)",
        "doctor+lab",
        "polygon_only",
        "",
        "",
    ),
    BeltRow(
        "re-judge after new lines: unchanged → SILENT (button returns), "
        "changed → new confirm (F2-53 §4)",
        "doctor+lab",
        "polygon_only",
        "",
        "",
    ),
)


def test_every_enforceable_row_is_wired() -> None:
    for row in BELT_ROWS:
        if row.tier == "polygon_only":
            continue
        src = Path(row.guard_file).read_text(encoding="utf-8")
        assert row.guard_marker in src, (
            f"belt UNWIRED: «{row.duty}» ({row.surface}) — {row.guard_file} "
            f"lost {row.guard_marker!r}"
        )


def test_rows_are_well_formed() -> None:
    assert len({(r.duty, r.surface) for r in BELT_ROWS}) == len(BELT_ROWS)
    for row in BELT_ROWS:
        assert row.tier in _TIERS
        assert (row.tier == "polygon_only") == (row.guard_file == "")
