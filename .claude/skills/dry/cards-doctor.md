# dry cards — apps/doctor zone

## Contents
- `apps.doctor.services.analysis_categories` — the ONE medical grouping of analysis slots
- `apps.doctor.services.delivery` — delivery composition + the ONE delivered-file name

### apps.doctor.services.analysis_categories
`apps/doctor/services/analysis_categories.py`
**Card scope:** paths `apps/doctor/services/analysis_categories.py` · verified `c60434a7`
- **Use when:** anything needs analyses grouped under medical headings (blood and
  urine, hormones, PCR, …) — `AnalysisCategory` (10 + `OTHER`),
  `CATEGORY_BY_SLOT` (all 30 analysis slot ids of the three programs),
  `CATEGORY_ORDER` (the owner's reading order, `OTHER` last) and
  `category_of(slot_id)`. Authored for the doctor's delivery summary
  (fix-4 F2-55 supplement 2); it is the only such map in the repo.
- **Extension points:** a new panel slot → one `CATEGORY_BY_SLOT` row. The
  drift-lock `tests/apps/doctor/services/test_analysis_categories.py` walks every
  `PANEL_ITEMS` entry of every program and fails on an unmapped id, so the map
  cannot silently fall behind the panels.
- **NOT for / do not merge with:** `apps/lab`'s `PanelItem` — it carries NO
  category, which is why this map exists; and `apps/doctor` may not import
  `apps/lab` (architecture.md), so the map stays doctor-side and is keyed by the
  slot id that crosses the `libs/lab_link` seam. The RU/UZ heading TITLES live in
  `DoctorBoardTemplates.analysis_category` (templates own user-facing text).
- **Example:** `category_of("tsh") is AnalysisCategory.HORMONES`.

### apps.doctor.services.delivery
`apps/doctor/services/delivery.py`
**Card scope:** paths `apps/doctor/services/delivery.py` · verified `ab0e06d6`
- **Use when:** composing or sending a doctor package. `compose_delivery(cs)` is
  the pure composer (one ultrasound message, one analyses message, the
  questionnaire album, an optional text supplement);
  `DoctorDeliveryService.deliver` posts them through the board's single seam.
- **Extension points:** `panel_filename(label_ru, kind, *, index=1, paged=False)`
  — the ONE name a delivered file wears (fix-4 F2-55 supplement 2: one naming source for
  the checklist, the files and the summaries). It takes the panel position's
  `label_ru` — the same string the checklist prints — sanitizes the
  filesystem-unsafe set and appends `.pdf`/`.jpg`/`.mp4` by the file's TRUE kind;
  `paged=True` gives a document slot's page form, `index>1` a slot's second file,
  so names stay unique inside one album. `_FILE_EXT` maps kind → extension.
  `_resolve` is the per-kind fetch dispatch (document / photo / video).
- **NOT for / do not merge with:** the lab's intake filenames (the lab stores what
  the partner sent) and topic/card TITLES (`libs.telegram.board_card`). A name
  reaches Telegram ONLY through `board_service.py::_media_source`
  (`FSInputFile(upload_path, filename=…)`) — a `file_id` cannot be renamed, so a
  renamed file is always a fresh upload.
- **Example:** an analysis blank filling the CBC+ESR position is delivered as
  `{label_ru}.pdf`, the same words its checklist line shows.
