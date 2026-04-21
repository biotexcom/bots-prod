"""Generic, bot-agnostic FSM flow constructors.

Each constructor returns an `aiogram.Router` that consumers include into
their feature router. Consumers supply a `*Config` dataclass whose
StatesGroup + entry_filter + callback functions fully specify the
concrete flow instance. LLM calls are routed through an injected
LLMNormalizer so tests can swap in a stub.
"""

from __future__ import annotations

from libs.flows.text_input_llm import (
    FlowStepAction,
    FlowStepCb,
    SaveContext,
    TextInputLLMConfig,
    create_text_input_llm_router,
)

__all__ = [
    "FlowStepAction",
    "FlowStepCb",
    "SaveContext",
    "TextInputLLMConfig",
    "create_text_input_llm_router",
]
