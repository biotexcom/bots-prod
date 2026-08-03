import importlib


def test_importing_intake_provider_registers_only_the_read_tool() -> None:
    # lab-one §4.13: the lab's write tools (`record_analysis`,
    # `mark_collected`) are RETIRED — intake routes in code and the one
    # conversational operator answers in words, with nothing to write. Only the
    # dialog's `read_file` still registers.
    import apps.lab.providers.intake  # noqa: F401 — the graph under test
    import libs.llm.mcp.tools.read_file
    from libs.llm.mcp.registry import all_tools, clear_registry

    clear_registry()
    importlib.reload(libs.llm.mcp.tools.read_file)

    names = {t.name for t in all_tools()}
    assert "read_file" in names
    assert not {"record_analysis", "mark_collected"} & names
