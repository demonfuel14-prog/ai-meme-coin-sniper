from __future__ import annotations

from python.champion_promotion_contract import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED,
    AUTOMATIC_ROLLBACK_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    ROLLBACK_REQUIRES_MANUAL_APPROVAL,
    UNATTENDED_PROMOTION_ALLOWED,
)


EXPERIMENT_DATABASE_CONTRACT_VERSION = "experiment_database_contract_v1"
EXPERIMENT_DATABASE_SCHEMA_VERSION = 1
EXPERIMENT_DATABASE_FILENAME = "experiment_database.sqlite3"
EXPERIMENT_DATABASE_MODE = "historical_read_model"

SOURCE_HISTORIES_REMAIN_AUTHORITATIVE = True
EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY = False
EXPERIMENT_DATABASE_CAN_PROMOTE_CHAMPION = False
EXPERIMENT_DATABASE_CAN_ROLLBACK_CHAMPION = False
EXPERIMENT_DATABASE_CAN_EXECUTE_REAL_MONEY = False


SOURCE_KINDS = frozenset(
    {
        "proposal_lifecycle",
        "active_challenger_state",
        "completed_experiment",
        "experiment_observation",
        "experiment_result",
        "experiment_paper_history",
        "learning_evaluation",
        "canonical_champion",
        "promotion_audit",
        "promotion_recovery",
        "rollback_snapshot",
        "rollback_audit",
        "rollback_recovery",
    }
)


NORMALIZED_TABLES = (
    "experiment_database_metadata",
    "source_records",
    "proposal_records",
    "experiment_records",
    "observation_records",
    "learning_records",
    "champion_snapshot_records",
    "promotion_records",
    "rollback_snapshot_records",
    "rollback_records",
)


PROVENANCE_REQUIRED_TABLES = NORMALIZED_TABLES[2:]


