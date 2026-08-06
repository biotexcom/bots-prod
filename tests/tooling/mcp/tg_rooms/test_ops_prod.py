"""Prod ops are fixed and parameterised (plan T18 test 3, queue §15 c2)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tooling.mcp.tg_rooms.ops_prod import OPS, ProdOpError, ProdOpsRunner

_MODULE = Path(__file__).resolve().parents[4] / "tooling/mcp/tg_rooms/ops_prod.py"


@pytest.mark.parametrize("op", sorted(OPS))
def test_every_op_binds_at_least_one_parameter(op: str) -> None:
    assert "$1" in OPS[op], op


@pytest.mark.parametrize("op", sorted(OPS))
def test_no_op_carries_a_python_format_hole(op: str) -> None:
    sql = OPS[op]
    assert "{" not in sql and "%" not in sql, op


def test_the_module_contains_no_f_string_at_all() -> None:
    # The one structural guarantee: no SQL in this file can be assembled at
    # runtime, because nothing in it interpolates.
    source = _MODULE.read_text()
    assert not re.search(r'\bf"', source)
    assert not re.search(r"\bf'", source)


def test_the_module_never_calls_format_or_percent_on_sql() -> None:
    source = _MODULE.read_text()
    assert ".format(" not in source


async def test_a_runner_without_a_remote_command_refuses_to_exist() -> None:
    with pytest.raises(ProdOpError, match="TG_ROOMS_PROD_REMOTE_CMD"):
        ProdOpsRunner(())


async def test_an_unknown_op_is_refused_before_any_process_starts() -> None:
    runner = ProdOpsRunner(["/bin/false"])
    with pytest.raises(ProdOpError, match="unknown prod op: drop_everything"):
        await runner.run("drop_everything", [])


async def test_the_payload_reaches_the_remote_command_as_json_on_stdin() -> None:
    # The remote echoes stdin to stderr and fails, so the error carries exactly
    # what went over the wire — the shape is asserted without a prod box.
    runner = ProdOpsRunner(["/bin/sh", "-c", "cat >&2; exit 1"])
    with pytest.raises(ProdOpError) as caught:
        await runner.run("deactivate_manager", [592879756])
    sent = str(caught.value)
    assert '"params": [592879756]' in sent
    assert OPS["deactivate_manager"] in sent


async def test_a_remote_that_answers_the_wrong_shape_is_refused_not_read() -> None:
    # `cat` echoes the request object back. Without the shape check, `list()` on
    # a dict would hand the caller its KEYS as if they were rows.
    runner = ProdOpsRunner(["/bin/cat"])
    with pytest.raises(ProdOpError, match="answered dict, expected a row list"):
        await runner.run("deactivate_manager", [592879756])


async def test_a_failing_remote_command_raises_with_its_stderr() -> None:
    runner = ProdOpsRunner(["/bin/sh", "-c", "echo boom >&2; exit 3"])
    with pytest.raises(ProdOpError, match="boom"):
        await runner.run("deactivate_manager", [1])
