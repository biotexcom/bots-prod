import asyncio

import pytest

from libs.llm.engine.claude_pool import DEFAULT_POOL, ClaudePool
from libs.llm.engine.normalizer_surface import (
    build_document_reader_config,
    build_normalizer_config,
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


def test_document_reader_config_uses_opus() -> None:
    from libs.llm.engine.claude_process_manager import MODEL_OPUS

    pool = ClaudePool("lab", asyncio.Semaphore(2))
    cfg = build_document_reader_config(brain_dir="/x", lab_pool=pool)
    # owner 2026-07-27: Opus 5 everywhere (vision incl.).
    assert cfg.model == MODEL_OPUS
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
    from libs.llm.engine.claude_process_manager import MODEL_OPUS

    assert cfg.model == MODEL_OPUS  # owner 2026-07-27: Opus 5 everywhere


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
    from libs.llm.engine.claude_process_manager import DENY_ALL_FS, MODEL_OPUS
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
    assert cfg.model == MODEL_OPUS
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


def test_the_analyses_surface_gets_room_and_refuses_the_bare_retry() -> None:
    # vision-speed §4.10: a rich compose turn is ~8 assistant turns (read_file +
    # search_identity + record_identity_answer + link + program + send + reply),
    # and a TRUE resume failure must drop the dead session rather than re-ask a
    # brain that no longer remembers the dialog.
    cfg = build_normalizer_config(
        surface=Surface.MANAGER_ANALYSES, brain_dir="/b", claude_pool=DEFAULT_POOL
    )
    assert cfg.max_turns == 10
    assert cfg.resume_fallback == "fail_and_clear"


def test_the_treatment_surface_keeps_the_defaults() -> None:
    cfg = build_normalizer_config(
        surface=Surface.TREATMENT, brain_dir="/b", claude_pool=DEFAULT_POOL
    )
    assert cfg.max_turns == 3
    assert cfg.resume_fallback == "retry_bare"
