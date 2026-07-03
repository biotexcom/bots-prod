"""Conduit total-capture — the files table (FileRecord + FilesRepository) and
the code-driven FileCaptureService that writes one row + one GCS blob per
inbound file, unconditionally, before the model runs (foundation §10)."""
