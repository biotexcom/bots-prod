# Hand-off — переезд прода в Швейцарию + VPN-узел для менеджеров

**Backlog row:** `docs/development/backlog.md` → «### infra».
**Design:** `docs/development/plans/2026-07-03-infra-ch-migration-vpn-design.md` (READ FIRST — полный спец).
**Plan:** — не написан.

> Заложено 2026-07-03 по ходу сессии (owner-directed) как ответ на «защитить менеджеров в Узбекистане +
> не слить данные». ОТДЕЛЬНАЯ инфра-фаза, независимая от конвейера/WhatsApp. Запускается своим циклом,
> когда владелец скажет.

## Checklist
- [x] Design · commit (эта сессия)
- [ ] Plan · —
- [ ] Execute · —
- [ ] Post-work · —

## WHAT
Менеджеры работают в Узбекистане, звонят через Unitalk. Задача: (1) их нельзя деанонимизировать/вычислить;
(2) ПДн клиентов в сильной юрисдикции и не сливаются; (3) без регресса работы.

## LOCKED decisions
- **Три изолированные сущности:** Прод (Швейцария) · Дев (Hetzner Финляндия, как есть) · VPN (отдельный
  VPS). Компрометация одной не тянет остальные. VPN НЕ вешать на прод и НЕ на дев.
- **Прод → Швейцария** (Infomaniak/Exoscale, FADP, вне ЕС). Обязательно **шифрование диска + бэкапов** —
  это и есть защита от слива; юрисдикция защищает от запросов, шифрование от взлома.
- **VPN → отдельный VPS, владелец выбрал Швейцарию** (Германия/Финляндия дешевле и тоже годятся — запасной
  вариант). Протокол **AmneziaWG ОБЯЗАТЕЛЕН** — узбекский DPI режет обычный WireGuard независимо от страны;
  обход даёт обфускация, НЕ близость. Пинг 90–140 мс для Telegram незаметен; звонок через сервер не идёт.
- **НЕ Казахстан/Шымкент** для VPN — та же зона слежки СНГ + своя агрессивная слежка; «ближе» не нужно.

## SCOPE (Plan)
Прочитать дизайн целиком. Проработать: швейцарский провайдер + спека + цена (сопоставить с AWS $150);
механизм шифрования тома; процедуру cutover (поднять параллельно → проверить → пере-регистрация вебхуков
Telegram+Unitalk → погасить AWS); поведение Claude-CLI auth на CH-хосте (историческая боль); шифрование
бэкапов PG; CI/CD deploy-таргет; отдельный VPN-VPS + AmneziaWG + раздача конфигов менеджерам (QR); runbook
onboarding менеджеров.

## READ-FIRST
1. `docs/development/plans/2026-07-03-infra-ch-migration-vpn-design.md` (весь).
2. `.claude/rules/main.md` (boot/lifespan) + `.claude/rules/dev-setup.md` (домен/Caddy/webhook) +
   `.claude/rules/database.md` (PG/миграции).
3. Память: `project_prod_claude_cli_auth` (auth-том+chown 1001+CLAUDE_CONFIG_DIR), `reference_deploy_server`
   (CI/CD push→main→ghcr.io), `reference_clinic_bot_lab_server` (топология LAB/prod).

## GOTCHAS
- Claude-CLI auth на новом хосте исторически ломался — проверить ПЕРВЫМ (auth-том+chown+CLAUDE_CONFIG_DIR).
- Обход DPI = обфускация (AmneziaWG), НЕ страна. Fallback: XRay VLESS+Reality / Proton Stealth.
- Redis FSM эфемерен (TTL 7д) — переживёт cutover; Postgres — pg_dump/restore + шифрованный бэкап.
- GCS-бакеты НЕ переносим (Варшава), читаем из CH — латентность ок.
- Секреты пере-вводить на новом хосте, НЕ тащить с дева.

## RELATED — НЕ в этой фазе (§4 дизайна, каждому свой цикл)
- Локальный узбекский DID как Caller ID + dynamic masking (answer rate ↑ + анонимность) — телефонная фаза.
- Ревизия ПДн в логах (крупнейшая поверхность утечки; `logging.md` §2 логирует имена/телефоны полностью) —
  hardening; правки правил только с ок владельца.
- Рабочий Telegram менеджера на непубличном номере — орг-мера.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-03-infra-ch-migration-vpn-plan.md`.
Запускать, когда владелец скажет.

## OUT of scope
Телефонный DID/masking · ревизия ПДн-логов · перенос дева · мульти-регион/failover · owner-governed правки
правил без согласия владельца.

## NOT DONE / residual (mandatory)
- Design only — Plan onward NOT started; phase PARKED until the owner triggers it. Nothing built.
- Owner-side unresolved: exact Swiss provider + VPN-VPS choice (design lists candidates, none picked);
  the Claude-CLI-auth-on-CH-host risk is UNVERIFIED (historically broke — prove it at Plan/Execute).
- This hand-off is Russian while dev artifacts are English-only (accumulator 📌, seen:1) — translate
  on the next touch.
