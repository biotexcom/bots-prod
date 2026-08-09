"""Root test configuration and shared fixtures for call-bot.

Provides:
- .env.test loading
- Stamina retry disabling
- Database cleanup fixture (asyncpg Pool)
- Test data creation helpers
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Worktree truth guard (fix-6 Post-work, 2026-07-28). The venv's editable
# install (`_editable_impl_call_bot.pth`) puts the MAIN checkout on sys.path,
# so pytest inside a worktree silently imports PRODUCTION code from the OTHER
# tree — proven live: a syntax-broken worktree file still ran green. Prepend
# THIS tree's root so tests always test the tree they live in; guard:
# tests/test_import_tree_integrity.py.
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if sys.path[0] != _REPO_ROOT:
    sys.path.insert(0, _REPO_ROOT)

# Load .env.test BEFORE any call_bot imports (sets ENV=test)
_env_test_path = Path(__file__).parent.parent / ".env.test"
if _env_test_path.exists():
    load_dotenv(_env_test_path, override=True)

# Keep the repo root pristine — send Hypothesis's ENTIRE home dir (example/replay
# DB + the unicode_data/constants caches, which `settings.database` does NOT
# cover) under the already-ignored `others/` parking lot, so no `.hypothesis/`
# ever reappears at the repo root. Anchored to the repo root → CWD-independent.
# HYPOTHESIS_STORAGE_DIRECTORY must be set BEFORE `import hypothesis`.
_HYP_DIR = str(Path(__file__).parent.parent / "others" / ".hypothesis")
os.environ.setdefault("HYPOTHESIS_STORAGE_DIRECTORY", _HYP_DIR)

from hypothesis import settings as _hyp_settings  # noqa: E402
from hypothesis.database import DirectoryBasedExampleDatabase  # noqa: E402

_hyp_settings.register_profile(
    "default", database=DirectoryBasedExampleDatabase(_HYP_DIR)
)
_hyp_settings.load_profile("default")

from collections.abc import AsyncIterator, Iterator  # noqa: E402

import asyncpg  # noqa: E402
import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
import stamina  # noqa: E402

from apps.call_bot.models.contact import Contact  # noqa: E402
from libs.core.config import Settings, get_settings  # noqa: E402
from libs.models.manager import Manager  # noqa: E402
from libs.providers.infra import _init_connection  # noqa: E402

# =============================================================================
# BASE FIXTURES
# =============================================================================


@pytest.fixture(autouse=True)
def _disable_retries() -> None:
    """Disable stamina retries in all tests."""
    stamina.set_testing(True)


@pytest.fixture(autouse=True)
def _reset_lang() -> Iterator[None]:
    """Reset language ContextVar to 'ru' before each test."""
    from libs.core.i18n import _lang_var

    token = _lang_var.set("ru")
    yield
    _lang_var.reset(token)


# Every tool reaches the process-global `_REGISTRY` through an import side-effect
# (`register()` at the module bottom), and an import never re-runs. So a test that
# calls `clear_registry()` wipes tools NO later import can bring back — every later
# test in that xdist worker then sees a registry missing them. Worksteal shuffles
# which tests share a worker, so the damage surfaced as a random E2E red.
_TOOL_MODULES = (
    "libs.llm.mcp.tools.read_file",
    "apps.potential.mcp_tools",
    "apps.potential.mcp_producer_tools",
    "apps.doctor.mcp_tools",
    "apps.doctor.mcp_tools_observer",
    "apps.doctor.mcp_tools_decision",
    "apps.lab.mcp_tools",
)


def rebuild_tool_registry() -> None:
    """Re-register the tools of every tool module imported in this process."""
    import importlib
    import sys

    from libs.llm.mcp.registry import clear_registry

    imported = [name for name in _TOOL_MODULES if name in sys.modules]
    if not imported:
        return
    # Clear first: `read_file` registers via a bare module-level `register_tool()`
    # (no idempotency guard), so reloading it with its tool still registered
    # raises. The other three modules guard their own re-registration.
    clear_registry()
    for name in imported:
        importlib.reload(sys.modules[name])


def _registry_guard() -> Iterator[None]:
    """Guard body as a plain generator so a test can drive it directly —
    cross-test ordering can't lock it (worksteal ignores ordering markers,
    and testing.md bars xdist_group)."""
    from libs.llm.mcp.registry import all_tools

    before = frozenset(tool.name for tool in all_tools())
    yield
    if frozenset(tool.name for tool in all_tools()) != before:
        rebuild_tool_registry()


@pytest.fixture(autouse=True)
def _tool_registry_guard() -> Iterator[None]:
    """Restore the tool registry after any test that changed it."""
    yield from _registry_guard()


@pytest.fixture
def _real_stamina() -> Iterator[None]:
    """Re-enable stamina retries for tests that verify retry behavior."""
    stamina.set_testing(False)
    yield
    stamina.set_testing(True)


@pytest.fixture
def settings() -> Settings:
    """Load settings from .env.test."""
    get_settings.cache_clear()
    return get_settings()


# =============================================================================
# ASYNCPG POOL (call_bot — local Postgres)
# =============================================================================


def _require_admin_dsn() -> str:
    """Admin DSN for the :5433 test container; skip cleanly if it is down."""
    dsn = os.environ.get("DATABASE_TEST_ADMIN_URL")
    if not dsn:
        pytest.skip(
            "DATABASE_TEST_ADMIN_URL not set — bring up "
            "deployment/dev/compose.test.yaml"
        )
    return dsn


_TEMPLATE_DB = "bots_test_template"
_TEMPLATE_LOCK = 77_000_777  # distinct from db/migrate.py's 77_000_001


async def _build_template(admin: asyncpg.Connection, admin_dsn: str) -> None:
    """(Re)build the migrated template DB from scratch — picks up new migrations."""
    from db.migrate import run_migrations

    await admin.execute(f'DROP DATABASE IF EXISTS "{_TEMPLATE_DB}" WITH (FORCE)')
    await admin.execute(f'CREATE DATABASE "{_TEMPLATE_DB}"')
    tmpl_dsn = f"{admin_dsn.rsplit('/', 1)[0]}/{_TEMPLATE_DB}"
    tmpl_pool = await asyncpg.create_pool(
        dsn=tmpl_dsn, min_size=1, max_size=2, init=_init_connection
    )
    try:
        await run_migrations(tmpl_pool)
    finally:
        await tmpl_pool.close()  # CREATE … TEMPLATE needs ZERO conns on the source


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def worker_db_url(
    worker_id: str, tmp_path_factory: pytest.TempPathFactory
) -> AsyncIterator[str]:
    """Each xdist worker gets its own DB cloned from a per-session migrated template."""
    admin_dsn = _require_admin_dsn()
    # Shared across all workers of THIS session; absent next session → rebuild.
    marker = tmp_path_factory.getbasetemp().parent / "pg_template_built"
    try:
        admin = await asyncpg.connect(admin_dsn)
    except OSError:
        # OSError (ConnectionRefused / gaierror / timeout) == the container is
        # genuinely down/unreachable -> skip cleanly. Auth/catalog errors
        # (asyncpg.PostgresError, e.g. wrong password or a missing maintenance
        # DB) are MISCONFIG, not "down": let them propagate loudly so the dev
        # fixes .env.test instead of chasing a misleading "container down" skip.
        pytest.skip("test-PG :5433 is down — bring up deployment/dev/compose.test.yaml")
    # PG_TEST_NS namespaces DBs per concurrent pytest RUN (retro-P13): worktree
    # review agents set it so two simultaneous suites never DROP each other's
    # bots_test_gwN databases. Unset → names byte-identical to before.
    ns = os.environ.get("PG_TEST_NS", "")
    base = f"bots_test_{ns}" if ns else "bots_test"
    db = base if worker_id == "master" else f"{base}_{worker_id}"
    try:
        await admin.execute("SELECT pg_advisory_lock($1)", _TEMPLATE_LOCK)
        try:
            # master (-n0): no shared session dir → always rebuild fresh.
            # xdist workers: build once per session, gated by the shared marker.
            if worker_id == "master" or not marker.exists():
                await _build_template(admin, admin_dsn)
                if worker_id != "master":
                    marker.write_text("ok")
            await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
            await admin.execute(f'CREATE DATABASE "{db}" TEMPLATE "{_TEMPLATE_DB}"')
        finally:
            await admin.execute("SELECT pg_advisory_unlock($1)", _TEMPLATE_LOCK)
    finally:
        await admin.close()
    yield f"{admin_dsn.rsplit('/', 1)[0]}/{db}"
    admin = await asyncpg.connect(admin_dsn)
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
    finally:
        await admin.close()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def test_pool(worker_db_url: str) -> AsyncIterator[asyncpg.Pool]:
    """Session-wide asyncpg pool bound to THIS worker's cloned DB."""
    pool = await asyncpg.create_pool(
        dsn=worker_db_url,
        min_size=2,
        max_size=5,
        command_timeout=10,
        init=_init_connection,
    )
    yield pool
    await pool.close()


