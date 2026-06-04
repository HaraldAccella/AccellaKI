CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS memory_items (
    id varchar(36) PRIMARY KEY,
    source_key varchar(128) UNIQUE,
    department varchar(64) NOT NULL,
    memory_type varchar(64) NOT NULL DEFAULT 'knowledge_note',
    statement text NOT NULL,
    status varchar(32) NOT NULL DEFAULT 'candidate',
    visibility varchar(32) NOT NULL DEFAULT 'department',
    confidence double precision NOT NULL DEFAULT 0.7,
    tags jsonb NOT NULL DEFAULT '[]'::jsonb,
    source_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    approved_by varchar(255),
    valid_from timestamptz,
    valid_to timestamptz,
    superseded_by varchar(36),
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    embedding vector(768)
);

CREATE TABLE IF NOT EXISTS support_cases (
    id varchar(36) PRIMARY KEY,
    source_key varchar(128) UNIQUE,
    case_id_hash varchar(128) NOT NULL,
    department varchar(64) NOT NULL,
    product_area varchar(255),
    environment text,
    symptoms text,
    root_cause text,
    resolution text,
    verification text,
    status varchar(32) NOT NULL DEFAULT 'resolved',
    source_refs jsonb NOT NULL DEFAULT '[]'::jsonb,
    resolved_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    embedding vector(768)
);

CREATE TABLE IF NOT EXISTS memory_flags (
    id varchar(36) PRIMARY KEY,
    memory_id varchar(36) NOT NULL REFERENCES memory_items(id),
    reason varchar(128) NOT NULL,
    details text,
    created_by varchar(255),
    status varchar(32) NOT NULL DEFAULT 'open',
    created_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    id varchar(36) PRIMARY KEY,
    actor varchar(255) NOT NULL,
    action varchar(128) NOT NULL,
    resource_type varchar(128) NOT NULL,
    resource_id varchar(128),
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_memory_items_department_status ON memory_items(department, status);
CREATE INDEX IF NOT EXISTS ix_support_cases_department_status ON support_cases(department, status);
CREATE INDEX IF NOT EXISTS ix_memory_flags_memory_id ON memory_flags(memory_id);
CREATE INDEX IF NOT EXISTS ix_audit_log_action ON audit_log(action);
