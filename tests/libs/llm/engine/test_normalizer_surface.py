import asyncio

import pytest

from libs.llm.engine.claude_pool import ClaudePool
from libs.llm.engine.normalizer_surface import (
    build_document_reader_config,
    surface_config,
)
from libs.models.enums import Surface


def test_document_reader_config_shape() -> None:
    lab = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/srv/document-reader", lab_pool=lab)
    assert cfg.surface is Surface.DOCUMENT_READER
    assert cfg.brain_dir == "/srv/document-reader"
    assert cfg.pool is lab
    assert cfg.memory is False  # one-shot, no session store
    assert cfg.output_language is None  # facts only; language is irrelevant
    assert cfg.tools == "default"  # SDK built-in vision (file read)


def test_registry_resolves_registered_surface() -> None:
    lab = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/d", lab_pool=lab)
    from libs.llm.engine import normalizer_surface as ns

    ns.SURFACES.clear()
    ns.register_surface(cfg)
    assert surface_config(Surface.DOCUMENT_READER) is cfg


def test_unregistered_surface_raises() -> None:
    from libs.llm.engine import normalizer_surface as ns

    ns.SURFACES.clear()
    with pytest.raises(KeyError):
        surface_config(Surface.LAB_OPERATOR)


def test_document_reader_config_uses_sonnet() -> None:
    from libs.llm.engine.claude_process_manager import MODEL_SONNET

    pool = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/x", lab_pool=pool)
    # fix-2b §4.1: the Claude VISION manager runs Sonnet 5 (frontier vision).
    assert cfg.model == MODEL_SONNET
    assert cfg.surface is Surface.DOCUMENT_READER
    assert cfg.memory is False


def test_lab_operator_config() -> None:
    from libs.llm.engine.claude_pool import LabOperatorPool
    from libs.llm.engine.normalizer_surface import build_lab_operator_config

    cfg = build_lab_operator_config(
        brain_dir="/x",
        operator_pool=LabOperatorPool("lab_operator", asyncio.Semaphore(2)),
    )
    assert cfg.surface is Surface.LAB_OPERATOR
    assert cfg.output_language == "uz"
    assert cfg.tools == ""  # no SDK built-ins; MCP tools only
    assert cfg.memory is False  # context rebuilt from the DB snapshot each call
    from libs.llm.engine.claude_process_manager import MODEL_SONNET

    assert cfg.model == MODEL_SONNET  # fix-2b §4.1 (owner 2026-07-07)


def test_document_reader_config_denies_write_tools() -> None:
    lab = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/srv/dr", lab_pool=lab)
    assert cfg.disallowed_tools == ("Edit", "Write", "Bash", "NotebookEdit")  # Read OK
    assert cfg.common == ()


def test_lab_operator_config_folds_messaging_and_denies_read() -> None:
    from libs.llm.engine.claude_pool import LabOperatorPool
    from libs.llm.engine.normalizer_surface import build_lab_operator_config

    cfg = build_lab_operator_config(
        brain_dir="/x",
        operator_pool=LabOperatorPool("lab_operator", asyncio.Semaphore(2)),
        common_paths=(
            "/ai/common/rules/messaging.md",
            "/ai/common/rules/conductor.md",
        ),
    )
    assert cfg.common == (
        "/ai/common/rules/messaging.md",
        "/ai/common/rules/conductor.md",
    )
    assert "Read" in cfg.disallowed_tools


def test_build_normalizer_config_shape_manager() -> None:
    from libs.llm.engine.claude_process_manager import DENY_ALL_FS, MODEL_SONNET
    from libs.llm.engine.normalizer_surface import build_normalizer_config

    pool = ClaudePool("default", asyncio.Semaphore(2))
    cfg = build_normalizer_config(
        surface=Surface.MANAGER_ANALYSES, brain_dir="/srv/norm", claude_pool=pool
    )
    assert cfg.surface is Surface.MANAGER_ANALYSES
    assert cfg.brain_dir == "/srv/norm"
    assert cfg.pool is pool
    assert cfg.memory is True
    assert cfg.memory_namespace == "norm"
    assert cfg.model == MODEL_SONNET
    assert cfg.tools == ""
    assert cfg.output_language is None
    assert cfg.disallowed_tools == DENY_ALL_FS


def test_build_normalizer_config_treatment_shares_norm_namespace() -> None:
    from libs.llm.engine.normalizer_surface import build_normalizer_config

    pool = ClaudePool("default", asyncio.Semaphore(2))
    cfg = build_normalizer_config(
        surface=Surface.TREATMENT, brain_dir="/srv/norm", claude_pool=pool
    )
    assert cfg.surface is Surface.TREATMENT
    assert cfg.memory_namespace == "norm"  # one memory per manager-person


def test_existing_configs_default_memory_namespace_to_none() -> None:
    lab = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/d", lab_pool=lab)
    assert cfg.memory_namespace is None  # memory-less surfaces keep the default
