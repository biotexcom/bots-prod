# call-listener — automatic call outcome from live audio (research seed, 2026-07-29)

**This is NOT a design doc.** It is the evidence log of a single ad-hoc research session
(no cycle stage ran). Everything here was measured or quoted from a live source on
2026-07-29 against PRODUCTION telephony. A future Design session starts from this file.

**Owner decision recorded the same day:** the clinic **stays on Unitalk**. This cancels the
2026-07-14 decision to migrate to a self-hosted Asterisk (owner, verbatim: «мы не уходим»).
Everything below is therefore designed against Unitalk, with no migration assumed.

---

## 1. The problem this attacks

A trainee presses 📞, listens to what happens in her headset, then hand-picks the outcome
in the bot (no answer / busy / dead number / talked). The bot cannot pick it for her:
Unitalk returns the **same** `NOANSWER` + `cause=16` whether nobody came to the phone, the
number is dead, or the carrier played «абонент недоступен». Only an ear can tell them apart
— which is exactly why the disposition buttons exist (`.claude/rules/unitalk-api.md`
§«Cause code reliability»).

**The idea:** a listener joins every call silently, an LLM names what it hears, the bot sets
the outcome and hangs up. The trainee is left with one button.

---

## 2. What was PROVEN on live production calls

Each line below was executed against production and its result observed.

1. **A server-side softphone can register on a Unitalk line.** `baresip` on the LAB box
   registered as line `10884`; the PBX then sent it keep-alive `OPTIONS`, which it only
   sends to a registered contact.
2. **The prompter API works from code.** `POST /calls/connectAsPrompter` returned
   `{"status":"Success"}` on live calls.
3. **The listener hears the call and writes it to a file.** 25 recordings captured in one
   20-minute window; `dump-*-dec.wav` = what the listener heard.
4. **Gemini names what it heard, in both languages.** Two live fragments:
   - 6 s → `CARRIER_ANNOUNCEMENT`, ru+en: «пожалуйста, перезвоните позже / The subscriber is
     busy now», confidence high;
   - 2.7 s → `CARRIER_ANNOUNCEMENT`, uz: **`Chaqirilayotgan telefon o'chirilgan`** («вызываемый
     телефон выключен»), confidence high.
   These are precisely the cases the bot cannot distinguish today.
5. **One listener line held 4 simultaneous conversations.** Measured peak, not a claim from
   docs. The softphone's own cap was raised 4 → 20 to make sure the limit measured is
   Unitalk's, not ours.

## 3. Measurements (numbers, with how they were obtained)

| What | Value | How measured |
|---|---|---|
| `CALL_NEW` webhook lag after the bot's `call_initiated` | median **1.0 s** (range 0–2) | 20 pairs from prod logs |
| Line becomes attachable after the button | **~1.2 s** | 26 of 40 attempts succeeded on the 2nd 1-second retry |
| connect command → audio flowing | median **0.2 s** (min 0.1) | listener log, 20-min window |
| Capture rate, 1-second retry loop | **25/40 = 62 %** | 20-min window, reconciled against Unitalk history (40 calls both sides) |
| Unitalk acceptance of the connect command | **40/40 Success** | same window |
| Max simultaneous conversations on ONE listener line | **4** | established/terminated depth in the listener log |
| Gemini cost per classification | **~$0.0015** | 344 input + 117 output tokens, `gemini-3.5-flash` |

**Call-duration distribution** (577 calls / 4 h) — this is what sets the ceiling:

| duration | share |
|---|---|
| ≤ 1 s | 0.3 % |
| 2 s | 12.1 % |
| 3 s | 15.4 % |
| 4–5 s | 17.7 % |
| 6–10 s | 13.9 % |
| > 10 s | 40.6 % |

**Short calls are made short by the trainees, not by the network.** Same number pool, same
carriers, wildly different behaviour — so the "too short to catch" problem disappears the
moment the BOT owns the hangup:

