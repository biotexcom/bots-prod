"""Registry zones + coverage config (drift-locked in
tests/tooling/dry/test_registry_drift.py).

``COUNTED_TOP_LEVEL`` are the import-graph roots; every other top-level Python
home must appear in ``EXCLUDED_TOP_LEVEL`` (with its reason) or
``EXCLUDED_ROOT_MODULES`` — drift-lock 4 reds on any unregistered newcomer.
``MISSING_CARD_ALLOWLIST`` is the lock-2 shrink-only baseline: public libs
modules that predate the card catalog; it only ever loses entries.
"""

from pathlib import Path

COUNTED_TOP_LEVEL: frozenset[str] = frozenset({"apps", "libs"})

# name → reason — lock 4 coverage input (every top-level dir must be here).
EXCLUDED_TOP_LEVEL: dict[str, str] = {
    "tests": "not product code",
    "webapp": "JS, no Python import graph",
    "ai": "prompt/brain corpus",
    "db": (
        "migration runner — importable Python, consumed only by the composition "
        "root: main.py `from db.migrate import run_migrations`"
    ),
    "deployment": "no importable product code",
    "docs": "no importable product code",
    "scripts": "no importable product code",
    "others": "gitignored scratch",
    "optimizer": "LAB-only SELFOPT engine",
    "tooling": "the mechanism itself",
}

# Composition roots — reuse counts would be noise.
EXCLUDED_ROOT_MODULES: frozenset[str] = frozenset({"main", "scheduled_jobs"})

# Dev-only redis hooks — not a public reuse surface (decision #9).
PUBLIC_LIBS_EXCLUDED_DIRS: frozenset[str] = frozenset({"libs/dev"})

# Lock-2 shrink-only baseline — seeded at T9 (generated, not hand-typed);
# T11 shrinks it by the pilot card. Entries only ever LEAVE this set.
MISSING_CARD_ALLOWLIST: frozenset[str] = frozenset(
    {
        "libs.ad_intake.channel",
        "libs.ad_intake.models",
        "libs.ad_intake.pool_flags",
        "libs.ad_intake.protocols",
        "libs.ad_intake.repo",
        "libs.ad_intake.round_robin",
        "libs.ad_intake.service",
        "libs.api.routes.health",
        "libs.api.routes.telegram",
        "libs.core.ad_sources",
        "libs.core.config",
        "libs.core.constants",
        "libs.core.date_format",
        "libs.core.discovery",
        "libs.core.errors",
        "libs.core.i18n",
        "libs.core.logging_config",
        "libs.core.mrz",
        "libs.core.passport_dates",
        "libs.core.phone",
        "libs.core.timezone",
        "libs.files.capture",
        "libs.files.model",
        "libs.files.reconcile",
        "libs.files.repo",
        "libs.flows.brain_dialog",
        "libs.flows.date_picker",
        "libs.flows.dialog_collapse",
        "libs.flows.preconfirm",
        "libs.flows.text_input_llm",
        "libs.flows.text_step",
        "libs.llm.engine.claude_pool",
        "libs.llm.engine.claude_process_manager",
        "libs.llm.engine.claude_runner",
        "libs.llm.engine.document_reader",
        "libs.llm.engine.normalizer_surface",
        "libs.llm.engine.redis_session_store",
        "libs.llm.gemini.client",
        "libs.llm.gemini.config",
        "libs.llm.gemini.cost",
        "libs.llm.mcp.registry",
        "libs.llm.mcp.server",
        "libs.llm.mcp.tools.read_file",
        "libs.llm.usage",
        "libs.middleware.dialog.content_filter",
        "libs.middleware.dispatcher.behaviour_log",
        "libs.middleware.dispatcher.error_handler",
        "libs.middleware.dispatcher.lang",
        "libs.middleware.dispatcher.logging_context",
        "libs.middleware.dispatcher.throttle",
        "libs.middleware.feature.manager_access",
        "libs.middleware.feature.topic_group_guard",
        "libs.models.age",
        "libs.models.contact",
        "libs.models.contact_phone",
        "libs.models.enums",
        "libs.models.manager",
        "libs.models.qa_surface",
        "libs.models.report_file",
        "libs.providers.ad_intake",
        "libs.providers.classifier",
        "libs.providers.claude_pools",
        "libs.providers.files",
        "libs.providers.infra",
        "libs.providers.llm_usage",
        "libs.providers.storage",
        "libs.providers.unseen",
        "libs.providers.vision",
        "libs.reporting.builder",
        "libs.reporting.report_window",
        "libs.reporting.workbook",
        "libs.repositories.protocols",
        "libs.repositories.unseen_lab_messages",
        "libs.scheduler.scheduler",
        "libs.storage.blob",
        "libs.storage.gcs",
        "libs.telegram.autodelete",
        "libs.telegram.bot_info",
        "libs.telegram.calendar",
        "libs.telegram.colored_button",
        "libs.telegram.delete_messages",
        "libs.telegram.edit_message",
        "libs.telegram.filters",
        "libs.telegram.llm_message",
        "libs.telegram.manager_lookup",
        "libs.telegram.markdown_html",
        "libs.telegram.message_tracker",
        "libs.telegram.schedule_delete",
        "libs.telegram.service_messages",
        "libs.telegram.telegram_error_handler",
        "libs.templates.anketa_block",
        "libs.templates.bot_description",
        "libs.templates.channel_icons",
        "libs.templates.claude_banners",
        "libs.templates.content_filter",
        "libs.templates.flows",
        "libs.templates.main_keyboard",
        "libs.templates.manager_access",
        "libs.templates.observer",
        "libs.templates.phone_block",
        "libs.templates.report",
        "libs.templates.report_picker",
        "libs.templates.topic_group",
        "libs.templates.waiting_phrases",
        "libs.topics.topic_service",
        "libs.vision.classifier",
        "libs.vision.claude_reader",
        "libs.vision.errors",
        "libs.vision.escalation",
        "libs.vision.frames",
        "libs.vision.transcribe",
        "libs.vision.gemini_reader",
        "libs.vision.reader",
        "libs.vision.route",
    }
)


def _module_files(base: Path) -> list[Path]:
    return [
        p
        for p in sorted(base.rglob("*.py"))
        if "__pycache__" not in p.parts
        and p.name != "__init__.py"
        and not p.name.startswith("_")
    ]


def _dotted(root: Path, path: Path) -> str:
    return path.relative_to(root).with_suffix("").as_posix().replace("/", ".")


def zone_modules(root: Path) -> tuple[str, ...]:
    """Counted-zone modules: every libs/ module + every apps/*/common module."""
    modules = [_dotted(root, p) for p in _module_files(root / "libs")]
    for common in sorted((root / "apps").glob("*/common")):
        modules.extend(_dotted(root, p) for p in _module_files(common))
    return tuple(modules)


def public_libs_modules(root: Path) -> tuple[str, ...]:
    """The libs zone minus dev-only dirs — lock 2's card-coverage universe."""
    excluded = tuple(
        prefix.replace("/", ".") + "." for prefix in PUBLIC_LIBS_EXCLUDED_DIRS
    )
    return tuple(
        m
        for m in zone_modules(root)
        if m.startswith("libs.") and not m.startswith(excluded)
    )
