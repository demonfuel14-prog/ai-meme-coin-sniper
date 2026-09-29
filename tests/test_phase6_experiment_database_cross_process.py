from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from python.experiment_configuration_memory import (
    lookup_configuration_fingerprint,
)
from python.experiment_configuration_relationships import (
    get_champion_challenger_relationship,
)
from python.experiment_database import (
    open_experiment_database,
)
from python.experiment_database_query import (
    get_experiment_revisions,
    search_experiment_records,
    summarize_experiment_database,
)
from python.negative_experiment_memory import (
    lookup_rejected_configuration_memory,
)


REPO_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = (
    REPO_ROOT
    / "python"
    / "experiment_database.sqlite3"
)

EXPECTED_DATABASE_SHA256 = (
    "396f4e9ad0bd7b2dbb1c9108fdca2af"
    "930f1acfba800f1b79db78807beece8f4"
)

PARAMETER_ONLY_FINGERPRINT = (
    "abeccd70616c5c1bfd9079b20ec01d53"
    "672927635ade290aa12a69af00610bbe"
)

EXECUTION_QUALIFIED_FINGERPRINT = (
    "9d6129b142643b8e0273bbcedefc2799"
    "a88dfed866d3d3672cf8ff37183f2108"
)

TEST_1 = (
    "challenger_test_20260926_035810"
)

TEST_2 = (
    "challenger_test_20260927_074228"
)

PROPOSAL_1 = (
    "proposal_20260926_035710"
)

PROPOSAL_2 = (
    "proposal_20260926_204827"
)

CHAMPION_VERSION = "strategy_14"

CHALLENGER_VERSION = (
    "strategy_14_candidate"
)


EXPECTED_SOURCE_ROWS = [
    (
        "source_5577f1145a8800fa09ba8cffb4ccabf6",
        "active_challenger_state",
        "challenger_test_state.json",
        TEST_2,
        (
            "9a399d300ba1a76699b3730e1b172e42"
            "3ae9a8d4e161bf9aaad8664c80f79a48"
        ),
    ),
    (
        "source_6cabec68c4db93c1d1bf43542ada9abb",
        "completed_experiment",
        "experiment_history.json",
        TEST_1,
        (
            "79fd3f0f86ed3220d06bc59d7d17865"
            "e73fe6771a6f9f443b1c8d8d047191f8b"
        ),
    ),
    (
        "source_b2e9645bf01ecbcf469c301aca36bf04",
        "completed_experiment",
        "experiment_history.json",
        TEST_2,
        (
            "7c369a3ef840df9214a4aa1211a19a7f"
            "2e0473786da67ecb6b5064f9ec47a96e"
        ),
    ),
    (
        "source_1a2c585daa8e37132f246ea9e782740d",
        "experiment_result",
        (
            "challenger_test_results/"
            "challenger_test_20260926_035810_result.json"
        ),
        TEST_1,
        (
            "277413aa63e06a290616f7d1dd3960a5"
            "9f421ee7c2fe21e7d7d40904923300b4"
        ),
    ),
    (
        "source_6735f1689dddc11083e706498e4d4fb3",
        "experiment_result",
        (
            "challenger_test_results/"
            "challenger_test_20260927_074228_result.json"
        ),
        TEST_2,
        (
            "a8367a7406d4e111d4f9afe4eb169205"
            "2a487d7f538a9577025db639cfd2c107"
        ),
    ),
]


