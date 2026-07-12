# Hand-off — prod migration to Switzerland + VPN node for the managers

**Backlog row:** `docs/development/backlog.md` → «### infra».
**Design:** `docs/development/plans/2026-07-03-infra-ch-migration-vpn-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet.

> Seeded 2026-07-03 during a session (owner-directed) as the answer to «защитить менеджеров в
> Узбекистане + не слить данные». A SEPARATE infra phase, independent of the conveyor/WhatsApp.
> Runs as its own cycle when the owner says so.

## Checklist
- [x] Design · commit (that session)
- [ ] Plan · —
- [ ] Execute · —
- [ ] Post-work · —

## WHAT
The managers work in Uzbekistan and call through Unitalk. Goals: (1) they cannot be deanonymized /
traced; (2) client PII sits in a strong jurisdiction and does not leak; (3) no regression in their
workflow.

## LOCKED decisions
- **Three isolated entities:** Prod (Switzerland) · Dev (Hetzner Finland, as is) · VPN (its own
  VPS). Compromising one does not pull down the others. The VPN goes NEITHER on prod NOR on dev.
- **Prod → Switzerland** (Infomaniak/Exoscale, FADP, outside the EU). **Disk + backup encryption is
  MANDATORY** — that is the actual leak protection; jurisdiction protects against legal requests,
  encryption against a break-in.
- **VPN → a separate VPS; the owner chose Switzerland** (Germany/Finland are cheaper and also fine —
  the fallback option). The protocol **AmneziaWG is MANDATORY** — Uzbek DPI cuts plain WireGuard
  regardless of country; obfuscation is what gets through, NOT proximity. 90–140 ms ping is
  invisible for Telegram; calls do not go through this server.
- **NOT Kazakhstan/Shymkent** for the VPN — same CIS surveillance zone + its own aggressive
  surveillance; «closer» is not needed.

## SCOPE (Plan)
Read the design in full. Work out: the Swiss provider + spec + price (compare against AWS $150);
the volume-encryption mechanism; the cutover procedure (bring up in parallel → verify →
re-register the Telegram+Unitalk webhooks → shut down AWS); Claude-CLI auth behaviour on the CH
host (a historical pain point); PG backup encryption; the CI/CD deploy target; the separate
VPN VPS + AmneziaWG + config distribution to the managers (QR); the manager-onboarding runbook.

## READ-FIRST
1. `docs/development/plans/2026-07-03-infra-ch-migration-vpn-design.md` (all of it).
2. `.claude/rules/main.md` (boot/lifespan) + `.claude/rules/dev-setup.md` (domain/Caddy/webhook) +
   `.claude/rules/database.md` (PG/migrations).
3. Memory: `project_prod_claude_cli_auth` (auth volume + chown 1001 + CLAUDE_CONFIG_DIR),
   `reference_deploy_server` (CI/CD push→main→ghcr.io), `reference_clinic_bot_lab_server`
   (LAB/prod topology).

## GOTCHAS
- Claude-CLI auth on a new host has historically broken — verify it FIRST (auth volume + chown +
  CLAUDE_CONFIG_DIR).
- DPI evasion = obfuscation (AmneziaWG), NOT the country. Fallback: XRay VLESS+Reality / Proton
  Stealth.
- Redis FSM is ephemeral (TTL 7d) — survives the cutover; Postgres — pg_dump/restore + an
  encrypted backup.
- GCS buckets are NOT migrated (Warsaw); read them from CH — latency is fine.
- Re-enter the secrets on the new host; do NOT carry them over from dev.

## RELATED — NOT in this phase (design §4, each gets its own cycle)
- A local Uzbek DID as Caller ID + dynamic masking (answer rate ↑ + anonymity) — the telephony phase.
- PII-in-logs audit (the largest leak surface; `logging.md` §2 logs names/phones in full) —
  hardening; rule edits only with the owner's OK.
- A manager's work Telegram on a non-public number — an organizational measure.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-03-infra-ch-migration-vpn-plan.md`.
Start when the owner says so.

## OUT of scope
Telephony DID/masking · PII-in-logs audit · dev migration · multi-region/failover · owner-governed
rule edits without the owner's consent.

## NOT DONE / residual (mandatory)
- Design only — Plan onward NOT started; phase PARKED until the owner triggers it. Nothing built.
- Owner-side unresolved: exact Swiss provider + VPN-VPS choice (design lists candidates, none picked);
  the Claude-CLI-auth-on-CH-host risk is UNVERIFIED (historically broke — prove it at Plan/Execute).
