"""5 narrow CallbackData classes per architecture §3.6."""

from __future__ import annotations

from enum import StrEnum

from aiogram.filters.callback_data import CallbackData

from potential.models.enums import (
    FilterCategory,
    PotFilterAction,
    PotSearchAction,
    SubFilterKind,
)

__all__ = [
    "AnalysesMenuAction",
    "AnalysesMenuSub",
    "CardAction",
    "FilterCategory",
    "FinalSub",
    "FinalSubAction",
    "FlowStep",
    "PeriodSub",
    "PeriodSubAction",
    "PotCard",
    "PotFilterMeta",
    "PotFilterPage",
    "PotFilterPick",
    "PotFlow",
    "PotListOpen",
    "PotListPage",
    "PotRefresh",
    "PotSearchAction",
    "PotSearchMeta",
    "PotSearchPage",
    "PotSubFilterPick",
    "ProgramChoice",
    "ProgramChoiceAction",
    "SubFilterKind",
    "TrackBSub",
    "TrackBSubAction",
    "TrackCSub",
    "TrackCSubAction",
    "TrackDSub",
    "TrackDSubAction",
]


class PotListPage(CallbackData, prefix="lp"):
    """List pagination + dead-end sentinels (spec §2.2 + PM-S11-3).

    page values (must stay in sync with `_DEAD_END_POPUP` in handlers/list.py
    and the keyboard wiring in render/list_view.py::build_list_keyboard):
      >0  : navigate to that page (1-based).
      0   : ⏮ pressed on first page → popup_already_first_page.
      -1  : ◀ pressed on first page → popup_no_prev_page.
      -2  : ▶ pressed on last page → popup_no_next_page.
      -3  : ⏭ pressed on last page → popup_already_last_page.
    """

    page: int


class PotListOpen(CallbackData, prefix="lo"):
    contact_id: int


class PotRefresh(CallbackData, prefix="r"):
    """Phase S11 — refresh button on the list view (spec §6).

    Re-fetches + re-renders the list preserving filter + page (subject to
    page-clamp by ListPageService.fetch_page). Single-character prefix
    saves callback-data budget per `.claude/rules/handlers.md` §11.
    """


class PotFilterPick(CallbackData, prefix="flt"):
    """Tap on a category button inside the filter menu.

    Phase S11: enum trimmed 10→5; worst-case packed length is now
    `flt:today_inbox` = 15 bytes (well under 64).
    """

    category: FilterCategory


class PotFilterMeta(CallbackData, prefix="flm"):
    """Meta actions on the filter menu — open / reset / back-to-list (S7).

    Disjoint prefix from `PotCard` (prefix `c`) so the filter-menu sibling
    router catches it without `card_router` interception. Worst-case packed
    length: `flm:back_to_list` = 16 bytes.
    """

    action: PotFilterAction


class PotSearchMeta(CallbackData, prefix="srm"):
    action: PotSearchAction


class PotFilterPage(CallbackData, prefix="fp"):
    """Pagination within the filter menu overlay (S22c §13).

    Same dead-end sentinel convention as PotListPage (page ≤ 0 → popup).
    Separate prefix so the filter_menu router renders the filter keyboard
    on pagination, not the list keyboard.
    """

    page: int


class PotSearchPage(CallbackData, prefix="sp"):
    """Pagination within search results (S22c §2).

    Same dead-end sentinel convention as PotListPage (page ≤ 0 → popup).
    Separate prefix so the search router renders the search keyboard
    on pagination, not the list keyboard.
    """

    page: int


class PotSubFilterPick(CallbackData, prefix="sf"):
    """Tap on a sub-filter button inside Level 1/2 (S22d §14).

    Worst-case packed length: `sf:treatment` = 12 bytes (under 64).
    """

    sub: SubFilterKind


class CardAction(StrEnum):
    PERIOD = "period"
    PERIOD_MENU = "period_menu"
    ANALYSES = "analyses"
    ANALYSES_MENU = "analyses_menu"
    OTHER = "other"
    FINAL = "final"
    FLIGHT = "flight"
    DIF = "dif"
    RETURN_TO_QUEUE = "return_to_queue"
    ARCHIVE = "archive"
    BACK_TO_LIST = "back_to_list"


class PotCard(CallbackData, prefix="c"):
    action: CardAction


class FlowStep(StrEnum):
    SAVE_LLM = "save_llm"
    EDIT_MANUAL = "edit_manual"
    SAVE_MANUAL = "save_manual"
    CANCEL = "cancel"


class PotFlow(CallbackData, prefix="f"):
    step: FlowStep