EXPECTED_EXPERIMENT_ROWS = [
    (
        "experiment_7558257057078f9e8e9a2a2e7c94e9ae",
        TEST_1,
        PROPOSAL_1,
        CHAMPION_VERSION,
        CHALLENGER_VERSION,
        "DECIDED",
        "REJECTED",
        "source_1a2c585daa8e37132f246ea9e782740d",
    ),
    (
        "experiment_eec2a31b45101386cbbcfe209c48cb50",
        TEST_1,
        PROPOSAL_1,
        CHAMPION_VERSION,
        CHALLENGER_VERSION,
        "DECIDED",
        "REJECTED",
        "source_6cabec68c4db93c1d1bf43542ada9abb",
    ),
    (
        "experiment_2077471a0be4f0bc16e0b557862a7716",
        TEST_2,
        PROPOSAL_2,
        CHAMPION_VERSION,
        CHALLENGER_VERSION,
        "DECIDED",
        "REJECTED",
        "source_b2e9645bf01ecbcf469c301aca36bf04",
    ),
    (
        "experiment_63f0907b6104ce79b1a9a2c0cad696ee",
        TEST_2,
        PROPOSAL_2,
        CHAMPION_VERSION,
        CHALLENGER_VERSION,
        "DECIDED",
        "REJECTED",
        "source_6735f1689dddc11083e706498e4d4fb3",
    ),
    (
        "experiment_990a3647d10a4ee59de8c072fd62ce29",
        TEST_2,
        PROPOSAL_2,
        CHAMPION_VERSION,
        CHALLENGER_VERSION,
        "DECIDED",
        "REJECTED",
        "source_5577f1145a8800fa09ba8cffb4ccabf6",
    ),
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def _database_sidecars() -> list[Path]:
    return [
        Path(str(DATABASE_PATH) + suffix)
        for suffix in (
            "-journal",
            "-wal",
            "-shm",
        )
        if Path(
            str(DATABASE_PATH) + suffix
        ).exists()
    ]


def _read_raw_rows(
    query: str,
) -> list[tuple]:
    uri = (
        DATABASE_PATH.resolve().as_uri()
        + "?mode=ro"
    )

    connection = sqlite3.connect(
        uri,
        uri=True,
    )

    try:
        return [
            tuple(row)
            for row in connection.execute(
                query
            ).fetchall()
        ]

    finally:
        connection.close()


def _all_string_values(
    value,
) -> set[str]:
    values: set[str] = set()

    if isinstance(value, str):
        values.add(value)

    elif isinstance(value, dict):
        for key, item in value.items():
            values.update(
                _all_string_values(key)
            )
            values.update(
                _all_string_values(item)
            )

    elif isinstance(
        value,
        (
            list,
            tuple,
            set,
        ),
    ):
        for item in value:
            values.update(
                _all_string_values(item)
            )

    return values


def _fresh_process_payload() -> str:
    script = r"""
from __future__ import annotations

import json
import sys
from pathlib import Path

repo = Path(sys.argv[1])
database = Path(sys.argv[2])

sys.path.insert(
    0,
    str(repo),
)

from python.experiment_configuration_memory import (
    lookup_configuration_fingerprint,
)
from python.experiment_configuration_relationships import (
    get_champion_challenger_relationship,
)
from python.experiment_database_dashboard import (
    AUTOMATIC_CHAMPION_PROMOTION_ALLOWED as DASH_AUTO_PROMOTION,
    AUTOMATIC_ROLLBACK_ALLOWED as DASH_AUTO_ROLLBACK,
    DASHBOARD_CAN_ACCEPT_EXPERIMENT,
    DASHBOARD_CAN_EXECUTE_REAL_MONEY,
    DASHBOARD_CAN_MUTATE_CHAMPION,
    DASHBOARD_CAN_MUTATE_DATABASE,
    DASHBOARD_CAN_PROMOTE_CHAMPION,
    DASHBOARD_CAN_REJECT_EXPERIMENT,
    DASHBOARD_CAN_ROLLBACK_CHAMPION,
    EXPERIMENT_DATABASE_DASHBOARD_CONTROL_AUTHORITY,
    EXPERIMENT_DATABASE_DASHBOARD_READ_ONLY,
    REAL_MONEY_EXECUTION_ALLOWED as DASH_REAL_MONEY,
    UNATTENDED_PROMOTION_ALLOWED as DASH_UNATTENDED_PROMOTION,
)
from python.experiment_database_query import (
    search_experiment_records,
    summarize_experiment_database,
)
from python.learning_experiment_database_context import (
    HISTORICAL_MEMORY_CAN_ACCEPT_PROPOSAL,
    HISTORICAL_MEMORY_CAN_EXECUTE_REAL_MONEY,
    HISTORICAL_MEMORY_CAN_MUTATE_CHAMPION,
    HISTORICAL_MEMORY_CAN_PROMOTE_CHAMPION,
    HISTORICAL_MEMORY_CAN_REJECT_PROPOSAL,
    HISTORICAL_MEMORY_CAN_ROLLBACK_CHAMPION,
    HISTORICAL_MEMORY_READ_ONLY,
)
from python.negative_experiment_memory import (
    lookup_rejected_configuration_memory,
)


parameter_only_fingerprint = (
    "abeccd70616c5c1bfd9079b20ec01d53"
    "672927635ade290aa12a69af00610bbe"
)

execution_qualified_fingerprint = (
    "9d6129b142643b8e0273bbcedefc2799"
    "a88dfed866d3d3672cf8ff37183f2108"
)

records = search_experiment_records(
    database_path=database,
    limit=100,
)

records = sorted(
    records,
    key=lambda record: (
        str(record.get("record_id") or "")
    ),
)

relationship = (
    get_champion_challenger_relationship(
        "strategy_14",
        "strategy_14_candidate",
        database_path=database,
    )
)

parameter_memory = (
    lookup_configuration_fingerprint(
        parameter_only_fingerprint,
        database_path=database,
    )
)

execution_memory = (
    lookup_configuration_fingerprint(
        execution_qualified_fingerprint,
        database_path=database,
    )
)

parameter_rejection = (
    lookup_rejected_configuration_memory(
        parameter_only_fingerprint,
        database_path=database,
    )
)

execution_rejection = (
    lookup_rejected_configuration_memory(
        execution_qualified_fingerprint,
        database_path=database,
    )
)

payload = {
    "summary":
        summarize_experiment_database(
            database_path=database,
        ),
    "records":
        records,
    "relationship":
        relationship,
    "parameter_memory":
        parameter_memory,
    "execution_memory":
        execution_memory,
    "parameter_rejection":
        parameter_rejection,
    "execution_rejection":
        execution_rejection,
    "safety": {
        "dashboard_read_only":
            EXPERIMENT_DATABASE_DASHBOARD_READ_ONLY,
        "dashboard_control_authority":
            EXPERIMENT_DATABASE_DASHBOARD_CONTROL_AUTHORITY,
        "dashboard_mutate_database":
            DASHBOARD_CAN_MUTATE_DATABASE,
        "dashboard_mutate_champion":
            DASHBOARD_CAN_MUTATE_CHAMPION,
        "dashboard_accept_experiment":
            DASHBOARD_CAN_ACCEPT_EXPERIMENT,
        "dashboard_reject_experiment":
            DASHBOARD_CAN_REJECT_EXPERIMENT,
        "dashboard_promote_champion":
            DASHBOARD_CAN_PROMOTE_CHAMPION,
        "dashboard_rollback_champion":
            DASHBOARD_CAN_ROLLBACK_CHAMPION,
        "dashboard_real_money":
            DASHBOARD_CAN_EXECUTE_REAL_MONEY,
        "automatic_promotion":
            DASH_AUTO_PROMOTION,
        "unattended_promotion":
            DASH_UNATTENDED_PROMOTION,
        "automatic_rollback":
            DASH_AUTO_ROLLBACK,
        "real_money_execution":
            DASH_REAL_MONEY,
        "historical_memory_read_only":
            HISTORICAL_MEMORY_READ_ONLY,
        "historical_memory_reject":
            HISTORICAL_MEMORY_CAN_REJECT_PROPOSAL,
        "historical_memory_accept":
            HISTORICAL_MEMORY_CAN_ACCEPT_PROPOSAL,
        "historical_memory_mutate_champion":
            HISTORICAL_MEMORY_CAN_MUTATE_CHAMPION,
        "historical_memory_promote_champion":
            HISTORICAL_MEMORY_CAN_PROMOTE_CHAMPION,
        "historical_memory_rollback":
            HISTORICAL_MEMORY_CAN_ROLLBACK_CHAMPION,
        "historical_memory_real_money":
            HISTORICAL_MEMORY_CAN_EXECUTE_REAL_MONEY,
    },
}

print(
    json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
)
"""

    environment = {
        **os.environ,
        "PYTHONPATH":
            str(REPO_ROOT),
    }

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(REPO_ROOT),
            str(DATABASE_PATH),
        ],
        cwd=REPO_ROOT,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise AssertionError(
            "Fresh process failed.\n"
            f"STDOUT:\n{result.stdout}\n"
            f"STDERR:\n{result.stderr}"
        )

    output = result.stdout.strip()

    json.loads(output)

    return output


