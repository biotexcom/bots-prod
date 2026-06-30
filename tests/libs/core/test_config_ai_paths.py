from libs.core.config import REPO_ROOT, get_settings


def test_repo_root_is_repository_root() -> None:
    assert (REPO_ROOT / "CLAUDE.md").is_file()
    assert (REPO_ROOT / "libs").is_dir()


def test_brain_paths_default_into_ai_tree() -> None:
    get_settings.cache_clear()
    s = get_settings()
    assert s.qa_project_path.endswith("ai/surfaces/qa-assistant")
    assert s.potential_normalizer_project_path.endswith(
        "ai/surfaces/potential-normalizer"
    )
    assert s.document_reader_project_path.endswith("ai/mcp/document-reader")
    assert s.lab_operator_project_path.endswith("ai/surfaces/lab-operator")
    assert s.ai_root == REPO_ROOT / "ai"