class PeriodSubAction(StrEnum):
    """Sub-card actions for Track A (Phase S4).

    Values persisted only in callback_data (no DB implication); safe to rename.
    """

    WAITING_BACK = "waiting_back"
    WAITING_RESCHEDULE = "waiting_reschedule"
    WAITING_CANCEL = "waiting_cancel"
    WAITING_START_COKE = "waiting_start_coke"
    COKE_BACK = "coke_back"
    COKE_FINISH = "coke_finish"
    COKE_STOP = "coke_stop"
    # Phase S14 §7.7 Rule 6: 5-button sub_coke layout.
    # COKE_RESCHEDULE = move current cycle's end-date forward (Phase 10.1
    # compound LLM+DatePicker flow). COKE_EXTEND = start a NEW coke cycle
    # (e.g. doctor prescribed a second pack), counter resets to 1/21 on the
    # next render (Phase 11.1 compound flow). Worst-case packed length:
    # `psub:coke_reschedule:9223372036854775807` = 4+1+15+1+19 = 40 bytes.
    COKE_RESCHEDULE = "coke_reschedule"
    COKE_EXTEND = "coke_extend"


class PeriodSub(CallbackData, prefix="psub"):
    """Click on a Track A sub-card button.

    Phase S6-0b: `contact_id` is encoded directly in the callback_data so that
    sub-card buttons reached after a SAVE flow that called `state.clear()` do
    not depend on FSM data. Field order is `action` first, `contact_id` last
    per the PM-1 stability convention (new fields appended).
    """

    action: PeriodSubAction
    contact_id: int


class TrackBSubAction(StrEnum):
    """Sub-card actions for Track B (Phase S5).

    Values persisted only in callback_data (no DB implication); safe to rename.
    Worst-case packed length: `trkb:treatment_prolong` = 22 bytes (well under
    the 64-byte Telegram limit).
    """

    # Sub-analyses-waiting card (after appointment, before submit):
    WAITING_ARRIVED = "waiting_arrived"  # [✅ Пришла]
    WAITING_RESCHEDULE = "waiting_reschedule"  # [📅 Перенести]
    WAITING_NO_SHOW = "waiting_no_show"  # [❌ Не пришла]
    WAITING_BACK = "waiting_back"  # [◀ Назад]

    # Sub-analyses-result card (submitted, awaiting verdict):
    VERDICT_OK = "verdict_ok"  # [✅ Подходит] — S14 relabeled from "Всё ок"
    VERDICT_TREATMENT = "verdict_treatment"  # [🤒 Лечение]
    VERDICT_REJECTED = "verdict_rejected"  # [❌ Не подошла] — S14 relabeled
    RESULT_RESCHEDULE = "result_reschedule"  # [📅 Перенести] — S14 Task 8.7
    RESULT_BACK = "result_back"  # [◀ Назад]

    # Sub-treatment card:
    TREATMENT_DONE = "treatment_done"  # [🟢 Готова] → calendar → CLOSED_SUCCESS
    TREATMENT_RETAKE = "treatment_retake"  # [🧪 Пересдача]
    TREATMENT_PROLONG = "treatment_prolong"  # [📅 Продлить]
    TREATMENT_RESCHEDULE = "treatment_reschedule"  # [📅 Перенести] — S14 Task 10.4
    TREATMENT_CANCEL = "treatment_cancel"  # [❌ Не лечилась]
    TREATMENT_BACK = "treatment_back"  # [◀ Назад]

    # Sub-donor-verdict card (sur+donor program, 1st verdict ok, awaiting 2nd):
    DONOR_OK = "donor_ok"  # [🟢 Готова] — S15c2 DatePicker
    DONOR_REJECTED = "donor_rejected"  # [🔴 Не подходит] — S15c2 LLM
    DONOR_RESCHEDULE = "donor_resc"  # [📅 Перенести] — S32
    DONOR_BACK = "donor_back"  # [◀ Назад]


class TrackBSub(CallbackData, prefix="trkb"):
    """Click on a Track B sub-card button.

    Phase S6-0b: `contact_id` is encoded directly in the callback_data so that
    sub-card buttons reached after a SAVE flow that called `state.clear()` do
    not depend on FSM data. Worst-case packed length:
    `trkb:treatment_prolong:9223372036854775807` = 4+1+17+1+19 = 42 bytes,
    well under the 64-byte Telegram limit. Field order is `action` first,
    `contact_id` last per the PM-1 stability convention.
    """

    action: TrackBSubAction
    contact_id: int


