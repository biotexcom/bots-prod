# Design — W1: Extract intake core to `libs/ad_intake/` + `Channel` + `has_ad`

> Phase 1 of 4 for WhatsApp Ad Intake. Umbrella (full rationale):
> `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`.
> **Pure refactor — no user-visible change.** De-risks W2/W3.
> Depends on: nothing. Blocks: W2, W3.

## 1. Goal

Move the channel-agnostic ad-intake core OUT of `ad_telegram/` into
`libs/ad_intake/`, introduce a `Channel` descriptor and a `has_ad: bool`
parameter on `submit()`, so a second channel (`ad_whatsapp`, W2) can reuse the
exact same dedup + round-robin machine. Behaviour of the existing Telegram intake
must be **identical** after the move (Telegram passes `has_ad=True`).

## 2. Scope

**In:**
- New package `libs/ad_intake/`:
  - `service.py` — `IntakeService` (dedup state machine; from
    `ad_telegram/services/intake_service.py`).
  - `round_robin.py` — `pick_least_recently_assigned` (from
    `ad_telegram/services/round_robin.py`).
  - `models.py` — `ManagerSeat`, `AdDedupMatch`, `IntakeOutcome`, `IntakeKind`
    (from `ad_telegram/models/intake.py`).
  - `repo.py` — `AdIntakeRepository` + `AdIntakeRepo` Protocol (from
    `ad_telegram/repositories/ad_intake_repo.py` + `services/protocols.py`).
  - `channel.py` — new `Channel(source, pool_flag_column, icon_emoji_id)`
    (umbrella §5).
- `IntakeService.submit(...)` gains: `channel: Channel`, `has_ad: bool`, and
  optional `name: str | None` / `age: int | None` (umbrella §2.4, §2.6).
  - **`has_ad` semantics** (umbrella §2.6): обзвон-stage match → refresh ONLY if
    `has_ad` else no-op; archived → new заявка ONLY if `has_ad` else no-op;
    new phone → create regardless; in-work → set source only.
  - **Trash-by-phone lookup is part of the shared dedup** (decided 2026-06-03):
    besides live `find_live_contact_by_phone`, the core also checks
    `contacts_trash` by phone, gated by `has_ad` — trash + `has_ad` → new заявка;
    trash + not `has_ad` → no-op. Telegram always passes `has_ad=True`, so its
    behaviour is **identical** (a re-applying trashed Telegram lead still gets a
    new заявка, as today); the no-op branch is exercised only by W2 (WhatsApp
    "just chatting"). One shared mechanism, no per-channel duplication. (W2 §3/E4.)
  - **Archive reason: no carry-over** — the обзвон card shows it by phone
    (`get_archive_history`), shared across channels; nothing to copy here.
- Round-robin seat query parameterised by **pool flag column** (whitelist, no
  string interpolation) and **per-source recency** (umbrella §5).
  - **E1 (ordering):** Telegram `Channel` pool column = **`receives_ad_leads`**
    (the column that exists today — W1 ships NO migration). The rename to
    `receives_telegram_ad_leads` is W2. Do NOT reference the new column here.
  - Per-source recency over `source = telegram_ad` is behaviour-neutral while
    `AD_SOURCES` still contains only `telegram_ad` (W2 adds `whatsapp`).
- **DI (E2):** move the provider for `IntakeService` + `AdIntakeRepo` to
  **`libs/providers/ad_intake.py`** (registered once via `get_libs_providers()`).
  `ad_telegram/providers/ad_intake.py` stops providing them and just relies on the
  libs provider; this avoids a duplicate-provider error when `ad_whatsapp` (W2)
  also needs `IntakeService`.
- `ad_telegram/` becomes a thin adapter: update imports to `libs.ad_intake`; the
  Telegram call-site passes `channel=TELEGRAM`, `has_ad=True`, `name=...`,
  `age=...`.

**Out:** migration, `ad_whatsapp`, webhook, poller, UI/links, `AD_SOURCES` change
(all in later phases). No new `Channel` instance for WhatsApp yet (W2 adds it).

## 3. Key decisions (cite umbrella)

- Variant A architecture (umbrella §3): shared core in libs, thin per-channel
  adapters; monorepo boundaries (no cross-project imports).
- `has_ad` is a `submit()` arg, NOT a `Channel` field (umbrella §5). Telegram
  always `True` ⇒ today's refresh/new-заявка behaviour preserved exactly.
- Pool-flag column passed safely from a `frozenset` whitelist OR two explicit repo
  methods (umbrella §5, `security.md` §5).

## 4. Reuse / DRY

- This phase is itself the DRY move (intake core → libs, used by 2+ projects).
- Do not change the SQL bodies; only parameterise pool-flag + source-recency.
- `parse_uz_phone`/`normalize_phone` stay in `libs/common/phone.py` (untouched
  here; W2 uses them).

## 5. Tests

- Re-home existing `ad_telegram` intake/round-robin/repo unit tests onto
  `libs/ad_intake` (or keep paths, update imports). All stay green.
- New unit tests for the `has_ad` branch matrix on `submit()`:
  new→create always; обзвон-stage → refresh iff `has_ad` else no-op; archived →
  new заявка iff `has_ad` else no-op; in-work → source only. (Telegram path:
  `has_ad=True` reproduces current behaviour.)
- Round-robin: per-pool + per-source recency selection.
- Drift-lock: no cross-project import into `libs/ad_intake` (it must not import
  `ad_telegram`/`call_bot`/`potential`).

## 6. Spec sync (final task)

No business-facing behaviour changes, so no `docs/<project>/` user spec is needed.
Add/refresh a short architecture note ONLY if an existing `docs/ad_telegram/`
section references the moved modules. (Spec touches `docs/<project>/` only.)

## 7. Edge cases (umbrella §15)

Relevant here: **E1** (column ordering — use `receives_ad_leads`), **E2** (single
libs Dishka provider). Both addressed in §2 above — must be honoured.

## 8. Open items

- Confirm `ad_telegram`'s existing tests' import surface (re-home vs re-point).
- Decide repo shape for the parameterised pool query (bound boolean per column vs
  two methods) — pick the simpler that keeps SQL parameterised.
