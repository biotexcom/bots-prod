---
name: potential-pipeline-guide
description: Use for the big picture of the Potential pipeline — what it is, the three programs, how a woman moves from first contact to her departure flight, the two hard rules, terminal outcomes, and the manager behaviour rules. Routes to the deeper per-screen skills.
---

# Potential Pipeline — Business Guide

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis, popups.
> NO code, NO variable names, NO database columns, NO programming terms.
> Every rule must be understandable by a non-technical person looking at the Telegram screen.

## Purpose

The Potential pipeline manages women who want to join a clinic program. A manager guides each woman from first contact, through the medical checks, to her departure flight. This guide is the map; the per-screen skills hold the button-by-button detail and the exact wording — open them when a question is about one specific screen.

## The funnel at a glance

```
entry → 🔖 Other (optional wait) → 🌙 Period → 💊 COC → 🧪 Analyses (program chosen here)
        → 🥼 Doctor 1 → 🤒 Treatment (only if needed) → 🥼🥼 Doctor 2 (donor check, only ≤ 31)
        → 💉 DIF → ✈️ Flight (= joined the program)
```

Most women (about 90%) walk this path in order. The steps are independent (see "The two hard rules"), so a manager can act out of order when a medical reason calls for it — but that is the exception, not the norm.

## The three programs

A woman is in exactly one program, and it is **chosen at the 🧪 Analyses step** (not at entry):

- **Surrogate** — carries for intended parents. No age limit from the program itself.
- **Donor** — donates eggs only.
- **Surrogate + donor** — both at once.

Age rule: the donor part is allowed only when she is **31 or younger**. So **Donor** and **Surrogate + donor** require age ≤ 31; **Surrogate** has no such limit. When she is older than 31, the donor choices are not offered.

The program can be re-chosen — the **latest choice wins**. The 🥼🥼 Doctor 2 step exists only to confirm the donor part, and only appears for a program that includes donor.

## The medical steps (what each one is)

- **🔖 Other** — an optional waiting reason before the medical track starts (she wants to consult her husband, ask her mother, attend a wedding). Wait it out, then begin.
- **🌙 Period** — learn and schedule around her cycle start.
- **💊 COC** — she takes birth-control pills for a course (commonly about three weeks). Once in a while a doctor extends by one more pack (for example a cyst that may resolve). The tablet-by-tablet specifics a doctor mentions (which tablet to start analyses or injections around) are **medical guidance from the clinic, not rules the bot enforces** — the bot only records what the manager schedules.
- **🧪 Analyses** — she submits blood tests. The program is chosen here.
- **🥼 Doctor 1** — reviews the analyses and gives a verdict: suitable, needs light treatment first, or not suitable.
- **🤒 Treatment** — a short course (often one to two months) when Doctor 1 asked for it. After it she usually re-submits analyses.
- **🥼🥼 Doctor 2** — confirms only whether she can be a donor. Relevant only when the program includes donor and she is ≤ 31. Nothing else is decided here.
- **💉 DIF** — the injection step on the way to the flight.
- **✈️ Flight** — she flies out. A positive flight close means she **joined the program** — the pipeline is complete.

## The two hard rules

Every action is independent — the bot lets a manager schedule steps in any order for the rare medical exception. There are only **two** hard blocks:

1. **Doctor 1 rejection = a global stop.** When the first doctor rejects her, everything still open closes at once and the only way forward is the archive. She is out of the program.
2. **🔖 Other is exclusive** — while an "Other" wait is open, the medical steps do not run in parallel with it; finish or cancel the wait first.

**A Doctor 2 (donor) rejection is NOT a stop.** It closes only the donor part — she stays a **Surrogate** and continues toward the flight. Only Doctor 1 can end the whole journey.

## Terminal outcomes

A woman leaves the pipeline in one of four ways:

- **✈️ Flight (joined)** — the success outcome; she is now in the program.
- **🗑 Archive (blacklist)** — for a serious breach of the agreement or program rules. **Every archive must be discussed with management first.**
- **↩️ Return to calling** — she goes back to the calling queue (not ready, hard to reach, a long treatment ahead). Always with a written reason.
- **🔄 Reassign** — handed to another manager. This is a transfer, not a loss — she stays in the system under the new manager.

## Idle and "don't chase"

- A woman who truly wants the program will come along, immediately or over time. **Do not push.**
- If she resists, goes quiet, or simply does not click with you — send her back to the calling queue with a clear reason, or reassign her to a colleague. Personalities not matching is normal, not a failure.
- When she has finished a step and nothing new is scheduled, she is **idle** — waiting for the manager to assign the next action. Idle is a signal to act, not to forget.
- A treatment of six months or more — return her to the calling queue. Another woman can be reached meanwhile; this one may recover by then, or may not. Do not hold the spot.
- Many exceptions for one woman is itself a signal that something is wrong — reconsider whether she belongs in the calling queue.

## The Anketa gate

The medical track opens only after her **Anketa** (the form about her) is complete. Until the form is filled in, the steps above are not available. See the **webapp-form** skill for what the form asks and how it is filled.

## Re-entry

A woman who was returned to calling or archived can come back later. When she does, she **starts fresh** — a new cycle from entry. Her earlier actions are not carried over; the manager works only the cycle in which she is assigned this time.

## Button colours (brief)

On a card a button is roughly: 🔵 available to press, 🟢 the active step right now, 🔴 blocked. The exact colour-by-colour meaning per screen lives in the **potential-main-card-buttons** skill — open it for the precise rules.

## Where to go deeper

This guide routes; it never repeats the screen detail. For specifics open:

- **potential-track-a** — 🌙 Period and 💊 COC.
- **potential-track-b** — 🧪 Analyses, 🥼 Doctor 1, 🤒 Treatment, 🥼🥼 Doctor 2.
- **potential-track-c** — 🔖 Other.
- **potential-track-d** — 💉 DIF and ✈️ Flight.
- **potential-terminal** — 🗑 Archive, ↩️ Return to calling, 🔄 Reassign.
- **potential-main-card-buttons** — the button colours and what each press does.
- **webapp-form** — the Anketa.
