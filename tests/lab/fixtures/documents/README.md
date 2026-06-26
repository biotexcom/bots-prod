# Lab document regression bank (design §7)

A growing set of real + synthetic documents the lab-operator intake must handle.
Every caught misread becomes a permanent case here.

## How it is used

- The **default** test suite (`pytest tests/lab`) MOCKS `DocumentReaderService`
  with canned `DocumentFacts` — it never reads these files, never calls Opus.
- The **opt-in** vision suite (`pytest -m vision tests/lab`) runs the REAL Opus
  reader over the files in this directory. It hits the $200/mo Agent-SDK pool and
  is excluded from every default run (`-m 'not vision'` in `pyproject.toml`).
- `scripts/probe_lab_document_reader.py <path>` reads one file ad-hoc and prints
  the structured extraction + the would-be freshness/deviations.

## What to add

Drop image (`.png` / `.jpg`) or `.pdf` files here. Sources (owner-confirmed):

- **Web-gathered synthetic** — blank analysis-form templates, multilingual forms,
  deliberately blurry / rotated / wrong-doc / stale-dated, receipts / selfies (the
  "not a form" path). **NO real third-party PII pulled from the web.**
- **Real anonymized phone-photos** (owner adds a handful) — the true distribution.

After adding a case, run `pytest -m vision tests/lab` and sample the probe; check
the Usage "Agent SDK" line after a loop. Sample, don't replay everything.
