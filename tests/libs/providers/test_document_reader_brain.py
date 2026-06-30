from libs.core.config import get_settings
from libs.llm.engine.claude_process_manager import _read_brain


def test_document_reader_brain_assembles_from_ai_tree() -> None:
    get_settings.cache_clear()
    s = get_settings()
    assert _read_brain(s.document_reader_project_path, ()).lstrip().startswith("#")
