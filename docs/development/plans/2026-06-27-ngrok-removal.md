# ngrok Removal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (the project cycle runs Execute in the main context, subagents FORBIDDEN). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Delete the now-dead ngrok dev-tunnel code path, config fields, and dependency — dev already serves the Telegram webhook from `settings.domain` (`46-62-224-67.sslip.io` + Caddy), so this is a pure cleanup with ZERO runtime behaviour change on dev or prod.

**Architecture:** ngrok is already functionally inert — both `CALL__NGROK_AUTH_TOKEN` and `CALL__NGROK_DOMAIN` are blank in `.env.test`, so the tunnel never starts and the webhook URL is already `https://{settings.domain}/webhook/telegram`. The work removes: the `start_tunnel`/`stop_tunnel` module, the two lifespan blocks that called it, the `use_ngrok` branch in `_resolve_webhook_ip` (and its caller), the two `CallBotConfig` fields, and the `pyngrok` dependency. Tests are trimmed first (TDD red), then the code is deleted (green).

**Tech Stack:** Python 3.13, FastAPI lifespan, pydantic-settings, aiogram `set_webhook`, pytest (`asyncio_mode = "auto"`), `uv` for dependency + lockfile management.

## Global Constraints

- **ZERO behaviour change** on dev or prod — verified by the existing `test_main_webhook.py` resilience/IP tests staying green (design §"Behaviour change: NONE").
- **Prod IP pin MUST survive:** prod `.env` has `TELEGRAM_WEBHOOK_IP=3.66.137.254`; the simplified `_resolve_webhook_ip` MUST still return it. Dev (`.env.test`) has no `TELEGRAM_WEBHOOK_IP` → returns `None` (DNS path). (handoff GOTCHAS)
- **Domain stays `46-62-224-67.sslip.io`** — no DuckDNS move (design "Decision: LOCKED").
- **ONE code commit** — the design mandates a single cleanup commit (design §6). Per the project cycle the actual `git commit` happens at **Post-work `/commit`**, NOT per task. Tasks below accumulate working-tree changes; do NOT `git commit` code between tasks. (The hand-off doc commits are separate and pre-authorized.)
- **`main.py` stays importable after every task** — `import main` is exercised by `test_main_webhook.py`. The ngrok module imports in `main.py` are lazy (inside the lifespan blocks), so deleting `ngrok_tunnel.py` never breaks import; still, keep all `main.py` ngrok references removed together (Task 2) before deleting the module (Task 3) and the config fields (Task 4).
- **Test command (default scope):** `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ tests/test_main_webhook.py` (~15s).
- **Tests use `asyncio_mode = "auto"`** (`.claude/rules/testing.md` #1) — no `@pytest.mark.asyncio` markers; this overrides the generic testing skill's "strict mode" guidance. Match the existing style in `test_main_webhook.py`.

---

## Read before executing — skill audit trail (MANDATORY)

Skills read in MAIN CONTEXT during the Plan step (subagents forbidden). Decision + one-line reason per the 15-skill checklist in `.claude/rules/development-plan.md`.

**READ:**
- **python-testing-strategies** — phase edits 3 tests and deletes 1 in `tests/test_main_webhook.py`; confirmed AAA + one-concept-per-test still hold, and that the project's `asyncio_mode="auto"` (testing.md #1) overrides the skill's strict-mode `@pytest.mark.asyncio` guidance.

**SKIPPED (proof):**
1. **python-design-patterns** — no new classes/abstractions/hierarchies; pure deletion of a function module.
2. **python-performance** — no data-structure or hot-path code; removing an inert startup branch.
3. **postgres-patterns** — File Map has no repos/SQL/migrations.
4. **python-layered-architecture** — no layer-boundary or placement change; one dev-only module removed.
5. **python-idioms** — the only surviving line `getattr(settings, "telegram_webhook_ip", "") or None` is already idiomatic and unchanged; only a keyword param is dropped.
6. **async-python-patterns** — removing two `asyncio.to_thread(...)` calls + their try/except; no new async/cancellation/fire-and-forget logic introduced.
7. **error-handling-patterns** — removing existing try/except blocks; no new error handling added.
8. **fastapi-patterns** — no route / DishkaRoute / response_model / auth change; only an f-string webhook-URL collapse.
9. **docker-patterns** — no Dockerfile/compose/volume change.
10. **docker-networking-images** — no network/image/healthcheck change.
11. **redis-patterns** — no Redis code touched.
12. **telegram-features** — no Bot API surface change; the webhook is still registered identically via `set_webhook`, only the URL source is simplified (no FSM/callback/keyboard change). (handoff: "no telegram-features beyond removing a tunnel".)
13. **structured-logging** — only deleting dead log calls (`ngrok_tunnel_started`/`ngrok_tunnel_stopped`/`unitalk_webhook_url`) inside the removed module; no new path or event name. Confirmed (grep) none of these are registered in any `logging-events.md`, so no registry edit.
14. **test-quality** — no new logic to mutation-test; a dead branch + its test are removed; `/test-quality` runs in Post-work regardless.

---

## File Structure

| File | Change | Responsibility after change |
|---|---|---|
| `tests/test_main_webhook.py` | Modify (3 tests drop `use_ngrok=`, delete `test_resolve_webhook_ip_ngrok_forces_none`) | Locks the simplified `_resolve_webhook_ip(settings)` contract |
| `main.py` | Modify `_resolve_webhook_ip` (148–158), its caller (316–321), delete startup block (306–314) + shutdown block (382–388) | Webhook URL always `settings.domain`; IP pinned in prod, None elsewhere; no tunnel lifecycle |
| `call_bot/ngrok_tunnel.py` | Delete | — (gone) |
| `libs/config.py` | Modify (remove comment + 2 fields, 25–27) | `CallBotConfig` no longer carries ngrok fields |
| `pyproject.toml` | Modify (remove `pyngrok>=6.2.0`, line 46) + `uv lock` | `pyngrok` no longer a dependency |

**Out-of-scope decision (documented, NOT changed):** `settings.call.webhook_port` (libs/config.py:23) becomes orphaned once the `start_tunnel` call at `main.py:311` is deleted (its only other reference is `tests/libs/test_config.py:134`, a default-value assertion). The LOCKED design (§3) lists only `ngrok_auth_token`/`ngrok_domain` for removal, so `webhook_port` is **kept** (it is a generic, harmless config default, not ngrok-specific). If Post-work `/audit` flags it as dead, that session decides — it is out of scope here by design.

---

### Task 1: Trim `_resolve_webhook_ip` tests to the new contract (RED)

**Files:**
- Test: `tests/test_main_webhook.py:75-93`

**Interfaces:**
- Consumes: current `main._resolve_webhook_ip(settings, *, use_ngrok)` (about to change).
- Produces: tests that call `main._resolve_webhook_ip(settings)` (no `use_ngrok`) — the contract Task 2 implements.

- [ ] **Step 1: Edit the three surviving tests to drop the `use_ngrok=` argument**

In `tests/test_main_webhook.py`, change the three assertion lines:

```python
def test_resolve_webhook_ip_prod_returns_pin() -> None:
    s = SimpleNamespace(telegram_webhook_ip="3.66.137.254")
    assert main._resolve_webhook_ip(s) == "3.66.137.254"


def test_resolve_webhook_ip_empty_returns_none() -> None:
    s = SimpleNamespace(telegram_webhook_ip="")
    assert main._resolve_webhook_ip(s) is None


def test_resolve_webhook_ip_missing_attr_falls_back_to_none() -> None:
    # The duck-typed getattr default the docstring advertises: a settings object
    # without the attribute degrades safely to None (DNS fallback), never raises.
    assert main._resolve_webhook_ip(object()) is None
```

- [ ] **Step 2: Delete the now-obsolete ngrok-branch test**

Remove this entire function (lines 85–87) — the `use_ngrok` branch no longer exists:

```python
def test_resolve_webhook_ip_ngrok_forces_none() -> None:
    s = SimpleNamespace(telegram_webhook_ip="3.66.137.254")
    assert main._resolve_webhook_ip(s, use_ngrok=True) is None
```

- [ ] **Step 3: Run the trimmed tests to verify they FAIL against the current code**

Run: `uv run pytest tests/test_main_webhook.py -v`
Expected: the 3 edited tests **FAIL** with `TypeError: _resolve_webhook_ip() missing 1 required keyword-only argument: 'use_ngrok'` (current signature still requires it). `test_resolve_webhook_ip_ngrok_forces_none` is gone. The `set_webhook`/resilience/IP tests still PASS.

---

### Task 2: Simplify `_resolve_webhook_ip` + caller, delete ngrok lifespan blocks (GREEN)

**Files:**
- Modify: `main.py:148-158` (function), `main.py:306-321` (startup block + caller), `main.py:382-388` (shutdown block)

**Interfaces:**
- Consumes: the trimmed tests from Task 1.
- Produces: `main._resolve_webhook_ip(settings: object) -> str | None` — returns `getattr(settings, "telegram_webhook_ip", "") or None`. Caller computes `webhook_url = f"https://{settings.domain}/webhook/telegram"`.

- [ ] **Step 1: Simplify `_resolve_webhook_ip` (drop `use_ngrok`, update body + docstring)**

Replace the function at `main.py:148-158` with:

```python
def _resolve_webhook_ip(settings: object) -> str | None:
    """Pin the webhook to a fixed IPv4 in prod; None elsewhere.

    Prod with TELEGRAM_WEBHOOK_IP set → that IP (Telegram talks straight to EC2,
    skipping DuckDNS resolution; TLS still validated by SNI hostname). Empty or
    missing → None → today's DNS behaviour (dev has no TELEGRAM_WEBHOOK_IP).
    `settings` is duck-typed on `.telegram_webhook_ip` for testability.
    """
    return getattr(settings, "telegram_webhook_ip", "") or None
```

- [ ] **Step 2: Delete the ngrok startup block and collapse the webhook-URL caller**

In the lifespan startup, delete lines 306–314 (the `if settings.debug and settings.call.ngrok_auth_token:` block that calls `start_tunnel`) AND replace the URL/IP locals at 316–321. The region from the old line 306 through 321 becomes exactly:

```python
        webhook_url = f"https://{settings.domain}/webhook/telegram"
        webhook_ip = _resolve_webhook_ip(settings)
        await _setup_webhook(
            app, bot, webhook_url, settings.telegram_webhook_secret, ip=webhook_ip
        )
```

(The `register_redis_hook_globally` dev block immediately above at 301–304 is untouched; the `await dp.emit_startup(...)` immediately below at 326 is untouched.)

- [ ] **Step 3: Delete the ngrok shutdown block**

In the lifespan shutdown, delete lines 382–388 entirely — the `if settings.debug and settings.call.ngrok_auth_token:` block that imports and runs `stop_tunnel`. The `bot.session.close()` step (378–381) is now immediately followed by the `container.close()` step (389–392).

- [ ] **Step 4: Run the webhook tests to verify GREEN**

Run: `uv run pytest tests/test_main_webhook.py -v`
Expected: ALL tests PASS (the 3 edited IP tests now pass; resilience + `set_webhook` IP tests still pass).

- [ ] **Step 5: Verify `main.py` has no remaining ngrok references**

Run: `grep -n "ngrok" main.py || echo "CLEAN"`
Expected: `CLEAN` (no output line). `import main` still resolves because the deleted blocks held the only — and lazy — references.

---

### Task 3: Delete the `ngrok_tunnel` module

**Files:**
- Delete: `call_bot/ngrok_tunnel.py`

**Interfaces:**
- Consumes: nothing — after Task 2 there is no importer of `start_tunnel`/`stop_tunnel`.

- [ ] **Step 1: Confirm there is no importer left**

Run: `grep -rn "ngrok_tunnel" --include="*.py" . | grep -v "\.venv/"`
Expected: no output (the only references were the two lazy imports deleted in Task 2).

- [ ] **Step 2: Delete the file**

Run: `git rm call_bot/ngrok_tunnel.py`
Expected: `rm 'call_bot/ngrok_tunnel.py'`

- [ ] **Step 3: Verify the app still imports**

Run: `uv run python -c "import main; print('import OK')"`
Expected: `import OK`

---

### Task 4: Remove ngrok fields from `CallBotConfig`

**Files:**
- Modify: `libs/config.py:25-27`

**Interfaces:**
- Consumes: nothing — after Task 2 no code reads `settings.call.ngrok_auth_token` / `ngrok_domain`.

- [ ] **Step 1: Delete the comment and both fields**

Remove these three lines from `CallBotConfig` (between `webhook_port` and the `# Mini App URL` comment):

```python
    # ngrok dev tunnel
    ngrok_auth_token: str | None = None
    ngrok_domain: str | None = None
```

- [ ] **Step 2: Verify no ngrok references remain in config or its tests**

Run: `grep -rn "ngrok" libs/config.py tests/libs/test_config.py || echo "CLEAN"`
Expected: `CLEAN` (the design confirmed `test_config.py` never referenced these fields).

- [ ] **Step 3: Run the config + webhook suites**

Run: `uv run pytest tests/libs/test_config.py tests/test_main_webhook.py -v`
Expected: ALL PASS (`webhook_port == 8080` assertion at `test_config.py:134` is untouched and still green).

---

### Task 5: Drop the `pyngrok` dependency

**Files:**
- Modify: `pyproject.toml:46`
- Modify (generated): `uv.lock`

**Interfaces:**
- Consumes: nothing — `pyngrok` was only imported by the deleted `call_bot/ngrok_tunnel.py`.

- [ ] **Step 1: Remove the dependency line**

Delete the line `    "pyngrok>=6.2.0",` from the `dependencies` array in `pyproject.toml` (line 46).

- [ ] **Step 2: Regenerate the lockfile**

Run: `uv lock`
Expected: `uv.lock` updated; `pyngrok` (and any now-unused transitive deps) dropped. Confirm with `grep -c "name = \"pyngrok\"" uv.lock` → expected `0`.

- [ ] **Step 3: Confirm no `pyngrok`/`ngrok` references remain anywhere in tracked source**

Run: `grep -rniE "pyngrok|ngrok" --include="*.py" --include="*.toml" . | grep -vE "\.venv/|/docs/plans/"`
Expected: no output (docs/plans historical mentions are deliberately frozen — design §C).

---

### Task 6: Full verification + spec/doc finalize + hand-off

**Files:**
- (verification only) — plus this plan's hand-off update at `docs/handoff/ngrok-removal.md`

**Interfaces:**
- Consumes: all prior tasks.

- [ ] **Step 1: Run the full default test scope**

Run: `uv run pytest tests/call_bot/ tests/libs/ tests/potential/ tests/test_main_webhook.py`
Expected: ALL PASS, no errors, no collection errors from the deleted module.

- [ ] **Step 2: Smoke-import the app once more**

Run: `uv run python -c "import main; from libs.config import CallBotConfig; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Spec sync — confirm NO `docs/<project>/` spec pair is needed**

This is infra/dev-tooling only — no manager-facing feature, so no `docs/call/` manager+system spec pair (design §"Specs"). The only doc updates that apply (`.claude/rules/main.md`, `dev-setup.md`) are owner-only and were ALREADY done in the design commit `9c0a0b0b`. No spec work in Execute. Record this one-line proof in the Execute hand-off.

- [ ] **Step 4: Update the hand-off for Post-work and commit it (pre-authorized)**

Tick the Execute stage in `docs/handoff/ngrok-removal.md`, set `NEXT:` to Post-work (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`, strict order), note that the single code commit lands at `/commit`, refresh the backlog-row Status cell, and commit the hand-off doc per the pre-authorized hand-off rule. **Do NOT `git commit` the code** — that happens at Post-work `/commit` (design: one cleanup commit).

---

## Self-Review

**1. Spec coverage** — every design §Scope item is covered: §1 delete module → Task 3; §2 main.py (startup/URL/`_resolve_webhook_ip`/shutdown) → Tasks 1–2; §3 config fields → Task 4; §4 pyproject + `uv lock` → Task 5; §5 test edits → Task 1; §6 suite run + commit → Task 6 (commit deferred to Post-work `/commit` per design "single commit" + project cycle). Out-of-scope items (§A `.env.test`, §B Unitalk dashboard, §C rules docs already done) are correctly excluded and noted.

**2. Placeholder scan** — no TBD/TODO/"handle edge cases"/"similar to Task N"; every code/edit step shows the exact text and every command shows expected output.

**3. Type consistency** — `_resolve_webhook_ip(settings: object) -> str | None` is defined identically in Task 2 and called without `use_ngrok` in Task 1's tests and Task 2's caller; `webhook_url`/`webhook_ip` locals match the `_setup_webhook(app, bot, url, secret, *, ip=...)` signature that the unchanged resilience tests already exercise.
