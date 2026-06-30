import importlib


def test_importing_intake_provider_registers_tools() -> None:
    # Import the full module graph first (the provider's live imports wire the
    # tools), then clear + reload so registration re-runs against an empty
    # registry regardless of what other tests already imported.
    import apps.lab.mcp_tools
    import apps.lab.providers.intake
    import libs.llm.mcp.tools.read_file
    from libs.llm.mcp.registry import all_tools, clear_registry

    clear_registry()
    importlib.reload(libs.llm.mcp.tools.read_file)
    importlib.reload(apps.lab.mcp_tools)

    names = {t.name for t in all_tools()}
    assert {"read_file", "record_analysis", "mark_collected"} <= names
