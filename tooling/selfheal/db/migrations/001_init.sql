-- selfheal 001: six core tables (design D25). UTC end-to-end (timestamptz).
-- Stable core columns + jsonb meta; extension = new key, no migration.
CREATE TABLE artifacts (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    path text NOT NULL,
    world text NOT NULL CHECK (world IN ('dev', 'prod')),
    kind text NOT NULL CHECK (kind IN
        ('brain', 'rule', 'skill', 'command', 'hook', 'package', 'memory')),
    category text,
    subject text,
    verified_version text,
    verified_at timestamptz,
    truth_sources jsonb NOT NULL DEFAULT '[]',
    rot_speed text CHECK (rot_speed IN ('fast', 'medium', 'slow')),
    rot_ttl_days integer,
    has_guard boolean NOT NULL DEFAULT false,
    has_battery boolean NOT NULL DEFAULT false,
    has_probe_bank boolean NOT NULL DEFAULT false,
    importance text NOT NULL DEFAULT 'normal'
        CHECK (importance IN ('critical', 'normal')),
    owner_pinned boolean NOT NULL DEFAULT false,
    invocations bigint NOT NULL DEFAULT 0,
    last_used_at timestamptz,
    valid_from timestamptz NOT NULL DEFAULT now(),
    invalid_at timestamptz,
    meta jsonb NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX idx_artifacts_live_path
    ON artifacts (path) WHERE invalid_at IS NULL;
CREATE INDEX idx_artifacts_kind ON artifacts (kind);

CREATE TABLE runs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_type text NOT NULL,
    triggered_by text NOT NULL,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'running' CHECK (status IN
        ('running', 'completed', 'failed', 'timeout', 'budget_stop')),
    session_id text,
    planned integer,
    done integer,
    skipped integer,
    limit_hit text CHECK (limit_hit IN ('time', 'budget', 'attempts')),
    tokens bigint,
    cost_usd numeric,
    transcript_path text,
    meta jsonb NOT NULL DEFAULT '{}'
);

CREATE TABLE repairs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    artifact_id bigint REFERENCES artifacts (id),
    found_at timestamptz NOT NULL DEFAULT now(),
    found_by text NOT NULL CHECK (found_by IN
        ('collision', 'self_review', 'checker', 'owner')),
    repair_class text,
    provenance text NOT NULL DEFAULT 'own_session' CHECK (provenance IN
        ('owner', 'own_session', 'third_party_text')),
    red_evidence text,
    source_session jsonb,
    probe text,
    action text,
    commit_sha text,
    edits jsonb,
    attempts integer NOT NULL DEFAULT 0,
    verifier_model text,
    verdict text,
    green_tier text CHECK (green_tier IN ('fact', 'model_opinion')),
    provisional_until_uses integer,
    status text NOT NULL DEFAULT 'open' CHECK (status IN
        ('open', 'fixed', 'owner_reviewed', 'reverted', 'waiting',
         'proposal')),
    outcome text CHECK (outcome IN ('holding', 'recurred')),
    tokens bigint,
    cost_usd numeric,
    run_id bigint REFERENCES runs (id),
    meta jsonb NOT NULL DEFAULT '{}',
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_repairs_status ON repairs (status);
CREATE INDEX idx_repairs_artifact ON repairs (artifact_id);
CREATE INDEX idx_repairs_run ON repairs (run_id);
CREATE INDEX idx_repairs_found_at ON repairs (found_at);
CREATE UNIQUE INDEX idx_repairs_seed_key
    ON repairs ((meta ->> 'seed_key')) WHERE meta ? 'seed_key';

CREATE TABLE package_updates (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    package text NOT NULL,
    from_version text,
    to_version text,
    from_sha text,
    to_sha text,
    verified_by text,
    outcome text CHECK (outcome IN ('held', 'rolled_back')),
    happened_at timestamptz NOT NULL DEFAULT now(),
    run_id bigint REFERENCES runs (id),
    meta jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX idx_package_updates_run ON package_updates (run_id);
CREATE INDEX idx_package_updates_package ON package_updates (package);

CREATE TABLE metrics (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    scope text NOT NULL,
    name text NOT NULL,
    value numeric,
    meta jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX idx_metrics_name_at ON metrics (name, recorded_at);

CREATE TABLE state (
    key text PRIMARY KEY,
    value text NOT NULL,
    reason text,
    changed_by text,
    changed_at timestamptz NOT NULL DEFAULT now(),
    meta jsonb NOT NULL DEFAULT '{}'
);
