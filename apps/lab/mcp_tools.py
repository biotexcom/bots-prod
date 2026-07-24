"""The lab-operator's write tools — `record_analysis` (the CODE authority) and
`mark_collected` (the final AI approval). Self-registering on import (template:
potential/mcp_tools.py); surface-gated to LAB_OPERATOR only (design §1.4).

`record_analysis` carries the operator's slotting JUDGMENT (name-match / is-form /
which slot) into the deterministic code rulebook; the tool itself decides nothing
about age/dedup — it parses the args, resolves `LabIntakeService` from the APP
parent container (the MCP1 lesson), and returns the per-file verdict + N/M.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import structlog

from apps.lab.models.snapshot import Parameter
from apps.lab.services.lab_intake_service import LabIntakeService
from apps.lab.services.slotting import SlotDecision, SlottingInput
from libs.llm.mcp.registry import (
    AssistantTool,
    ToolContext,
    ToolResult,
    all_tools,
    register_tool,
)
from libs.models.enums import BloodType, Surface

logger = structlog.get_logger(__name__)

_VALID_FLAGS = {"normal", "above", "below"}
# ф3 §4.3: the real blood groups the hook may persist — UNKNOWN ("Не знаю") is
# EXCLUDED so an unsure read never overwrites the card's group.
_VALID_BLOOD_TYPES = frozenset(
    bt.value for bt in BloodType if bt is not BloodType.UNKNOWN
)

_RECORD_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "send_id": {"type": "integer"},
        "file_id": {"type": "string"},
        "name_match": {
            "type": "boolean",
            "description": "does the form's patient name match the passport name?",
        },
        "is_form": {
            "type": "boolean",
            "description": "a real analysis result form (not a selfie/receipt)?",
        },
        "in_panel": {
            "type": "boolean",
            "description": "does the analysis belong to this girl's required panel?",
        },
        "form_date": {
            "type": "string",
            "description": "the form's date, ISO YYYY-MM-DD (omit if undated)",
        },
        "seen_description": {
            "type": "string",
            "description": "your one-line UZ 'what I saw' summary for the reply",
        },
        "is_ultrasound": {
            "type": "boolean",
            "description": (
                "Is this file an ultrasound (УЗИ)? true for a УЗИ photo/PDF/video, "
                "false otherwise (e.g. a blood test or a non-ultrasound video)."
            ),
        },
        "unreadable": {
            "type": "boolean",
            "description": (
                "The file WAS a form/document but could not be read (blurry, "
                "cropped, glare) — the reply asks to resend clearer."
            ),
        },
        "blood_type": {
            "type": "string",
            "description": (
                "For a «группа крови + резус» form: the group in canonical form "
                "(I+, I-, II+, II-, III+, III-, IV+, IV-). OMIT if unclear — do "
                "not guess (the card's group is left untouched)."
            ),
        },
        "slots": {
            "type": "array",
            "description": "the panel slot(s) this file fills",
            "items": {
                "type": "object",
                "properties": {
                    "panel_item": {"type": "string"},
                    "analysis_name": {"type": "string"},
                    "parameters": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "value": {"type": "string"},
                                "unit": {"type": "string"},
                                "reference": {"type": "string"},
                                "flag": {
                                    "type": "string",
                                    "enum": ["normal", "above", "below"],
                                },
                                "ref_version": {
                                    "type": "string",
                                    "description": (
                                        "the reference-range edition/version "
                                        "AS PRINTED on the form (omit if none)"
                                    ),
                                },
                                "extraction_confidence": {
                                    "type": "string",
                                    "enum": ["high", "medium", "low"],
                                    "description": (
                                        "how sure you are the value was read "
                                        "correctly from the file"
                                    ),
                                },
                            },
                        },
                    },
                    "conclusion": {
                        "type": "string",
                        "description": (
                            "УЗИ: the «Заключение:» text verbatim (omit if none)"
                        ),
                    },
                    "recommendation": {
                        "type": "string",
                        "description": (
                            "УЗИ: the «Рекомендовано:» text verbatim (omit if none)"
                        ),
                    },
                    "has_finding": {
                        "type": "boolean",
                        "description": (
                            "УЗИ: true when the conclusion NAMES a pathology "
                            "(аденомиоз, диффузные изменения…), false for «не выявлено»"
                        ),
                    },
                    "afc_present": {
                        "type": "boolean",
                        "description": (
                            "donor pelvic УЗИ (us_pelvis_afc): true ONLY when the "
                            "antral-follicle count is on the form; false if missing "
                            "(the slot stays open, the lab is asked to add it)"
                        ),
                    },
                },
                "required": ["panel_item", "analysis_name"],
            },
        },
    },
    "required": [
        "send_id",
        "file_id",
        "name_match",
        "is_form",
        "in_panel",
        "is_ultrasound",
        "seen_description",
        "slots",
    ],
}

_COLLECTED_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "send_id": {"type": "integer"},
        "composed_ru": {
            "type": "string",
            "description": (
                "REQUIRED when every result is normal (no deviations, no "
                "ultrasound findings): your live 1-2 sentence human summary "
                "for the manager's card, Russian. Composed fresh — never a "
                "canned phrase."
            ),
        },
        "composed_uz": {
            "type": "string",
            "description": "the same live summary in Uzbek (Latin script)",
        },
    },
    "required": ["send_id"],
}


def _text(text: str) -> ToolResult:
    return {"content": [{"type": "text", "text": text}]}


def _parse_date(raw: object) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw))
    except (ValueError, TypeError):
        return None


_VALID_CONFIDENCE = frozenset({"high", "medium", "low"})


def _parameter(raw: dict[str, Any]) -> Parameter:
    flag = str(raw.get("flag", "normal"))
    if flag not in _VALID_FLAGS:
        flag = "normal"
    # §9А(в): the schema enum is ADVISORY — re-validate; unknown → None.
    confidence_raw = raw.get("extraction_confidence")
    confidence = str(confidence_raw) if confidence_raw in _VALID_CONFIDENCE else None
    ref_version_raw = raw.get("ref_version")
    return Parameter(
        name=str(raw.get("name", "")),
        value=str(raw.get("value", "")),
        unit=str(raw.get("unit", "")),
        reference=str(raw.get("reference", "")),
        flag=flag,
        ref_version=str(ref_version_raw) if ref_version_raw else None,
        extraction_confidence=confidence,
        needs_review=confidence == "low",  # CODE-derived, never a model arg
    )


def _valid_blood_type(raw: object, *, send_id: int) -> str | None:
    """ф3 §4.3: the schema type is ADVISORY — re-validate against `BloodType`;
    unknown/garbage/UNKNOWN → None so a model typo never persists a bad group.
    A genuinely garbage value (not None/empty) is logged loud (carry-forward 2)."""
    if raw in _VALID_BLOOD_TYPES:
        return str(raw)
    if raw not in (None, ""):
        logger.warning("lab_blood_type_rejected", send_id=send_id, raw=str(raw))
    return None


def _decisions(raw_slots: Any) -> list[SlotDecision]:
    decisions: list[SlotDecision] = []
    for slot in raw_slots or []:
        if not isinstance(slot, dict):
            continue
        params = [
            _parameter(p) for p in slot.get("parameters", []) if isinstance(p, dict)
        ]
        conclusion_raw = slot.get("conclusion")
        recommendation_raw = slot.get("recommendation")
        decisions.append(
            SlotDecision(
                panel_item=str(slot.get("panel_item", "")),
                analysis_name=str(slot.get("analysis_name", "")),
                parameters=params,
                conclusion=str(conclusion_raw) if conclusion_raw else None,
                recommendation=(
                    str(recommendation_raw) if recommendation_raw else None
                ),
                has_finding=bool(slot.get("has_finding")),
                # default True when absent so non-pelvic slots are unaffected
                afc_present=(
                    bool(slot["afc_present"]) if "afc_present" in slot else True
                ),
            )
        )
    return decisions


async def _run_record(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    if ctx.on_stage is not None:
        ctx.on_stage("crosscheck")  # 🧾 ladder icon before the write (fix-2 §4.11A)
    inp = SlottingInput(
        file_id=str(args.get("file_id", "")),
        name_match=bool(args.get("name_match")),
        is_form=bool(args.get("is_form")),
        in_panel=bool(args.get("in_panel")),
        form_date=_parse_date(args.get("form_date")),
        decisions=_decisions(args.get("slots")),
        seen_description=str(args.get("seen_description", "")),
        is_ultrasound=(
            bool(args["is_ultrasound"]) if "is_ultrasound" in args else None
        ),
        unreadable=bool(args.get("unreadable", False)),
    )
    service = await ctx.container.get(LabIntakeService)
    out = await service.record(
        send_id=int(args["send_id"]),
        inp=inp,
        operator_id=ctx.telegram_id,
        file_kind=ctx.file_kind,
        dialog_id=ctx.signals.dialog_id,  # ф2 two-way link
        blood_type=_valid_blood_type(  # ф3 blood hook
            args.get("blood_type"), send_id=int(args["send_id"])
        ),
    )
    return _text(f"{out['verdict']}: {out['filled']}/{out['total']}")


async def _run_collected(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    service = await ctx.container.get(LabIntakeService)
    out = await service.mark_collected(
        int(args["send_id"]),
        operator_id=ctx.telegram_id,
        dialog_id=ctx.signals.dialog_id,  # ф2 two-way link
        composed_ru=str(args.get("composed_ru") or "").strip() or None,
        composed_uz=str(args.get("composed_uz") or "").strip() or None,
    )
    if out.get("ok"):
        return _text("collected")
    reason = str(out.get("reason", "unknown"))
    if reason == "composed_summary_required":
        # fix-1 F2-59: the refusal IS the one free in-turn retry — name exactly
        # what is missing so the model can fix the call itself.
        return _text(
            "not collected: composed_summary_required — every result is normal,"
            " so pass composed_ru and composed_uz (your live 1-2 sentence"
            " summary for the manager card) and call mark_collected again"
        )
    return _text(f"not collected: {reason}")


def register() -> None:
    if not any(t.name == "record_analysis" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="record_analysis",
                description=(
                    "Record your slotting decision for one analysis file. You decide "
                    "name-match / is-form / which panel slot; the code decides "
                    "freshness and duplicates and returns the per-file verdict + how "
                    "many of the panel are now collected."
                ),
                input_schema=_RECORD_SCHEMA,
                roles=frozenset(),
                run=_run_record,
                surfaces=frozenset({Surface.LAB_OPERATOR}),
            )
        )
    if not any(t.name == "mark_collected" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="mark_collected",
                description=(
                    "Approve the girl's panel as fully collected after you verified "
                    "every slot is closed by the right analysis. Call ONLY when all "
                    "slots are filled."
                ),
                input_schema=_COLLECTED_SCHEMA,
                roles=frozenset(),
                run=_run_collected,
                surfaces=frozenset({Surface.LAB_OPERATOR}),
            )
        )


register()