class FinalSubAction(StrEnum):
    """Sub-card actions for the Финал branch (Phase S6 Phase 6/7).

    Values persisted only in callback_data (no DB implication); safe to rename.
    Worst-case packed length: `fin:not_joined:9223372036854775807` = 35 bytes,
    well under the 64-byte Telegram limit.
    """

    JOINED = "joined"  # [✅ Попала в программу] (Phase 6)
    NOT_JOINED = "not_joined"  # [🏁❌ Не попала в программу] (Phase 7)
    BACK = "back"  # [◀ Назад]


class FinalSub(CallbackData, prefix="fin"):
    """Click on a Финал sub-card button.

    Phase S6-0b: `contact_id` is encoded directly in the callback_data so that
    sub-card buttons reached after a SAVE flow that called `state.clear()` do
    not depend on FSM data. Field order is `action` first, `contact_id` last
    per the PM-1 stability convention (new fields appended).
    """

    action: FinalSubAction
    contact_id: int


class TrackCSubAction(StrEnum):
    """Sub-card actions for Track C (Phase S6 Phase 4).

    Values persisted only in callback_data (no DB implication); safe to rename.
    Worst-case packed length: `trkc:other_reschedule:9223372036854775807` =
    4+1+16+1+19 = 41 bytes, well under the 64-byte Telegram limit.
    """

    OTHER_BACK = "other_back"  # [◀ Назад]
    OTHER_DONE = "other_done"  # [✅ Готово]
    OTHER_RESCHEDULE = "other_reschedule"  # [📅 Перенести]
    OTHER_CANCEL = "other_cancel"  # [❌ Отменить]


class TrackCSub(CallbackData, prefix="trkc"):
    """Click on a Track C ("Другое") sub-card button.

    Phase S6-0b: `contact_id` is encoded directly in the callback_data so that
    sub-card buttons reached after a SAVE flow that called `state.clear()` do
    not depend on FSM data. Field order is `action` first, `contact_id` last
    per the PM-1 stability convention (new fields appended).
    """

    action: TrackCSubAction
    contact_id: int


class TrackDSubAction(StrEnum):
    """Sub-card actions for Track D (Phase S16b)."""

    DIF_OK = "dif_ok"
    DIF_SKIP = "dif_skip"
    DIF_RESC = "dif_resc"
    DIF_BACK = "dif_back"
    FLY_OK = "fly_ok"
    FLY_SKIP = "fly_skip"
    FLY_RESC = "fly_resc"
    FLY_BACK = "fly_back"


class TrackDSub(CallbackData, prefix="trkd"):
    """Click on a Track D (DIF/Финал) sub-card button.

    Phase S16b: `contact_id` is encoded directly in the callback_data so that
    sub-card buttons reached after a SAVE flow that called `state.clear()` do
    not depend on FSM data. Worst-case packed length:
    `trkd:fly_skip:9223372036854775807` = 4+1+8+1+19 = 33 bytes,
    well under the 64-byte Telegram limit.
    """

    action: TrackDSubAction
    contact_id: int


class ProgramChoiceAction(StrEnum):
    """Phase S15b — program-choice screen actions.

    Values persisted only in callback_data — safe to rename. Worst-case packed
    length: `prog:surrogate_donor` = 4+1+15 = 20 bytes (under 64-byte limit).
    """

    SURROGATE = "surrogate"
    SURROGATE_DONOR = "surrogate_donor"
    OTHER = "other"
    BACK = "back"


class ProgramChoice(CallbackData, prefix="prog"):
    """Tap on a program-choice button.

    No `contact_id` — the active contact is sourced from
    `RedisPotentialSession.opened_contact_id` per `handlers.md` §35 (FSM is
    wiped by every compound flow's `state.clear()`; the session-backed field
    outlives those clears).
    """

    action: ProgramChoiceAction


class PeriodMenuAction(StrEnum):
    PERIOD = "period"
    COKE = "coke"
    BACK = "back"


class PeriodMenuSub(CallbackData, prefix="pms"):
    action: PeriodMenuAction


class AnalysesMenuAction(StrEnum):
    """S32: submenu 🧪🥼🤒 — 4 independent stage buttons + back."""

    ANALYSES = "analyses"
    DOCTOR_1ST = "doctor_1st"
    TREATMENT = "treatment"
    DOCTOR_2ND = "doctor_2nd"
    BACK = "back"


class AnalysesMenuSub(CallbackData, prefix="ams"):
    """S32: click on a submenu 🧪🥼🤒 button.

    Worst-case packed length: `ams:doctor_1st` = 14 bytes (under 64).
    """

    action: AnalysesMenuAction
