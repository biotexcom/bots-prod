"""§14 drift-lock: compound flow entry handlers MUST set entry_thread_id.

DIF and Flight reschedule flows now use create_text_input_llm_router which
sets entry_thread_id in its _on_entry handler (libs/flows/text_input_llm.py).
This test verifies the flows include the library router.
"""

from __future__ import annotations

import re
from pathlib import Path

COMPOUND_FLOW_FILES = [
    Path(
        "apps/potential/features/potential_pipeline/handlers/track_d/dif_reschedule_flow.py"
    ),
    Path(
        "apps/potential/features/potential_pipeline/handlers/track_d/flight_reschedule_flow.py"
    ),
]

_USES_LIB_ROUTER = re.compile(r"create_text_input_llm_router\(")


class TestEntryThreadIdPresent:
    def test_compound_flows_use_text_input_llm_router(self) -> None:
        for path in COMPOUND_FLOW_FILES:
            source = path.read_text()
            assert _USES_LIB_ROUTER.search(source), (
                f"{path.name}: must use create_text_input_llm_router "
                f"(which sets entry_thread_id in _on_entry)"
            )