def test_01_frozen_database_identity_is_exact():
    assert DATABASE_PATH.exists()

    assert (
        _sha256(DATABASE_PATH)
        == EXPECTED_DATABASE_SHA256
    )

    assert _database_sidecars() == []


def test_02_full_source_history_identity_is_preserved():
    rows = _read_raw_rows(
        """
        SELECT
            source_record_id,
            source_kind,
            source_locator,
            source_record_key,
            source_hash
        FROM source_records
        ORDER BY
            source_kind,
            source_locator,
            source_record_key,
            source_record_id
        """
    )

    assert rows == EXPECTED_SOURCE_ROWS


def test_03_full_experiment_history_identity_is_preserved():
    rows = _read_raw_rows(
        """
        SELECT
            record_id,
            test_id,
            proposal_id,
            champion_version,
            challenger_version,
            lifecycle_status,
            decision,
            source_record_id
        FROM experiment_records
        ORDER BY
            test_id,
            record_id
        """
    )

    assert rows == EXPECTED_EXPERIMENT_ROWS


def test_04_query_api_exposes_every_frozen_revision():
    before = _sha256(
        DATABASE_PATH
    )

    summary = (
        summarize_experiment_database(
            database_path=DATABASE_PATH,
        )
    )

    assert summary["database_integrity"] == "ok"
    assert summary["source_records"] == 5
    assert summary["experiment_records"] == 5
    assert summary["unique_test_ids"] == 2

    assert summary["source_kinds"] == {
        "active_challenger_state": 1,
        "completed_experiment": 2,
        "experiment_result": 2,
    }

    assert summary["lifecycle_statuses"] == {
        "DECIDED": 5,
    }

    assert summary["decisions"] == {
        "REJECTED": 5,
    }

    assert (
        summary["database_mutation_performed"]
        is False
    )

    assert (
        summary["source_histories_modified"]
        is False
    )

    assert (
        summary["champion_mutation_performed"]
        is False
    )

    assert (
        summary["automatic_promotion_performed"]
        is False
    )

    assert (
        summary["automatic_rollback_performed"]
        is False
    )

    assert (
        summary["real_money_execution_performed"]
        is False
    )

    records = search_experiment_records(
        database_path=DATABASE_PATH,
        limit=100,
    )

    assert len(records) == 5

    assert {
        record["record_id"]
        for record in records
    } == {
        row[0]
        for row in EXPECTED_EXPERIMENT_ROWS
    }

    assert {
        record["test_id"]
        for record in records
    } == {
        TEST_1,
        TEST_2,
    }

    assert {
        record["proposal_id"]
        for record in records
    } == {
        PROPOSAL_1,
        PROPOSAL_2,
    }

    revisions_1 = get_experiment_revisions(
        TEST_1,
        database_path=DATABASE_PATH,
        limit=100,
    )

    revisions_2 = get_experiment_revisions(
        TEST_2,
        database_path=DATABASE_PATH,
        limit=100,
    )

    assert len(revisions_1) == 2
    assert len(revisions_2) == 3

    assert (
        _sha256(DATABASE_PATH)
        == before
    )


