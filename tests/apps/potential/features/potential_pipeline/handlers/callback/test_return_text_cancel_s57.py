"""S57 Bugfix 2: return on_text_cancel calls delete_cli_messages (drift lock)."""

from __future__ import annotations

import re
from pathlib import Path

_RETURN_FLOW = Path(
    "apps/potential/features/potential_pipeline/handlers/callback/return_flow.py"
)

_DELETE_CLI_RE = re.compile(
    r"await\s+delete_cli_messages\s*\(\s*cb\.bot\s*,\s*cb\.from_user\.id\s*,"
)
_IMPORT_RE = re.compile(
    r"from\s+apps\.potential\.flows\.text_input_cli\s+import\s+(?:\([\s\S]*?)?delete_cli_messages"
)


class TestReturnTextCancelDriftLock:
    def test_imports_delete_cli_messages(self) -> None:
        source = _RETURN_FLOW.read_text()
        assert _IMPORT_RE.search(source), (
            "return_flow.py must import delete_cli_messages "
            "from apps.potential.flows.text_input_cli"
        )

    def test_on_text_cancel_calls_delete_cli_messages(self) -> None:
        source = _RETURN_FLOW.read_text()
        fn_start = source.find("async def on_text_cancel(")
        assert fn_start != -1, "on_text_cancel not found in return_flow.py"
        fn_end = source.find("\n    return parent", fn_start)
        fn_body = source[fn_start:fn_end]
        assert _DELETE_CLI_RE.search(fn_body), (
            "on_text_cancel must call delete_cli_messages(cb.bot, cb.from_user.id, ...)"
        )

    def test_on_text_cancel_reads_cli_msg_ids_from_data(self) -> None:
        source = _RETURN_FLOW.read_text()
        fn_start = source.find("async def on_text_cancel(")
        fn_end = source.find("\n    return parent", fn_start)
        fn_body = source[fn_start:fn_end]
        assert 'data.get("cli_msg_ids"' in fn_body, (
            "on_text_cancel must read cli_msg_ids from FSM data"
        )