EXPERIMENT_DATABASE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS experiment_database_metadata (
    metadata_key TEXT PRIMARY KEY,
    metadata_value TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS source_records (
    source_record_id TEXT PRIMARY KEY,
    source_kind TEXT NOT NULL,
    source_locator TEXT NOT NULL,
    source_record_key TEXT NOT NULL,
    source_hash TEXT NOT NULL CHECK(length(source_hash) = 64),
    payload_json TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    UNIQUE(
        source_kind,
        source_locator,
        source_record_key,
        source_hash
    )
);

CREATE INDEX IF NOT EXISTS idx_source_records_kind_locator
ON source_records(source_kind, source_locator);

CREATE TABLE IF NOT EXISTS proposal_records (
    record_id TEXT PRIMARY KEY,
    proposal_id TEXT NOT NULL,
    candidate_id TEXT,
    champion_version TEXT NOT NULL,
    challenger_version TEXT NOT NULL,
    lifecycle_status TEXT NOT NULL,
    test_id TEXT,
    created_at TEXT,
    source_record_id TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    FOREIGN KEY(source_record_id)
        REFERENCES source_records(source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_proposal_records_proposal_id
ON proposal_records(proposal_id);

CREATE INDEX IF NOT EXISTS idx_proposal_records_test_id
ON proposal_records(test_id);

CREATE TABLE IF NOT EXISTS experiment_records (
    record_id TEXT PRIMARY KEY,
    test_id TEXT NOT NULL,
    proposal_id TEXT,
    champion_version TEXT NOT NULL,
    challenger_version TEXT NOT NULL,
    lifecycle_status TEXT NOT NULL,
    decision TEXT,
    started_at TEXT,
    completed_at TEXT,
    champion_parameters_json TEXT NOT NULL,
    challenger_parameters_json TEXT NOT NULL,
    execution_model_json TEXT,
    metrics_json TEXT,
    source_record_id TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    FOREIGN KEY(source_record_id)
        REFERENCES source_records(source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_experiment_records_test_id
ON experiment_records(test_id);

CREATE INDEX IF NOT EXISTS idx_experiment_records_proposal_id
ON experiment_records(proposal_id);

CREATE INDEX IF NOT EXISTS idx_experiment_records_versions
ON experiment_records(champion_version, challenger_version);

CREATE TABLE IF NOT EXISTS observation_records (
    observation_id TEXT PRIMARY KEY,
    test_id TEXT NOT NULL,
    observation_ordinal INTEGER NOT NULL
        CHECK(observation_ordinal >= 0),
    observed_at TEXT,
    token_address TEXT,
    symbol TEXT,
    score REAL,
    champion_passed INTEGER
        CHECK(champion_passed IN (0, 1) OR champion_passed IS NULL),
    challenger_passed INTEGER
        CHECK(challenger_passed IN (0, 1) OR challenger_passed IS NULL),
    agreement INTEGER
        CHECK(agreement IN (0, 1) OR agreement IS NULL),
    source_record_id TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    FOREIGN KEY(source_record_id)
        REFERENCES source_records(source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_observation_records_test_id
ON observation_records(test_id);

CREATE TABLE IF NOT EXISTS learning_records (
    record_id TEXT PRIMARY KEY,
    history_id TEXT NOT NULL,
    proposal_id TEXT,
    champion_version TEXT NOT NULL,
    selection_dataset_fingerprint TEXT,
    result TEXT,
    recorded_at TEXT,
    source_record_id TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    FOREIGN KEY(source_record_id)
        REFERENCES source_records(source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_learning_records_history_id
ON learning_records(history_id);

CREATE INDEX IF NOT EXISTS idx_learning_records_proposal_id
ON learning_records(proposal_id);

CREATE TABLE IF NOT EXISTS champion_snapshot_records (
    record_id TEXT PRIMARY KEY,
    champion_version TEXT NOT NULL,
    parameters_fingerprint TEXT NOT NULL,
    observed_role TEXT NOT NULL,
    observed_at TEXT,
    source_record_id TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    FOREIGN KEY(source_record_id)
        REFERENCES source_records(source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_champion_snapshot_records_version
ON champion_snapshot_records(champion_version);

CREATE TABLE IF NOT EXISTS promotion_records (
    record_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    proposal_id TEXT,
    test_id TEXT,
    from_champion_version TEXT NOT NULL,
    to_champion_version TEXT NOT NULL,
    recorded_at TEXT,
    source_record_id TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    FOREIGN KEY(source_record_id)
        REFERENCES source_records(source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_promotion_records_event_id
ON promotion_records(event_id);

CREATE INDEX IF NOT EXISTS idx_promotion_records_test_id
ON promotion_records(test_id);

CREATE TABLE IF NOT EXISTS rollback_snapshot_records (
    record_id TEXT PRIMARY KEY,
    snapshot_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    proposal_id TEXT,
    test_id TEXT,
    source_champion_version TEXT NOT NULL,
    target_champion_version TEXT NOT NULL,
    created_at TEXT,
    source_record_id TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    FOREIGN KEY(source_record_id)
        REFERENCES source_records(source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_rollback_snapshot_records_snapshot_id
ON rollback_snapshot_records(snapshot_id);

CREATE INDEX IF NOT EXISTS idx_rollback_snapshot_records_test_id
ON rollback_snapshot_records(test_id);

CREATE TABLE IF NOT EXISTS rollback_records (
    record_id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL,
    rollback_request_id TEXT NOT NULL,
    promotion_request_id TEXT NOT NULL,
    snapshot_record_hash TEXT NOT NULL,
    from_champion_version TEXT NOT NULL,
    to_champion_version TEXT NOT NULL,
    recorded_at TEXT,
    source_record_id TEXT NOT NULL UNIQUE,
    payload_json TEXT NOT NULL,
    FOREIGN KEY(source_record_id)
        REFERENCES source_records(source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_rollback_records_event_id
ON rollback_records(event_id);

CREATE INDEX IF NOT EXISTS idx_rollback_records_promotion_request_id
ON rollback_records(promotion_request_id);
"""


def validate_experiment_database_contract() -> dict:
    if EXPERIMENT_DATABASE_CONTRACT_VERSION != "experiment_database_contract_v1":
        raise RuntimeError("Unexpected Experiment Database contract version.")

    if EXPERIMENT_DATABASE_SCHEMA_VERSION != 1:
        raise RuntimeError("Unexpected Experiment Database schema version.")

    if EXPERIMENT_DATABASE_MODE != "historical_read_model":
        raise RuntimeError(
            "Experiment Database must begin as a historical read model."
        )

    if SOURCE_HISTORIES_REMAIN_AUTHORITATIVE is not True:
        raise RuntimeError(
            "Existing histories must remain authoritative."
        )

    if EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY is not False:
        raise RuntimeError(
            "Experiment Database cannot control the Champion plane."
        )

    if EXPERIMENT_DATABASE_CAN_PROMOTE_CHAMPION is not False:
        raise RuntimeError(
            "Experiment Database cannot promote Champion."
        )

    if EXPERIMENT_DATABASE_CAN_ROLLBACK_CHAMPION is not False:
        raise RuntimeError(
            "Experiment Database cannot roll back Champion."
        )

    if EXPERIMENT_DATABASE_CAN_EXECUTE_REAL_MONEY is not False:
        raise RuntimeError(
            "Experiment Database cannot execute real-money trades."
        )

    if AUTOMATIC_CHAMPION_PROMOTION_ALLOWED is not False:
        raise RuntimeError(
            "Automatic Champion promotion must remain disabled."
        )

    if UNATTENDED_PROMOTION_ALLOWED is not False:
        raise RuntimeError(
            "Unattended promotion must remain disabled."
        )

    if REAL_MONEY_EXECUTION_ALLOWED is not False:
        raise RuntimeError(
            "Real-money execution must remain disabled."
        )

    if AUTOMATIC_ROLLBACK_ALLOWED is not False:
        raise RuntimeError(
            "Automatic rollback must remain disabled."
        )

    if ROLLBACK_REQUIRES_MANUAL_APPROVAL is not True:
        raise RuntimeError(
            "Rollback must continue to require manual approval."
        )

    if len(NORMALIZED_TABLES) != len(set(NORMALIZED_TABLES)):
        raise RuntimeError(
            "Experiment Database table names must be unique."
        )

    upper_sql = EXPERIMENT_DATABASE_SCHEMA_SQL.upper()

    for forbidden in (
        "UPDATE ",
        "DELETE ",
        "REPLACE ",
        "DROP TABLE",
    ):
        if forbidden in upper_sql:
            raise RuntimeError(
                f"Forbidden mutating SQL in schema: {forbidden.strip()}"
            )

    return {
        "contract_version": EXPERIMENT_DATABASE_CONTRACT_VERSION,
        "schema_version": EXPERIMENT_DATABASE_SCHEMA_VERSION,
        "database_filename": EXPERIMENT_DATABASE_FILENAME,
        "mode": EXPERIMENT_DATABASE_MODE,
        "source_histories_authoritative": (
            SOURCE_HISTORIES_REMAIN_AUTHORITATIVE
        ),
        "control_plane_authority": (
            EXPERIMENT_DATABASE_CONTROL_PLANE_AUTHORITY
        ),
        "tables": NORMALIZED_TABLES,
        "source_kinds": tuple(sorted(SOURCE_KINDS)),
        "automatic_champion_promotion_allowed": (
            AUTOMATIC_CHAMPION_PROMOTION_ALLOWED
        ),
        "unattended_promotion_allowed": (
            UNATTENDED_PROMOTION_ALLOWED
        ),
        "real_money_execution_allowed": (
            REAL_MONEY_EXECUTION_ALLOWED
        ),
        "automatic_rollback_allowed": (
            AUTOMATIC_ROLLBACK_ALLOWED
        ),
        "rollback_requires_manual_approval": (
            ROLLBACK_REQUIRES_MANUAL_APPROVAL
        ),
    }