def test_05_historical_configuration_memory_is_advisory_only():
    before = _sha256(
        DATABASE_PATH
    )

    parameter_memory = (
        lookup_configuration_fingerprint(
            PARAMETER_ONLY_FINGERPRINT,
            database_path=DATABASE_PATH,
        )
    )

    execution_memory = (
        lookup_configuration_fingerprint(
            EXECUTION_QUALIFIED_FINGERPRINT,
            database_path=DATABASE_PATH,
        )
    )

    parameter_strings = (
        _all_string_values(
            parameter_memory
        )
    )

    execution_strings = (
        _all_string_values(
            execution_memory
        )
    )

    assert (
        PARAMETER_ONLY_FINGERPRINT
        in parameter_strings
    )

    assert (
        EXECUTION_QUALIFIED_FINGERPRINT
        in execution_strings
    )

    assert (
        TEST_1
        in parameter_strings
        or TEST_2
        in parameter_strings
    )

    assert (
        TEST_1
        in execution_strings
        or TEST_2
        in execution_strings
    )

    parameter_rejection = (
        lookup_rejected_configuration_memory(
            PARAMETER_ONLY_FINGERPRINT,
            database_path=DATABASE_PATH,
        )
    )

    execution_rejection = (
        lookup_rejected_configuration_memory(
            EXECUTION_QUALIFIED_FINGERPRINT,
            database_path=DATABASE_PATH,
        )
    )

    assert (
        parameter_rejection[
            "rejected_before"
        ]
        is True
    )

    assert (
        execution_rejection[
            "rejected_before"
        ]
        is True
    )

    assert (
        _sha256(DATABASE_PATH)
        == before
    )


def test_06_relationship_memory_spans_complete_history():
    before = _sha256(
        DATABASE_PATH
    )

    relationship = (
        get_champion_challenger_relationship(
            CHAMPION_VERSION,
            CHALLENGER_VERSION,
            database_path=DATABASE_PATH,
        )
    )

    assert relationship is not None

    strings = _all_string_values(
        relationship
    )

    assert CHAMPION_VERSION in strings
    assert CHALLENGER_VERSION in strings

    assert TEST_1 in strings
    assert TEST_2 in strings

    assert PROPOSAL_1 in strings
    assert PROPOSAL_2 in strings

    assert "REJECTED" in strings

    assert (
        _sha256(DATABASE_PATH)
        == before
    )


