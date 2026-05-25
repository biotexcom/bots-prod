"""Generic, bot-agnostic FSM flow constructors.

Each constructor returns an `aiogram.Router` that consumers include into
their feature router. Consumers supply a `*Config` dataclass whose
StatesGroup + entry_filter + text-getter functions specify the concrete
flow instance.

S4b: SAVE / CANCEL / day-select / PICK handlers are registered by the
CONSUMER via @inject (see .claude/rules/handlers.md §37). CLI normalization
via `libs/flows/text_input_cli.py`.
"""

from __future__ import annotations

from libs.flows.date_picker import (
    DatePickerConfig,
    build_calendar,
    build_date_context,
    create_date_picker_router,
)
from libs.flows.preconfirm import (
    PreconfirmConfig,
    SugCb,
    Suggestion,
    build_suggestion_context,
    create_preconfirm_router,
)
from libs.flows.text_input_llm import (
    AsyncScreenBuilder,
    FlowStepAction,
    FlowStepCb,
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)

__all__ = [
    "AsyncScreenBuilder",
    "DatePickerConfig",
    "FlowStepAction",
    "FlowStepCb",
    "PreconfirmConfig",
    "SaveContext",
    "SugCb",
    "Suggestion",
    "TextInputLLMConfig",
    "build_calendar",
    "build_date_context",
    "build_suggestion_context",
    "create_date_picker_router",
    "create_preconfirm_router",
    "create_text_input_llm_router",
]
