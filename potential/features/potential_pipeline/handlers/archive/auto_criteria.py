"""Auto-criteria builder for the [🗑 В архив] preconfirm step (Phase S6.8).

Pure synchronous helper: takes a `Contact` + the current `card_mode` + the
optional doctor-reject reason pair, returns a list of `Suggestion` to surface
on the preconfirm step-0 keyboard.

Per `docs/potential/archive-flow.md` §"Критерии авто-подсказок":
  - Возраст вне 18-38 → `age_out_of_range`
  - Кесарево ≥ 2 → `cesarean_too_many`
  - Нет детей → `no_children`
  - Если карточка в REJECTED — добавляется готовый "Использовать причину
    врача" с reason_ru / reason_uz, скопированными из исходного
    `analysis_result(verdict=rejected)` payload (НЕ дублируем `final.reason`
    в обе стороны — pre-mortem HIGH#1).

NO PII in logs (Phase 0 logging contract): only `criteria_codes` may be
logged, never `age` / `cesarean_count` / `children_count` / raw reason text.

`_AUTO_CRITERIA_CODES` is the closed enumeration for set-membership checks
(test fixture lives here too).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Final

from libs.flows.preconfirm import Suggestion
from potential.features.potential_pipeline.templates.archive_flow import (
    ArchiveFlowTemplates,
)
from potential.models.enums import CardMode

if TYPE_CHECKING:
    from call_bot.models.contact import Contact


_AGE_MIN: Final[int] = 18
_AGE_MAX: Final[int] = 38
_CESAREAN_CAP: Final[int] = 2

_AUTO_CRITERIA_CODES: Final[frozenset[str]] = frozenset(
    {
        "age_out_of_range",
        "cesarean_too_many",
        "no_children",
        "doctor_reject_reused",
    }
)


def _check_age(contact: Contact) -> Suggestion | None:
    age = contact.age
    if age is None or _AGE_MIN <= age <= _AGE_MAX:
        return None
    return Suggestion(
        code="age_out_of_range",
        label=ArchiveFlowTemplates.label_age(age=age),
        reason_ru=ArchiveFlowTemplates.reason_age_ru(age=age),
        reason_uz=ArchiveFlowTemplates.reason_age_uz(age=age),
    )


def _check_cesarean(contact: Contact) -> Suggestion | None:
    count = contact.cesarean_count
    if count is None or count < _CESAREAN_CAP:
        return None
    return Suggestion(
        code="cesarean_too_many",
        label=ArchiveFlowTemplates.label_cesarean(count=count),
        reason_ru=ArchiveFlowTemplates.reason_cesarean_ru(count=count),
        reason_uz=ArchiveFlowTemplates.reason_cesarean_uz(count=count),
    )


def _check_no_children(contact: Contact) -> Suggestion | None:
    count = contact.children_count
    if count != 0:
        return None
    return Suggestion(
        code="no_children",
        label=ArchiveFlowTemplates.label_no_children(),
        reason_ru=ArchiveFlowTemplates.reason_no_children_ru(),
        reason_uz=ArchiveFlowTemplates.reason_no_children_uz(),
    )


# Strategy table (design-patterns finding M5): one ordered tuple per criterion.
# Adding a new criterion is one new entry + one pure `_check_*` function.
_RULES: Final[Sequence[tuple[str, Callable[[Contact], Suggestion | None]]]] = (
    ("age_out_of_range", _check_age),
    ("cesarean_too_many", _check_cesarean),
    ("no_children", _check_no_children),
)


def build_archive_suggestions(
    contact: Contact,
    lang: str,
    *,
    card_mode: CardMode,
    final_reason_ru: str | None,
    final_reason_uz: str | None,
) -> list[Suggestion]:
    """Collect all matching auto-criteria + optional doctor-reject reuse.

    `lang` is currently unused at the suggestion-builder level (templates pick
    via `_lang_var`), but kept in the signature so callers (and the
    `PreconfirmConfig.suggestion_builder` Callable contract) align with the
    libs/flows shape `Callable[[int, int, str], Awaitable[list[Suggestion]]]`.

    Doctor-reject reuse: ONLY appended when `card_mode == REJECTED`. The
    reason_ru/reason_uz pair is COPIED directly from the source event (NOT
    duplicated `final.reason` into both — pre-mortem HIGH#1) so the bilingual
    pair survives.
    """
    _ = lang  # placeholder to honor signature shape; templates use _lang_var
    suggestions: list[Suggestion] = [
        s for _code, predicate in _RULES if (s := predicate(contact)) is not None
    ]
    if (
        card_mode == CardMode.REJECTED
        and final_reason_ru is not None
        and final_reason_uz is not None
    ):
        suggestions.append(
            Suggestion(
                code="doctor_reject_reused",
                label=ArchiveFlowTemplates.label_doctor_reject_reused(),
                reason_ru=final_reason_ru,
                reason_uz=final_reason_uz,
            )
        )
    return suggestions
