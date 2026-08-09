"""The MCP foundation: a tiny registry of role-gated assistant tools.

Frozen after MCP1 (umbrella design): later phases ADD a tool file that calls
`register_tool` at import — zero edits here. This module imports ONLY aiogram,
dishka, and libs.models — NEVER a feature project (monorepo boundary; drift-locked
in tests/libs/llm/mcp/test_no_project_import.py)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    NewType,
    NotRequired,
    Protocol,
    TypedDict,
)

if TYPE_CHECKING:
    from aiogram import Bot
    from dishka import AsyncContainer

    from libs.llm.capture.recorder import DialogHandle
    from libs.models.enums import ManagerRole, Surface


class ToolResult(TypedDict):
    """The MCP content dict a tool returns. `content` is the SDK text-block list;
    `is_error` is omitted on success, True when the tool reports a failure."""

    content: list[dict[str, Any]]
    is_error: NotRequired[bool]


# The closed set of progress stages a TOOL may report through
# `ToolContext.on_stage`. The lab surface no longer paints a per-file ladder (f8c
# row 24 — the outcome is a single posted reply, not an edited ticker), so it
# passes `on_stage=None`; the seam is kept for any future consumer that wants
# in-tool progress signals.
type ToolLadderStage = Literal["reading", "crosscheck"]

# Phantom int domains for the B1 citation seam (post-work type review): a
# Telegram message id and a Telegram user id are BOTH bare ints — `speakers`
# maps one to the other, and nothing but these brands stops a swapped
# construction (`{user: message}`) from type-checking. Zero runtime cost.
MessageId = NewType("MessageId", int)
TelegramUserId = NewType("TelegramUserId", int)


@dataclass(slots=True)
class ToolSignals:
    """Mutable side-channel carrying CODE-set delivery-truth signals from a tool
    back to its handler: the in-process SDK MCP server runs a tool in the SAME
    event loop as the calling handler, so a tool that already delivered a
    user-visible message records its id here; the handler then suppresses a
    duplicate text reply. None = nothing delivered → the handler replies as usual."""

    delivered_message_id: int | None = None
    # T41: every file_id `read_file` has already looked at THIS turn. The second
    # look is ONE fresh vision call per file — a second read of the same bytes
    # returns the same answer and costs another paid call, so the tool refuses
    # it. Per-turn by construction: ToolContext builds a fresh ToolSignals.
    read_file_ids: set[str] = field(default_factory=set)
    # №12 (1d): passport photo ids returned by search_identity THIS turn — the
    # engine persists them into the dialog's FSM whitelist; a [[PHOTO:]] marker
    # may reference ONLY whitelisted ids (a hallucinated id is never posted).
    photo_file_ids: list[str] = field(default_factory=list)
    # fix-4 §4.1: code-set truth for the EVENT-LESS general deliver (C26 —
    # a girl-less message has no DB home). Set by _run_deliver_to_topic
    # strictly AFTER a successful Telegram dispatch — as model-proof as a
    # DB row. Per-confirm: ToolContext builds a fresh ToolSignals, so no
    # stale flag can leak across turns.
    deliver_committed: bool = False
    # ф2 capture: the id of the brain dialog this turn belongs to — event
    # writers embed it as an additive payload key (two-way link, D6). Plain
    # int so this module needs no runtime capture import (import contract).
    dialog_id: int | None = None
    # The live capture handle for the MCP _handler's tool_call/tool_result
    # turns. TYPE_CHECKING-typed: no runtime libs.llm.capture import here.
    capture: DialogHandle | None = None
    # ф5 §4.8: code-set truth for the doctor's verdict (the `deliver_committed`
    # pattern). `record_response` sets these strictly AFTER the candidate event
    # was written — the ✅ seatbelt reads `verdict_committed`, and the commit
    # chain reads the kind/components to paint tails, glyphs and captions.
    verdict_committed: bool = False
    verdict_kind: str | None = None
    verdict_has_treatment: bool = False
    verdict_has_analyses: bool = False
    # f7 §4.6: code-set truth for a NON-verdict decision (repeat-entry /
    # program-switch) — `record_decision` sets these strictly AFTER the
    # candidate event was written; the press flow reads them as outcome_ok
    # and stamps `decision_event_id` on the proposal fate row.
    decision_committed: bool = False
    decision_event_id: int | None = None
    # f9 §4.6: which decision was just recorded and how it ruled — the commit
    # cascade repaints ❓→🟢/🔴 from THESE, never from the brain's words, and
    # `question_event_id` names the question the ruling closed (code-resolved).
    decision_kind: str | None = None
    decision_answer: str | None = None
    question_event_id: int | None = None


class StagingStore(Protocol):
    """Where a tool parks a VALIDATED but uncommitted action until the ✅ press
    executes it (fix-3 §4.6).

    A surface that supplies one lets its write tools run their whole validation
    ladder on the compose turn and stage the action instead of refusing — so a
    seatbelt fires BEFORE the manager sees a confirm, and the press itself needs
    no model turn. A surface that supplies None keeps the hard «not confirmed»
    refusal: staging is opt-in per tool AND per surface."""

    async def append(self, tool: str, args: dict[str, Any]) -> None:
        """Park one `{tool, args}` action for the coming press."""
        ...

    def staged_args(self, tool: str) -> dict[str, Any] | None:
        """THIS turn's latest staged args for `tool`, or None. A seatbelt that
        must see what the SAME compose turn already parked reads them here —
        the concrete store stays in the consuming app (layering intact)."""
        ...


@dataclass(frozen=True, slots=True)
class ToolContext:
    """Per-request identity handed to a tool at call time. Carries everything a
    tool needs without the tool importing aiogram/dishka itself.

    `signals` is a mutable side-channel (frozen forbids reassigning the field, not
    mutating the referenced object) — a tool records a delivered message id there
    so the handler can suppress a duplicate reply (§11.2). Always present (a fresh
    `ToolSignals()` by default), so a tool/handler never branches on `None`."""

    telegram_id: int
    bot: Bot
    container: AsyncContainer
    # None = a surface-authenticated caller with NO managers row (a whitelisted
    # lab operator, 1c §4.9/C3) — role-gated tools stay invisible to it. The QA
    # path always passes a real role.
    role: ManagerRole | None = None
    signals: ToolSignals = field(default_factory=ToolSignals)
    # Second gate axis (design §5): which BRAIN is running. None = the QA path
    # (role-gated). A conduit surface sets it; the gate then checks `surfaces`.
    surface: Surface | None = None
    # The CODE-supplied file kind ("video"/"photo"/"document") set by the conduit
    # orchestrator at the seam — deterministic, never a model arg. The lab video
    # УЗИ gate (slotting.py) keys on it; other surfaces leave it None.
    file_kind: str | None = None
    # The CODE-supplied Telegram file_id set by the conduit orchestrator at the
    # seam — deterministic, never a model arg. `read_file` resolves the FileRef
    # (the files-row lookup, 1a §4.1/D1) by it; other surfaces leave it None.
    file_id: str | None = None
    # f7 Clarify 4: the inbox reply's native-quote anchor — CODE-supplied
    # from the manager's FSM stash, never a model arg (the file_id contract).
    reply_to_message_id: int | None = None
    # The CODE-supplied id of the girl whose card the dialog runs on — set by
    # the producer dialog at the seam, deterministic, NEVER a model arg (same
    # contract as file_id above; live-acceptance finding #1: a brain-guessed id
    # FK-crashed on 0 and could dispatch ANOTHER girl). Producer write tools
    # key on it; other surfaces leave it None.
    contact_id: int | None = None
    # The CODE-supplied doctor-case id (ф5) — set by the doctor dialog at the
    # seam, same never-a-model-arg contract as contact_id above.
    # `record_response` refuses loudly when it is None (the seam lost the case).
    case_id: int | None = None
    # The CODE-supplied lab send id — set by the lab topic runner at the seam,
    # same never-a-model-arg contract as case_id above. The lab's place/discard
    # tools refuse loudly when it is None (the seam lost the send).
    lab_send_id: int | None = None
    # The CODE-supplied topic coordinates of the dialog — set by the lab topic
    # runner; `discard_file` deletes messages HERE (and their mirror twins),
    # never at model-named coordinates.
    chat_id: int | None = None
    thread_id: int | None = None
    # f9 §4.6-2: the observer-proposal row id whose ✅ is running — CODE-supplied
    # by the press handler, same never-a-model-arg contract. It becomes the
    # ruling's `group_key`, so a press retry dedups instead of double-writing.
    proposal_id: int | None = None
    # №16a seatbelt: True ONLY on the ✅ (CONFIRMED) turn — the adapter sets it
    # there and nowhere else, so a write tool called mid-dialog (before the
    # manager confirmed) refuses in CODE, not just in the brain's text rules.
    confirmed: bool = False
    # ф5а B1: message_id → the sender's telegram id, CODE-supplied from the
    # dialog's accumulated `speaker_map` at ToolContext build time (same
    # never-a-model-arg contract as contact_id/case_id above). `record_response`
    # resolves the CITED author's verdict right through this — the model may cite
    # a #id, but who that #id BELONGS TO is code's word, never the model's.
    speakers: Mapping[MessageId, TelegramUserId] | None = None
    # Optional CODE-supplied progress seam (fix-2 §4.11A): a tool reports its
    # stage so the conduit orchestrator can paint the per-file reply ladder. None
    # (every non-conduit caller) = no-op. The stage set is a closed `Literal` (a
    # stdlib type, NOT a project import — the monorepo boundary holds): a typo is a
    # type error at the producer, never a silently-dropped ladder tick.
    on_stage: Callable[[ToolLadderStage], None] | None = None
    # fix-3 §4.6: the compose-turn parking spot for validated write actions.
    # None (every surface but the producer dialog) = no staging, so an
    # unconfirmed write tool keeps refusing exactly as before.
    staging: StagingStore | None = None


type ToolRun = Callable[[dict[str, Any], ToolContext], Awaitable[ToolResult]]


@dataclass(frozen=True, slots=True)
class AssistantTool:
    """A thin tool wrapper (umbrella design): name + description + JSON input
    schema + the roles that may see/run it + the handler. `run` returns a
    `ToolResult`."""

    name: str
    description: str
    input_schema: dict[str, Any]
    roles: frozenset[ManagerRole]
    run: ToolRun
    # Surface gate (design §5): empty = NOT surface-gated (role-gated QA tools).
    # A conduit tool lists the CALLER surfaces that may see it.
    surfaces: frozenset[Surface] = frozenset()


_REGISTRY: dict[str, AssistantTool] = {}


def register_tool(tool: AssistantTool) -> None:
    if tool.name in _REGISTRY:
        raise ValueError(f"tool {tool.name!r} already registered")
    if not tool.roles and not tool.surfaces:
        # A tool gated to neither a role NOR a surface is invisible to every
        # context (the two-axis gate in server.py checks one set or the other),
        # i.e. a dead registration. Fail at the one boundary every tool passes.
        raise ValueError(
            f"tool {tool.name!r} is gated to nobody (no roles, no surfaces)"
        )
    _REGISTRY[tool.name] = tool


def all_tools() -> tuple[AssistantTool, ...]:
    """Immutable snapshot of registered tools (registration order)."""
    return tuple(_REGISTRY.values())


def clear_registry() -> None:
    """Test-only: reset the module-level registry between tests."""
    _REGISTRY.clear()