| trainee | calls / 4 h | median | ≤ 3 s |
|---|---|---|---|
| Nigora | 245 | 4 s | 40 % |
| Zaynab | 110 | 5 s | 30 % |
| Sabina | 94 | 7 s | 28 % |
| Sevinch | 70 | **13 s** | **1 %** |
| Ruxshana | 59 | 13 s | 5 % |

All 161 short calls were `NOANSWER` / `cause=16` (normal clearing) — i.e. hung up from our
side, not rejected by the carrier.

## 4. Unitalk — what it can and cannot do (quoted from live docs)

### Works for us
- **Prompter (суфлер).** `POST https://api.unitalk.cloud/api/calls/connectAsPrompter`,
  JSON `{"target": "<line in a call>", "source": "<listener line>"}`, header
  `Authorization: <key>`. Errors: `Target not found` · `Target is not in call` ·
  `Source not found` · `Source is offline`. The client hears nothing: «Суфлера слышит только
  сотрудник, клиент не слышит ни голоса суфлера ни каких либо звуков дающих понять что к
  звонку подключились» (https://unitalk.cloud/ru/knowledge/rasshirennyy-polzovatelskiy-funktsional/).
  Requires the paid **PRO-функционал** add-on (20 UAH/user/month; bundled in the Callcenter plan).
  Already enabled on this account — the «Помочь» button is present, owner-verified.
- **Hangup.** `POST /calls/hangup`, JSON `{"number": "<internal line>"}` **or** `{"id": <callId>}`
  — "This method allows you to reset an active call by its id, which you get in webhooks, or by
  internal/external line number". Success: `{"status":"Success","message":"Found: 1"}`.
  **No call id needed** — the line number alone is enough.
- **Cabinet webhooks.** Four event slots exist in the cabinet ("Обработка событий звонков":
  Новый звонок · Звонок перенаправлен · Ответ на звонок · Звонок завершён), all already wired
  to our endpoint. In practice only **CALL_NEW / CALL_END / CALL_ANSWER** ever fire —
  `CALL_TRANSFER` fired **zero** times in an hour of 525 calls.
- **`CALL_NEW` payload carries everything we need**, including `meta` — the string OUR bot set
  at `directCall` (`"<contact_id>:<telegram_id>"`). Sample field set: `id`, `from` (SIP line),
  `to`, `meta`, `date`, `callLink`, `dbid`. So attribution needs no time-guessing.
- **Auto-answer exists — but only as a manual per-user toggle** in the UniTalk Web Dialer
  Chrome extension settings: «Автоответ — Если вы активируете эту функцию в соответствующем
  поле, все входящие звонки будут приниматься автоматически»
  (https://unitalk.cloud/ru/knowledge/ustanovka-i-ispolzovanie-unitalk-web-dialer-v-google-chrome/).
  **No API controls it.** Each trainee flips it herself, once.

### Blocks us
- **No call-transfer API of any kind.** The whole documented endpoint list is `autodial/action`,
  `phones/directCall`, `calls/originateC2c`, `calls/originateNew`, `calls/hangup`,
  `calls/connectAsPrompter`, `calls/analytics/create`, `audio/upload`, `audio/tts`, `lists`.
  Transfer exists only as a human-pressed button inside the Web Dialer.
- **`directCall` is SIP-first and not configurable.** "call this method — the sip client calls
  as an incoming call. After the answer, a call immediately goes to the specified number."
  There is no parameter for leg order or auto-answer. `originateNew` dials the subscriber first
  but is an announcement/IVR product (it has no `sip` parameter at all, and reaching an internal
  line requires a pre-built dashboard IVR; no API exists to create IVRs).
  → **The "call the woman first, attach the trainee only when a human answers" design is CLOSED.**
- **One registration per line.** «Если настроить SIP-линию 1234 в программе на ПК и через пару
  минут эту же линию 1234 настроить, например, на IP-телефоне … SIP-линия начнет работать на
  IP-телефоне и перестанет работать на том ПК»
  (https://unitalk.cloud/ru/nashi-vozmozhnosti/raznitsa-mezhdu-sip-liniyami-i-kanalami-nomera/).
  A listener daemon on a trainee's line knocks her dialer offline. Use a dedicated line.
- **API rate limits (hard).** ">30 requests in 10 seconds – temporary blocking; >100 requests in
  10 seconds – permanent blocking. Limitation on simultaneous API calls: 20. Limitation on API
  calls requests: 15 per second." A per-call retry loop across 5 trainees can breach this —
  another reason to trigger on the webhook instead of polling.
- **`api/history/get` is UNDOCUMENTED.** It does not appear anywhere in the public API
  reference (39 sections checked), yet the 🔄 refresh button depends on it. Standing risk:
  it can change without notice.

### Their own answering-machine detection — exists, but not for us
- `callState` values (captioned "Autodialer's number states"): `VOICE_MAIL` = "Answering
  machine: voice mail", `UNREACHABLE` = "Answering machine: the caller is unavailable",
  `NOT_EXIST` = "Answering machine: number does not exist".
- It is a metered paid feature: billing category `ANSWERING_MACHINE_DETECTION`; published price
  **$0.03 / detection** (BUSINESS) and **$0.015** (CORPORATION)
  (https://unitalk.cloud/ru/uslugi/avtoobzvon/).
- **It only applies inside their Autodialer.** Empirical proof: across **1390 of our calls in
  24 h, `VOICE_MAIL` appeared 0 times** — we use `directCall`, not the autodialer.
- Their predictive dialer ("система автоматически дозванивается … когда тот снимает трубку —
  переадресовывает вызов на оператора") is free on CORPORATION ($130/mo) and absent on
  BUSINESS ($65/mo). Adopting it would replace the whole trainee workflow (she no longer picks
  a woman and presses a button; the system dials a list and hands answered calls to whoever is
  free). Not stated anywhere that AMD gates the operator handoff — structurally implied only.
- **Cost comparison:** their detector ≈ **$625/month** at our volume; our Gemini path ≈
  **$60/month**. Roughly 10× cheaper, with no plan change and no workflow change.

## 5. Gemini side

- Chunked (file) classification is proven and cheap — see §2.4 and the cost row in §3.
  Diarization and timestamps are supported (`audio_timestamp`).
- A real-time streaming mode exists (Live API, `gemini-live-2.5-flash-native-audio`, GA on
  Vertex; raw 16-bit PCM 16 kHz; Uzbek `uz` and Russian `ru` are both in the supported list).
  **Not needed here**: the gain is 1–2 seconds, and once the bot owns the hangup there is no
  race left. Native-audio Live models also answer in AUDIO only — text arrives as a transcript
  of their own speech, an extra hop for a one-word verdict.
- Live API is the right tool for the OTHER idea (coaching the trainee during a real
  conversation), not for this one.
- ⚠️ Unverified: our `GEMINI_LOCATION` is `global`; the Live API appears to require a regional
  endpoint. Irrelevant for the chunked path, blocking for a future Live path.

## 6. How to reproduce the listener (recipe, so the throwaway scripts are not load-bearing)

Working scripts from this session live in `others/call-listener/` (gitignored). Everything
needed to rebuild them:

- **Softphone:** `apt-get install -y baresip`. No `pjsua` package on Debian; `baresip` has the
  needed modules (`sndfile`, `aufile`).
- **No ALSA device on the server.** Use file-based audio: `audio_source aufile,<silence.wav>`
  (a long silent file — the listener must never be heard) and
  `audio_player aufile,<out.wav>`. `sndfile` additionally dumps every call to
  `dump-<ts>-dec.wav` (heard) and `-enc.wav` (sent) in the process CWD.
- **Account line:** `<sip:10884@desip.unitalk.cloud>;auth_pass=<SIP client password>;answermode=auto;regint=600;audio_codecs=PCMA,PCMU`
- **Server host is per-account.** The public docs say `sip.unitalk.cloud`; this account's
  cabinet says **`desip.unitalk.cloud`** (Users → line → "Адрес сервера для SIP клиента").
  Using the public host produced silent `Connection timed out` — it cost hours. Always read
  the cabinet.
- **Password** is the "Пароль для SIP клиента" revealed by «Показать» on the line — NOT the
  cabinet login password.
- `call_max_calls` in the baresip config defaults to 4; raise it before measuring parallelism.
- **Line-readiness oracle (useful on its own):** `POST phones/directCall?sip=<line>&number=abc`
  → `Sip not found` = no such line · `Sip not ready` = line offline/busy · `Wrong phone` = line
  is registered and ready. Costs nothing, dials nobody. This is a ready-made health probe for
  trainee lines.
- The prompter INVITE carries **no identity** — always `sip:asterisk@192.168.10.10`. Identity
  must come from the `CALL_NEW` webhook (`meta`), never from SIP.

## 7. Mistakes made during this research (recorded so they are not repeated)

1. **Claimed the daemon was registered when it was not.** The probe used ("line answers
   `Wrong phone` ⇒ ready") could not distinguish our daemon from the owner's own Web Dialer
   sitting on the same line. Registration was in fact timing out. A probe that cannot fail
   proves nothing.
2. **Treated `{"status":"Success"}` as proof of connection.** It only means the command was
   accepted. The real evidence is an audio file appearing.
3. **Stated a 75–85 % ceiling from a guess** about short calls; the measured data says ~100 %.
4. **Stated Unitalk has no call-state webhooks.** The public API reference has none, but the
   cabinet has four event slots, already wired — the owner's screenshot corrected this.
5. **Stated the trainee's softphone auto-answers**, inferred from a 1-second webhook lag. It
   does not: Unitalk rings her Web Dialer and she clicks to answer. The lag measured the call
   record being created, not her answering.

## 8. Proposed plan

**Prerequisite (owner, no code):** one trainee enables «Автоответ» in her Web Dialer settings.
Without it she still has to click to answer, and "one button" is not achieved.

**Stage 1 — shadow, measure only.** The listener runs and Gemini classifies, but the bot
changes **nothing**: it stores «machine said X» next to «trainee pressed Y». After a few
thousand calls we have the real accuracy per class, per language, per audio length. No
automation is switched on before this exists. This stage is safe to run before the rest is
built.

**Stage 2 — hint.** The card shows the machine's opinion («похоже, автоответчик»); the trainee
still presses. Measures whether she agrees — catches confidently-wrong classes.

**Stage 3 — automatic.** Where confidence is above a threshold derived from Stage 1 data, the
bot hangs up (`/calls/hangup` by line number) and sets the outcome itself; below it, the
trainee decides. Trigger throughout is the `CALL_NEW` webhook (already arriving), never
polling — this both removes the race and stays inside the API rate limits.

**What this delivers:** the trainee presses 📞 and nothing else. She still HEARS the ringing
and the announcement (that cannot be removed — no transfer API), but she answers nothing,
hangs up nothing, and picks no outcome.

**Cost:** ~$60/month Gemini + 20 UAH/month for one PRO listener line. Server already ours.

**Side benefit worth naming:** the listener hears **all** calls, including the 95 % that are
never answered and therefore have **no Unitalk recording**. That is a corpus the `call-eval`
phase (`2026-07-05-call-eval-design.md`, stage 0) cannot collect by itself, since `link` exists
only for `ANSWER` calls. Related but a separate goal — do not merge the two phases.

## 9. Risks

- **A wrong class archives a live woman.** The reason Stage 1 is blind and long, and the
  threshold comes from data rather than taste.
- **The listener is a single point of failure.** If its registration drops we silently stop
  hearing. It needs a health check (the §6 oracle) and an alert.
- **One registration per line** — never point the daemon at a working trainee's line.
- **`api/history/get` is undocumented** and the 🔄 button already depends on it.
- **Rate limits** — 30 requests / 10 s is easy to breach with per-call retries.

## 10. Also observed (not part of this phase)

- **2.7 % of calls bypass the bot** — 14 of 525 in 3 h had no `meta`, i.e. the trainee dialled
  by hand in the Web Dialer. Those calls are invisible to the bot's statistics entirely.
- **Nigora ends 40 % of her calls within 3 seconds; Sevinch 1 %.** A tenfold difference on the
  same number pool. Some of those women may simply not have reached the phone yet. Worth
  looking into as a sales question, separate from this phase.
