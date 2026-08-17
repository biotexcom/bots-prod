"""Belt-coverage map — «модель отрабатывает всегда» (design §4.1 item 12).

EVERY mandatory brain duty on every surface sits in this table with its
belt tier; every ENFORCEABLE row's guard is source-asserted so it cannot
silently unwire. LIVING TABLE (rider R3): a later phase that adds or
changes a mandatory brain duty updates BELT_ROWS in the SAME commit.

Tiers (design §4.1-12): tool_boundary — the tool refuses incomplete input
(strongest, args visible) · outcome_seatbelt — the ✅ press verifies the
DB outcome (`outcome_ok`) · claim_guard — the Stop-hook said-vs-done belt ·
self_report — the brain states a FACT about the INPUT up front and the duty
follows from that fact by rule, so Stop time is a plain comparison (owner
2026-07-28; it exists to MANUFACTURE a said-vs-done half where there was
none) · polygon_only — the code cannot SEE the failure (misclassification,
a judgment with no factual trigger).

WHEN A NEW DUTY GETS A HOOK (the rule, owner 2026-07-28). Both must hold:
  1. the duty turns on a FACT about the input, not on taste. «Which ids does
     this reply answer» is a fact; «is this reason material enough» is taste,
     and a self-report on taste is just the same judgment asked twice.
  2. the duty DEMONSTRABLY breaks — a red probe or a case-bank entry. Do not
     instrument what is not failing: every field costs tokens on every reply
     and adds a second way to be wrong (act wrong AND report wrong).
Two or three reported facts per surface is the ceiling. Past that the brain
fills a form instead of working (brain-template: bloat lowers recall).

THE BELT LANGUAGE RULE (owner 2026-08-18). A belt compares MACHINE facts —
a structured self-report field, the tool-call journal, a code token — NEVER
natural-language words. A word list («Записал», «инструмент недоступен») is a
forbidden trigger: it is brittle to paraphrase (a miss reads as safety),
bound to one language, and grows a row per phrasing. When a duty needs a
«said» half, MANUFACTURE it as a machine field in [[SELF:]] — the
`travels_out` and `recorded` precedents.

Escalation contract on every belt: one free in-turn retry, then exactly
ONE error-topic page — never a stream (owner «верно», 2026-07-24).
"""

from dataclasses import dataclass
from pathlib import Path

_TIERS = frozenset(
    {
        "tool_boundary",
        "outcome_seatbelt",
        "claim_guard",
        "self_report",
        "polygon_only",
    }
)


@dataclass(frozen=True)
class BeltRow:
    duty: str
    surface: str
    tier: str
    guard_file: str  # "" for polygon_only
    guard_marker: str  # substring proving the guard is wired


BELT_ROWS: tuple[BeltRow, ...] = (
    BeltRow(
        # The no-button rework: the ✅ press is gone — the outcome truth is the
        # tool's own commit signal, set strictly AFTER the sink insert returns.
        "record the verdict on the rights holder's word (never words-only)",
        "doctor",
        "outcome_seatbelt",
        "apps/doctor/mcp_tools.py",
        "ctx.signals.verdict_committed = True",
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
        # Owner 2026-08-18 — the universal form: the brain STATES the recording
        # in the [[SELF:]] machine field and the hook compares it against the
        # turn's real calls, both directions, in any reply language.
        "never claim a recording without the tool call (and never record silently)",
        "doctor",
        "self_report",
        "libs/llm/hooks/claim_guard.py",
        "record_tools",
    ),
    BeltRow(
        "never narrate a tool call as text",
        "doctor",
        "claim_guard",
        "apps/doctor/providers/operator.py",
        "[calling record_",
    ),
    BeltRow(
        # fix-1 F2-22's Russian excuse word-list is DELETED (the language
        # rule above) — an excuse now reads `recorded: none` and the polygon
        # measures silence-on-a-pronouncement; the machine half is the row
        # above.
        "never blame an invisible tool with zero attempts",
        "doctor",
        "polygon_only",
        "",
        "",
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
        # owner 2026-07-28. Was polygon_only until this phase: the anchor duty
        # had no «said» half, so nothing could be compared. The self-report
        # supplies one — the brain names the ids its reply is about, and one id
        # means one anchor.
        "anchor the reply to the message it is ABOUT (F2-12)",
        "doctor+lab",
        "self_report",
        "libs/llm/hooks/claim_guard.py",
        "rests_on",
    ),
    BeltRow(
        # owner 2026-07-28. THE relay collapse (S1/S2 · C13/F2-49) — the form
        # the tool-call belt could never see, because folding a hand-off into
        # another action tells no lie. The brain now names the ids whose words
        # must leave the room, and silence contradicts that.
        "raise the relay for words the reply itself says must leave the room",
        "doctor+lab",
        "self_report",
        "libs/llm/hooks/claim_guard.py",
        "travels_out",
    ),
    BeltRow(
        "deep-read a file before ANY verdict about it (F2-52)",
        "lab",
        "polygon_only",
        "",
        "",
    ),
    BeltRow(
        # PARTLY covered by the self_report rows above since 2026-07-28 — but
        # only when the brain reports the fact correctly. It stays polygon_only
        # because an UNDER-report still drops the words silently, and that
        # residual is measured, not enforced.
        "deliver answers/asks to the manager — no silent pass (F2-49)",
        "lab",
        "polygon_only",
        "",
        "",
    ),
    BeltRow(
        # Same partial cover, same residual: the doctor's live run on 2026-07-28
        # reported `travels_out: []` for a complaint that should travel, so the
        # collapse survives an honest belt. Incidence stays the polygon's.
        "relay collapse into another action (F2-PRE1 family)",
        "doctor",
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
