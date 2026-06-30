from libs.core.config import get_settings
from libs.llm.engine.claude_process_manager import _read_brain


def test_normalizer_brain_assembles_from_ai_tree() -> None:
    get_settings.cache_clear()
    s = get_settings()
    assembled = _read_brain(s.potential_normalizer_project_path, ())
    assert assembled.lstrip().startswith("#")  # the brain's H1 role header
    assert "1-formatting" not in assembled  # content, not filenames
