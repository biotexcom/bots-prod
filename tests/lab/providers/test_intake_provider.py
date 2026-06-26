import importlib


def test_importing_intake_provider_registers_tools() -> None:
    from libs.mcp.registry import all_tools, clear_registry

    # Import the full module graph first (the provider's live imports wire the
    # tools), then clear + reload so registration re-runs against an empty
    # registry regardless of what other tests already imported.
    import lab.mcp_tools
    import lab.providers.intake  # noqa: F401 — live imports must wire the tools
    import libs.mcp.tools.read_file

    clear_registry()
    importlib.reload(libs.mcp.tools.read_file)
    importlib.reload(lab.mcp_tools)

    names = {t.name for t in all_tools()}
    assert {"read_file", "record_analysis", "mark_collected"} <= names
