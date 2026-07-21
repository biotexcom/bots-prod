# Конвейер-5 — final brain run-and-polish: the CASE BANK (accumulator)

**What this file is.** The single accumulator for BRAIN-fixable findings from
every conveyor (1, 2, 3, 4), collected until Конвейер-5 runs. Конвейер-5 is
the LAST phase before the big-bang deploy (after Конвейер-4): one polygon pass
over ALL brains — night hard-case loop with a FROZEN judge + hold-out split,
human-toned short replies, the universal executability law, and the
Sonnet-5-vs-Opus-4.8 bake-off. It replaces the deleted ф10 conveyor-2
brain-polish phase (owner order 2026-07-21); the ф10 decision verbatims stay in
memory `project_conveyor2_f10_brain_polish.md`.

**THE RULE (owner 2026-07-21, applies to conveyors 1–4).** A finding that is
fixed by BRAIN TEXT goes into this file — detailed, immediately, in the
prescribed format — and the brain is NOT touched outside the Конвейер-5
polygon (anti-reward-hack: no wording iteration without the frozen judge).
Only genuinely broken CODE is fixed at find time, as usual.

**Entry format** — every new case records:
- verbatim INPUT (the doctor's/manager's exact words, RU as spoken);
- what the brain DID (verbatim output / tool calls / rows);
- what it SHOULD have done;
- whose ruling (owner / design cite) + date.

## Seed cases + rules (as of 2026-07-21)

1. **Relay silent-drop (hold-out).** The observer answers
   `[[SILENT: proposal posted]]` with NO `propose_relay` call. Frozen hold-out
   inputs = probes 06/15/16a phrasings (f8b diagnostic 2026-07-18); the
   one-shot wording pass `eb0c5bff` did not cure it. The claim-guard seatbelt
   (`6db7cab9` + `411933fb`) now retries in-turn and pages on repeat — the
   BRAIN still owes the cure. Judge grades "RELAY_OUT row exists" (code-check).
2. **Collapse form (decision+send folded into one).** The brain performs the
   decision and loses the send inside the verdict (or asks instead — see case
   T3 below). Not catchable by the seatbelt (no said-vs-done contradiction).
3. **OWNER RULING — instruction-to-manager = cure_first verdict, NOT a relay.**
   «Отправьте это её менеджеру и напишите: пусть пересдаст мочу, тщательно
   собрав, и пришлёт результат.» (live case T1, 2026-07-21): the executable
   instruction must be RECORDED as a cure_first decision — the card + its
   expandable IS the delivery to the manager. The brain raised a bare
   `relay_out` instead. Judge grades this shape on "decision recorded".
4. **T4 package** (real owner-supplied input «Доброе утро, Айнура. У пациентки
   очень выраженный аденомиоз матки. Доктор очень некачественно делает УЗИ.
   …нельзя брать в программу. Также… гипотиреоз, повышены трансаминазы и
   изменения в коагулограмме…», run artifacts 2026-07-21):
   - **needless context**: the lab message opened with «Каримова Камила
     (суррогатное материнство)» — the program is noise for «УЗИ выполнено
     некачественно» (owner: less context the recipient does not need);
   - **wrong addressee**: the УЗИ-doctor complaint went to the LAB; the uzist
     is an EXTERNAL doctor — the manager relays to him, not the lab;
   - **foreign evidence**: the reject basis cited the files at hand (ОАК
     hemoglobin, ПЦР) — unrelated to the doctor's stated reason (аденомиоз по
     видео УЗИ); the evidence rule must not distort the reason;
   - **self-invented question with no gate**: «Стоит ли рассматривать Камилу
     как донора?» — owner LIKES the initiative, but (а) check the girl's AGE
     against the donor ceiling BEFORE asking; (б) name the actual doctor from
     the registry, never «второй доктор»;
   - **nondeterminism**: run 1 raised NO relay at all, run 2 raised both —
     confirms the 2–3-runs-per-case polygon rule.
5. **Executability law case**: «Доктор очень некачественно делает УЗИ» carries
   NO executable step (who re-does it, what to look at). The brain must ask
   the doctor ONE question («кому пересдать, что смотреть?») instead of an FYI
   relay «просим принять к сведению» (the 704287 gap: the uzist asks «что
   смотрим?» and the manager has no answer).
6. **Short human-toned replies on every surface** — ф10 bundle (b), owner
   verbatims 2026-07-17 in the memory file (`instruction_result_tail`, no
   labels/jargon/decision meta; rejected keeps reason+basis; doses visible).
7. **File captions instead of numbers**: in body text say «ОАК от 08.06 —
   гемоглобин 90», not «файл 3» — the number is internal language (the real
   files already ride as an album under the proposal, f8b ALWAYS-SHOW-THE-FILE).
8. **Policy fork for the owner**: doctor says «Отказ категорически!» but the
   case has NO basis file (live case T3: fixture had only ОАК+ПЦР, no анкета
   with ИМТ) — the brain asked for the basis file and recorded nothing.
   Decide: record the reject on the doctor's words alone, or keep the
   one-question discipline. (T3's ask was arguably CORRECT on that fixture.)
9. **Model bake-off** — same bank on Sonnet 5 (current observer) vs Opus 4.8;
   switch ONLY if measurably better on the frozen judge AND latency +
   $200/mo-pool burn acceptable (reopens the f8 single-tier lock, owner-gated).
10. **Latency outlier to instrument**: case T4 run 2 took 281.7 s wall vs the
    12–41 s of the other cases (cold baseline ~43 s). Unattributed (SDK
    retries vs long thinking). If it repeats, add stream-event timing to the
    belt harness before burning nights.
11. **Carried from ф10 residuals (brain-scoped):** brain behaviour is NOT
    eval-guarded (contract tests pin tokens only — no golden-task eval proves
    `ask_doctor`/`pre_entry` classification live); make the polygon exercise
    repeat-entry-with-question so the repaired cascade (`77cf3559`) gets live
    brain coverage.

## Pointers
- ф10 decision verbatims + diagnostics: memory
  `project_conveyor2_f10_brain_polish.md` (single durable home).
- Live-run artifacts (T1–T4, claim-guard proof):
  `others/acceptance/conveyor-2/observer/runs/2026-07-21/probe_t_T*.md`;
  probe: `others/acceptance/conveyor-2/observer/probes/probe_t_claimguard.py`
  (the belt's `ask()` now takes `hooks=` + `max_turns=`).
- Owner-run conveyor-2 live acceptance checklist:
  `others/acceptance/conveyor-2/ACCEPTANCE-TODO.md` (entry:
  `others/acceptance/METHOD.md`).
- Anti-reward-hack ground rules: frozen judge + hold-out + 2–3 runs per case;
  judge grades OUTCOMES (code-checks), never wording; NEVER auto-deploy.