def test_07_two_fresh_processes_observe_identical_full_history():
    before = _sha256(
        DATABASE_PATH
    )

    first = _fresh_process_payload()
    second = _fresh_process_payload()

    assert first == second

    first_hash = hashlib.sha256(
        first.encode("utf-8")
    ).hexdigest()

    second_hash = hashlib.sha256(
        second.encode("utf-8")
    ).hexdigest()

    assert first_hash == second_hash

    payload = json.loads(
        first
    )

    assert (
        payload["summary"][
            "source_records"
        ]
        == 5
    )

    assert (
        payload["summary"][
            "experiment_records"
        ]
        == 5
    )

    assert (
        payload["summary"][
            "unique_test_ids"
        ]
        == 2
    )

    assert len(
        payload["records"]
    ) == 5

    assert (
        _sha256(DATABASE_PATH)
        == before
    )

    assert _database_sidecars() == []


def test_08_cross_process_memory_remains_non_authoritative():
    payload = json.loads(
        _fresh_process_payload()
    )

    assert (
        payload["relationship"]
        is not None
    )

    parameter_strings = (
        _all_string_values(
            payload[
                "parameter_memory"
            ]
        )
    )

    execution_strings = (
        _all_string_values(
            payload[
                "execution_memory"
            ]
        )
    )

    assert (
        PARAMETER_ONLY_FINGERPRINT
        in parameter_strings
    )

    assert (
        EXECUTION_QUALIFIED_FINGERPRINT
        in execution_strings
    )

    assert (
        payload[
            "parameter_rejection"
        ][
            "rejected_before"
        ]
        is True
    )

    assert (
        payload[
            "execution_rejection"
        ][
            "rejected_before"
        ]
        is True
    )

    safety = payload["safety"]

    assert (
        safety[
            "dashboard_read_only"
        ]
        is True
    )

    false_keys = {
        "dashboard_control_authority",
        "dashboard_mutate_database",
        "dashboard_mutate_champion",
        "dashboard_accept_experiment",
        "dashboard_reject_experiment",
        "dashboard_promote_champion",
        "dashboard_rollback_champion",
        "dashboard_real_money",
        "automatic_promotion",
        "unattended_promotion",
        "automatic_rollback",
        "real_money_execution",
        "historical_memory_reject",
        "historical_memory_accept",
        "historical_memory_mutate_champion",
        "historical_memory_promote_champion",
        "historical_memory_rollback",
        "historical_memory_real_money",
    }

    for key in false_keys:
        assert safety[key] is False

    assert (
        safety[
            "historical_memory_read_only"
        ]
        is True
    )


def test_09_read_only_database_connection_rejects_mutation():
    before = _sha256(
        DATABASE_PATH
    )

    connection = (
        open_experiment_database(
            DATABASE_PATH,
            read_only=True,
        )
    )

    try:
        with pytest.raises(
            sqlite3.OperationalError
        ):
            connection.execute(
                """
                CREATE TABLE
                phase6_step19_should_never_exist (
                    id INTEGER
                )
                """
            )

    finally:
        connection.close()

    assert (
        _sha256(DATABASE_PATH)
        == before
    )

    assert _database_sidecars() == []


def test_10_complete_step19_read_cycle_is_zero_mutation():
    before = _sha256(
        DATABASE_PATH
    )

    summarize_experiment_database(
        database_path=DATABASE_PATH,
    )

    search_experiment_records(
        database_path=DATABASE_PATH,
        limit=100,
    )

    get_experiment_revisions(
        TEST_1,
        database_path=DATABASE_PATH,
        limit=100,
    )

    get_experiment_revisions(
        TEST_2,
        database_path=DATABASE_PATH,
        limit=100,
    )

    lookup_configuration_fingerprint(
        PARAMETER_ONLY_FINGERPRINT,
        database_path=DATABASE_PATH,
    )

    lookup_configuration_fingerprint(
        EXECUTION_QUALIFIED_FINGERPRINT,
        database_path=DATABASE_PATH,
    )

    lookup_rejected_configuration_memory(
        PARAMETER_ONLY_FINGERPRINT,
        database_path=DATABASE_PATH,
    )

    lookup_rejected_configuration_memory(
        EXECUTION_QUALIFIED_FINGERPRINT,
        database_path=DATABASE_PATH,
    )

    get_champion_challenger_relationship(
        CHAMPION_VERSION,
        CHALLENGER_VERSION,
        database_path=DATABASE_PATH,
    )

    _fresh_process_payload()

    assert (
        _sha256(DATABASE_PATH)
        == before
        == EXPECTED_DATABASE_SHA256
    )

    assert _database_sidecars() == []
