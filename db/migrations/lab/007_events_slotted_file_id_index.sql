-- fix-2b §4.3: the cross-contact duplicate guard probes lab_events by the
-- slotted file id (payload->>'file_id'). Partial B-tree EXPRESSION index —
-- the query must repeat the exact expression (postgres-patterns §16 + the
-- expression-index rule). DDL proven on a live PG 2026-07-08 (rolled back).
CREATE INDEX IF NOT EXISTS idx_lab_events_slotted_file_id
    ON call_bot.lab_events ((payload->>'file_id'))
    WHERE event_type = 'analysis_slotted';