async def delete_call_bot_data(pool: asyncpg.Pool) -> None:
    """Truncate all call_bot/potential test tables (FK-safe, id-resetting)."""
    async with pool.acquire() as conn:
        ready = await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'call_bot' AND table_name = 'contacts')"
        )
        if not ready:
            return
        await conn.execute(
            "TRUNCATE call_bot.candidate_events, call_bot.contact_phones_trash, "
            "call_bot.contact_phones, call_bot.contacts_trash, call_bot.contacts, "
            "call_bot.managers, call_bot.rooms RESTART IDENTITY CASCADE"
        )


@pytest_asyncio.fixture(loop_scope="session")
async def cleanup_pg(test_pool: asyncpg.Pool):  # type: ignore[no-untyped-def]
    """Clean call_bot tables before and after each test (asyncpg)."""
    await delete_call_bot_data(test_pool)
    yield
    await delete_call_bot_data(test_pool)


# =============================================================================
# TEST DATA HELPERS
# =============================================================================


# =============================================================================
# ASYNCPG TEST DATA HELPERS
# =============================================================================


async def create_test_contact_pg(  # noqa: PLR0913
    pool: asyncpg.Pool,
    name: str | None = "Ivanova Anna",
    city: str | None = "Ташкент",
    age: int | None = 28,
    height: int | None = 170,
    weight: int | None = 60,
    children_count: int | None = 1,
    cesarean_count: int | None = 0,
    blood_type: str | None = "II+",
    has_uz_phone: bool = True,
) -> Contact:
    """Create a test contact via asyncpg. Returns Contact model.

    ``has_uz_phone`` defaults True — mirrors the Phase B backfill (every existing
    contact had a UZ primary, so all are dialable). Pass False to exercise the
    foreign-only / non-dialable path.
    """
    row = await pool.fetchrow(
        """INSERT INTO call_bot.contacts
           (name, city, age, height, weight, children_count, cesarean_count,
            blood_type, has_uz_phone)
           VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
           RETURNING *""",
        name,
        city,
        age,
        height,
        weight,
        children_count,
        cesarean_count,
        blood_type,
        has_uz_phone,
    )
    return Contact.model_validate(dict(row))


async def create_test_manager_pg(
    pool: asyncpg.Pool,
    *,
    telegram_id: int = 111222333,
    pseudonym: str = "Test Manager",
    real_name: str | None = None,
    sip_line: str | None = None,
    role: str = "trainee",
    is_active: bool = True,
    receives_ad_leads: bool = False,
) -> Manager:
    """Create a test manager in call_bot.managers via asyncpg."""
    row = await pool.fetchrow(
        """INSERT INTO call_bot.managers
           (telegram_id, pseudonym, real_name, sip_line, role, is_active,
            receives_ad_leads)
           VALUES ($1, $2, $3, $4, $5, $6, $7)
           RETURNING *""",
        telegram_id,
        pseudonym,
        real_name,
        sip_line,
        role,
        is_active,
        receives_ad_leads,
    )
    return Manager.model_validate(dict(row))
