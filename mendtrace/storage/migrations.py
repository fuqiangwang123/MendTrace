"""Immutable ordered migrations. Append versions rather than editing released SQL."""
import hashlib

TASK_STATES = ('created', 'preparing', 'ready', 'running', 'verifying', 'verified', 'blocked', 'failed', 'stopped', 'cancelled')
ACTION_STATES = ('planned', 'running', 'succeeded', 'failed', 'denied', 'timed_out', 'cancelled', 'unknown')

BASE_SCHEMA = (
    """CREATE TABLE repositories (
        id TEXT PRIMARY KEY, source_identity TEXT NOT NULL, baseline_refs TEXT NOT NULL)""",
    f"""CREATE TABLE tasks (
        id TEXT PRIMARY KEY, repository_id TEXT NOT NULL REFERENCES repositories(id),
        current_version INTEGER NOT NULL CHECK(current_version > 0),
        row_version INTEGER NOT NULL DEFAULT 0 CHECK(row_version >= 0),
        state TEXT NOT NULL CHECK(state IN {TASK_STATES}), stop_reason TEXT,
        cancel_requested INTEGER NOT NULL DEFAULT 0 CHECK(cancel_requested IN (0,1)),
        created_at REAL NOT NULL, updated_at REAL NOT NULL,
        FOREIGN KEY(id,current_version) REFERENCES task_versions(task_id,version) DEFERRABLE INITIALLY DEFERRED)""",
    """CREATE TABLE task_versions (
        task_id TEXT NOT NULL REFERENCES tasks(id), version INTEGER NOT NULL CHECK(version > 0),
        spec_json TEXT NOT NULL, spec_hash TEXT NOT NULL CHECK(length(spec_hash)=64),
        PRIMARY KEY(task_id,version))""",
    f"""CREATE TABLE actions (
        id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), tool_call_id TEXT NOT NULL,
        ordinal INTEGER NOT NULL CHECK(ordinal >= 0), state TEXT NOT NULL CHECK(state IN {ACTION_STATES}),
        args_hash TEXT NOT NULL, before_hash TEXT, after_hash TEXT, result_json TEXT,
        created_at REAL NOT NULL, updated_at REAL NOT NULL,
        UNIQUE(task_id,tool_call_id), UNIQUE(task_id,ordinal))""",
    """CREATE TABLE execution_leases (
        task_id TEXT PRIMARY KEY REFERENCES tasks(id), owner TEXT NOT NULL,
        generation INTEGER NOT NULL CHECK(generation > 0), heartbeat REAL NOT NULL, expires_at REAL NOT NULL,
        CHECK(expires_at >= heartbeat))""",
    """CREATE TABLE approval_requests (
        id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), operation_hash TEXT NOT NULL,
        policy_version TEXT NOT NULL, scope TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('pending','approved','denied','expired','cancelled')))""",
    """CREATE TABLE approval_decisions (
        request_id TEXT PRIMARY KEY REFERENCES approval_requests(id),
        decision TEXT NOT NULL CHECK(decision IN ('approved','denied')), scope TEXT NOT NULL, confirmed_at REAL NOT NULL)""",
    """CREATE TABLE session_links (
        task_id TEXT NOT NULL REFERENCES tasks(id), session_id TEXT NOT NULL,
        PRIMARY KEY(task_id,session_id))""",
)
EVIDENCE_SCHEMA = (
    """CREATE TABLE events (
        task_id TEXT NOT NULL REFERENCES tasks(id), sequence INTEGER NOT NULL CHECK(sequence > 0),
        schema_version INTEGER NOT NULL CHECK(schema_version=1), type TEXT NOT NULL, at REAL NOT NULL,
        action_id TEXT REFERENCES actions(id), run_id TEXT, session_id TEXT, tool_call_id TEXT, parent_id TEXT,
        payload_json TEXT NOT NULL CHECK(length(payload_json)<=65536), PRIMARY KEY(task_id,sequence))""",
    """CREATE TABLE artifacts (
        id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), action_id TEXT REFERENCES actions(id),
        relative_path TEXT NOT NULL UNIQUE, sha256 TEXT NOT NULL CHECK(length(sha256)=64),
        bytes INTEGER NOT NULL CHECK(bytes>=0), media_type TEXT NOT NULL, complete INTEGER NOT NULL CHECK(complete IN (0,1)),
        observed_bytes INTEGER NOT NULL CHECK(observed_bytes>=0), preview TEXT NOT NULL,
        preview_truncated INTEGER NOT NULL CHECK(preview_truncated IN (0,1)), error TEXT, created_at REAL NOT NULL)""",
    """CREATE TABLE artifact_reservations (
        id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), reserved_bytes INTEGER NOT NULL CHECK(reserved_bytes>=0),
        created_at REAL NOT NULL)""",
)
MODEL_SCHEMA = (
    """CREATE TABLE budget_usage (
        task_id TEXT PRIMARY KEY REFERENCES tasks(id), limits_json TEXT NOT NULL, prices_json TEXT NOT NULL,
        started_at REAL NOT NULL, rounds INTEGER NOT NULL CHECK(rounds>=0), stop_reason TEXT)""",
    """CREATE TABLE llm_attempts (
        id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), purpose TEXT NOT NULL, model TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('reserved','running','succeeded','failed','unknown','cancelled','released')),
        estimated_input INTEGER NOT NULL CHECK(estimated_input>=0), output_reserved INTEGER NOT NULL CHECK(output_reserved>0),
        reserved_cost REAL, started_at REAL NOT NULL, finished_at REAL, prompt_tokens INTEGER, completion_tokens INTEGER,
        usage_known INTEGER NOT NULL CHECK(usage_known IN (0,1)), duration_ms REAL, cost REAL, error TEXT)""",
)
PROFILE_SCHEMA = (
    """CREATE TABLE task_profiles (
        task_id TEXT NOT NULL REFERENCES tasks(id), kind TEXT NOT NULL CHECK(kind IN ('execution','verification')),
        profile_id TEXT NOT NULL, profile_json TEXT NOT NULL, sha256 TEXT NOT NULL CHECK(length(sha256)=64),
        created_at REAL NOT NULL, PRIMARY KEY(task_id,kind))""",
)
RESOURCE_SCHEMA = (
    """CREATE TABLE execution_resources (
        id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), action_id TEXT NOT NULL UNIQUE REFERENCES actions(id),
        lease_owner TEXT NOT NULL, generation INTEGER NOT NULL CHECK(generation>0), owner_token TEXT NOT NULL,
        container_name TEXT NOT NULL UNIQUE, container_id TEXT UNIQUE, profile_hash TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('planned','created','running','stopped','removed','unknown')),
        operation_json TEXT NOT NULL, inspection_json TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL)""",
)
VERIFICATION_SCHEMA = (
    """CREATE TABLE verification_profiles (
        task_id TEXT PRIMARY KEY REFERENCES tasks(id), profile_json TEXT NOT NULL, sha256 TEXT NOT NULL,
        created_at REAL NOT NULL)""",
    """CREATE TABLE verifications (
        id TEXT PRIMARY KEY, task_id TEXT NOT NULL REFERENCES tasks(id), action_id TEXT NOT NULL UNIQUE REFERENCES actions(id),
        phase TEXT NOT NULL CHECK(phase IN ('baseline','candidate')), profile_hash TEXT NOT NULL,
        patch_hash TEXT, candidate_hash TEXT NOT NULL, verdict TEXT NOT NULL,
        result_json TEXT NOT NULL, created_at REAL NOT NULL)""",
)
INDEX_SCHEMA = (
    """CREATE TABLE index_files (
        repository_id TEXT NOT NULL, revision TEXT NOT NULL, path TEXT NOT NULL, content_hash TEXT NOT NULL,
        parser_version TEXT NOT NULL, parsed_json TEXT NOT NULL CHECK(length(parsed_json)<=4194304),
        parsed_hash TEXT NOT NULL CHECK(length(parsed_hash)=64),
        PRIMARY KEY(repository_id,revision,path,content_hash,parser_version))""",
    """CREATE TABLE symbols (
        repository_id TEXT NOT NULL, revision TEXT NOT NULL, path TEXT NOT NULL, content_hash TEXT NOT NULL,
        parser_version TEXT NOT NULL, ordinal INTEGER NOT NULL CHECK(ordinal>=0), payload_json TEXT NOT NULL,
        PRIMARY KEY(repository_id,revision,path,content_hash,parser_version,ordinal),
        FOREIGN KEY(repository_id,revision,path,content_hash,parser_version)
            REFERENCES index_files(repository_id,revision,path,content_hash,parser_version) ON DELETE CASCADE)""",
    """CREATE TABLE index_manifests (
        task_id TEXT NOT NULL REFERENCES tasks(id), input_hash TEXT NOT NULL, repository_id TEXT NOT NULL,
        revision TEXT NOT NULL, parser_version TEXT NOT NULL, files_json TEXT NOT NULL,
        manifest_hash TEXT NOT NULL CHECK(length(manifest_hash)=64), PRIMARY KEY(task_id,input_hash))""",
    """CREATE TABLE index_members (
        task_id TEXT NOT NULL, input_hash TEXT NOT NULL, repository_id TEXT NOT NULL, revision TEXT NOT NULL,
        path TEXT NOT NULL, content_hash TEXT NOT NULL, parser_version TEXT NOT NULL,
        PRIMARY KEY(task_id,input_hash,path),
        UNIQUE(repository_id,revision,path,content_hash,parser_version,task_id,input_hash),
        FOREIGN KEY(task_id,input_hash) REFERENCES index_manifests(task_id,input_hash) ON DELETE CASCADE,
        FOREIGN KEY(repository_id,revision,path,content_hash,parser_version)
            REFERENCES index_files(repository_id,revision,path,content_hash,parser_version) ON DELETE CASCADE)""",
)
MEMORY_SCHEMA = (
    """CREATE TABLE memory_entries (
        id TEXT PRIMARY KEY, repository_id TEXT NOT NULL REFERENCES repositories(id),
        version_scope TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('proposed','confirmed','disabled','expired','deleted')),
        expires_at REAL, current_revision INTEGER NOT NULL CHECK(current_revision>0))""",
    """CREATE TABLE memory_revisions (
        entry_id TEXT NOT NULL REFERENCES memory_entries(id), revision INTEGER NOT NULL CHECK(revision>0),
        content TEXT, content_hash TEXT NOT NULL, source_task TEXT REFERENCES tasks(id),
        evidence_refs TEXT NOT NULL, confirmed_at REAL, created_at REAL NOT NULL,
        PRIMARY KEY(entry_id,revision))""",
)
MIGRATIONS = ((1, BASE_SCHEMA), (2, EVIDENCE_SCHEMA), (3, MODEL_SCHEMA), (4, PROFILE_SCHEMA), (5, RESOURCE_SCHEMA), (6, VERIFICATION_SCHEMA), (7, INDEX_SCHEMA), (8, MEMORY_SCHEMA))


def checksum(statements):
    return hashlib.sha256("\n".join(statements).encode("utf-8")).hexdigest()
