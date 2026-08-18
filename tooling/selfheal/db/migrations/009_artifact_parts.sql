-- selfheal-f7a A3.2: a part file is a registry row of its own, owned by the
-- head whose SKILL.md it hangs from. Kubernetes owner references, minus the
-- FK cascade: registry rows are soft-invalidated (`invalid_at`), never
-- DELETEd, so an ON DELETE CASCADE would read as done and never fire. The
-- cascade lives in seed_estate.sweep_vanished instead.

ALTER TABLE artifacts ADD COLUMN parent_id bigint REFERENCES artifacts (id);
CREATE INDEX idx_artifacts_parent ON artifacts (parent_id)
    WHERE parent_id IS NOT NULL;
