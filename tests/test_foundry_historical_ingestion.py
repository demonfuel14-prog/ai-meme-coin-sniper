from __future__ import annotations

import json
import sqlite3

from pathlib import Path

import pytest

from python.foundry_evidence_contract import (
    build_provenance_ref,
    contract_manifest,
)

from python.foundry_historical_ingestion import (
    AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED,
    CHAMPION_MUTATION_ALLOWED,
    INGESTION_VERSION,
    NORMALIZED_EVIDENCE_SCHEMA_VERSION,
    PAPER_HISTORY_MUTATION_ALLOWED,
    PERSISTENT_REFERENCE_PATTERNS,
    REAL_MONEY_EXECUTION_ALLOWED,
    READ_ONLY,
    WALLET_AUTHORITY,
    build_ingestion_manifest,
    classify_scope,
    classify_source,
    deduplicate_sources,
    describe_source,
    discover_sources,
    normalize_source,
    sha256_file,
    source_contract_manifest,
)


def write_json(
    path: Path,
    value,
) -> Path:
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            value,
            sort_keys=True,
        ),
        encoding="utf-8",
    )

    return path


def test_01_versioned_contract():
    assert (
        INGESTION_VERSION
        == "phase24_foundry_historical_ingestion_v1"
    )

    assert (
        NORMALIZED_EVIDENCE_SCHEMA_VERSION
        == "phase24_foundry_normalized_evidence_v1"
    )


def test_02_exact_26_persistent_reference_patterns():
    assert len(
        PERSISTENT_REFERENCE_PATTERNS
    ) == 26

    assert (
        "phase22_market_observations.json"
        in PERSISTENT_REFERENCE_PATTERNS
    )

    assert (
        "phase23_strategy_archive.json"
        in PERSISTENT_REFERENCE_PATTERNS
    )

    assert (
        "{safe_test_id}_observations.json"
        in PERSISTENT_REFERENCE_PATTERNS
    )


@pytest.mark.parametrize(
    (
        "path",
        "source_kind",
        "independent",
        "realized_source",
        "counterfactual",
        "derived",
    ),
    [
        (
            "phase22_market_observations.json",
            "market_observation",
            True,
            False,
            False,
            False,
        ),
        (
            "paper_trade_history.json",
            "paper_outcome",
            False,
            True,
            False,
            False,
        ),
        (
            "simulated_execution_history.jsonl",
            "execution_evidence",
            False,
            False,
            False,
            True,
        ),
        (
            "phase22_counterfactual_state.json",
            "counterfactual_evidence",
            False,
            False,
            True,
            True,
        ),
        (
            "trade_quality_learning_evidence.json",
            "learning_evidence",
            False,
            False,
            False,
            True,
        ),
        (
            "phase23_strategy_archive.json",
            "evolution_research",
            False,
            False,
            False,
            True,
        ),
        (
            "strategy_proposal_history.json",
            "experiment_challenger",
            False,
            False,
            False,
            True,
        ),
        (
            (
                "challenger_observations/"
                "challenger_test_123_observations.json"
            ),
            "experiment_challenger",
            False,
            False,
            False,
            True,
        ),
        (
            (
                "challenger_test_archives/"
                "challenger_test_123_paper_trade_history.json"
            ),
            "challenger_paper_outcome",
            False,
            True,
            False,
            True,
        ),
    ],
)
def test_03_source_classification(
    path,
    source_kind,
    independent,
    realized_source,
    counterfactual,
    derived,
):
    classification = classify_source(
        path
    )

    assert classification is not None
    assert (
        classification.source_kind
        == source_kind
    )
    assert (
        classification.independent_opportunity_evidence
        is independent
    )
    assert (
        classification.realized_outcome_source
        is realized_source
    )
    assert (
        classification.counterfactual_source
        is counterfactual
    )
    assert (
        classification.derived_research_source
        is derived
    )


def test_04_only_market_observation_is_independent():
    candidates = [
        "phase22_market_observations.json",
        "paper_trade_history.json",
        "simulated_execution_history.jsonl",
        "phase22_counterfactual_state.json",
        "trade_quality_learning_evidence.json",
        "phase23_strategy_archive.json",
        "strategy_proposal_history.json",
    ]

    independent = [
        path
        for path in candidates
        if (
            classify_source(path)
            .independent_opportunity_evidence
        )
    ]

    assert independent == [
        "phase22_market_observations.json"
    ]


def test_05_scope_policy():
    assert classify_scope(
        "paper_trade_history.json"
    ) == (
        "active_or_explicit_history",
        True,
    )

    assert classify_scope(
        (
            "backups/production_paper_epochs/"
            "old/paper_trade_history.json"
        )
    ) == (
        "historical_paper_epoch",
        True,
    )

    assert classify_scope(
        (
            "backups/phase24_pre_reset_emergency/"
            "old/paper_trade_history.json"
        )
    ) == (
        "duplicate_audit_backup",
        False,
    )

    assert classify_scope(
        (
            "backups/production_paper_rollover_staging/"
            "old/paper_trade_history.json"
        )
    ) == (
        "rollover_staging",
        False,
    )


def test_06_market_normalization(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "phase22_market_observations.json",
        {
            "tokens": {
                "TokenMapKey": [
                    {
                        "observed_at":
                            "2026-10-01T09:30:00Z",
                        "token_address":
                            "TokenExplicitAddress",
                        "symbol":
                            "ABC",
                        "price":
                            1.25,
                    },
                    {
                        "observed_at":
                            "2026-10-01T09:31:00Z",
                        "symbol":
                            "ABC",
                        "price":
                            1.30,
                    },
                ],
            },
        },
    )

    before = sha256_file(path)

    descriptor = describe_source(
        path,
        root=tmp_path,
    )

    records = normalize_source(
        descriptor
    )

    after = sha256_file(path)

    assert before == after
    assert len(records) == 2

    first = records[0]
    second = records[1]

    assert (
        first.independent_sample_eligible
        is True
    )

    assert first.realized_outcome is False
    assert first.counterfactual is False

    assert (
        first.token_address
        == "TokenExplicitAddress"
    )

    assert first.token_key == "TokenMapKey"

    assert second.token_address is None
    assert second.token_key == "TokenMapKey"

    assert first.opportunity_id is None
    assert first.correlation_group_id is None


def test_07_missing_token_address_is_not_invented(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "phase22_market_observations.json",
        {
            "tokens": {
                "ParentKeyOnly": [
                    {
                        "observed_at":
                            "2026-10-01T09:30:00Z",
                        "symbol":
                            "XYZ",
                    },
                ],
            },
        },
    )

    record = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )[0]

    assert record.token_address is None
    assert record.token_key == "ParentKeyOnly"


def test_08_paper_closed_and_open_are_distinct(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "paper_trade_history.json",
        {
            "epoch_id":
                "production_paper_test",
            "closed_trades": [
                {
                    "token_address":
                        "ClosedToken",
                    "symbol":
                        "CLOSED",
                    "strategy_version":
                        "strategy_16",
                },
            ],
            "open_positions": [
                {
                    "token_address":
                        "OpenToken",
                    "symbol":
                        "OPEN",
                    "strategy_version":
                        "strategy_16",
                },
            ],
        },
    )

    records = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )

    assert len(records) == 2

    closed = next(
        item
        for item in records
        if item.record_kind == "closed_trade"
    )

    opened = next(
        item
        for item in records
        if (
            item.record_kind
            == "open_position_context"
        )
    )

    assert closed.realized_outcome is True
    assert opened.realized_outcome is False

    assert (
        closed.independent_sample_eligible
        is False
    )

    assert (
        opened.independent_sample_eligible
        is False
    )

    assert (
        closed.epoch_id
        == "production_paper_test"
    )

    assert (
        opened.epoch_id
        == "production_paper_test"
    )


def test_09_counterfactual_is_correlated(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "phase22_counterfactual_state.json",
        {
            "records": [
                {
                    "token_address":
                        "CounterfactualToken",
                    "decision":
                        "REJECT",
                },
            ],
        },
    )

    record = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )[0]

    assert record.counterfactual is True

    assert (
        record.independent_sample_eligible
        is False
    )

    assert record.realized_outcome is False


def test_10_execution_jsonl_is_derived(
    tmp_path,
):
    path = (
        tmp_path
        / "simulated_execution_history.jsonl"
    )

    path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "token_address":
                            "A",
                        "timestamp":
                            "2026-10-01T01:00:00Z",
                        "fee_usd":
                            0.31,
                    }
                ),
                json.dumps(
                    {
                        "token_address":
                            "B",
                        "timestamp":
                            "2026-10-01T01:01:00Z",
                        "slippage_pct":
                            0.005,
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    records = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )

    assert len(records) == 2

    assert all(
        item.derived_research
        for item in records
    )

    assert all(
        not item.independent_sample_eligible
        for item in records
    )


def test_11_trade_quality_entries_are_derived(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "trade_quality_learning_evidence.json",
        {
            "schema_version":
                "test",
            "entries": [
                {
                    "address":
                        "TradeQualityToken",
                    "opened_at":
                        "2026-10-01T01:00:00Z",
                    "strategy_version":
                        "strategy_16",
                },
            ],
        },
    )

    record = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )[0]

    assert (
        record.source_kind
        == "learning_evidence"
    )

    assert record.derived_research is True

    assert (
        record.independent_sample_eligible
        is False
    )


def test_12_phase23_archive_is_not_independent(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "phase23_strategy_archive.json",
        {
            "strategies": [
                {
                    "strategy_id":
                        "g1000-s001",
                    "profit_factor":
                        1.10,
                },
                {
                    "strategy_id":
                        "g1000-s002",
                    "profit_factor":
                        1.11,
                },
            ],
        },
    )

    records = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )

    assert len(records) == 2

    assert all(
        item.derived_research
        for item in records
    )

    assert all(
        not item.independent_sample_eligible
        for item in records
    )


def test_13_exact_duplicate_sources_collapse_by_hash(
    tmp_path,
):
    predecessor = {
        "epoch_id":
            "old_epoch",
        "closed_trades": [
            {
                "token_address":
                    "OldToken",
            },
        ],
        "open_positions": [],
    }

    canonical = write_json(
        tmp_path
        / "backups"
        / "production_paper_epochs"
        / "predecessor"
        / "paper_trade_history.json",
        predecessor,
    )

    emergency = write_json(
        tmp_path
        / "backups"
        / "phase24_pre_reset_emergency"
        / "copy"
        / "paper_trade_history.json",
        predecessor,
    )

    current = write_json(
        tmp_path
        / "paper_trade_history.json",
        {
            "epoch_id":
                "new_epoch",
            "closed_trades": [],
            "open_positions": [],
        },
    )

    all_sources = discover_sources(
        tmp_path,
        include_noncanonical=True,
    )

    assert len(all_sources) == 3

    groups = deduplicate_sources(
        all_sources
    )

    assert len(groups) == 2

    duplicate_group = next(
        item
        for item in groups
        if item.copy_count == 2
    )

    assert (
        duplicate_group.canonical.relative_path
        == (
            "backups/production_paper_epochs/"
            "predecessor/paper_trade_history.json"
        )
    )

    assert {
        Path(
            item.absolute_path
        ).resolve()
        for item in (
            duplicate_group.canonical,
            *duplicate_group.aliases,
        )
    } == {
        canonical.resolve(),
        emergency.resolve(),
    }

    assert sha256_file(current) != (
        duplicate_group.content_sha256
    )


def test_14_default_discovery_excludes_emergency_and_staging(
    tmp_path,
):
    write_json(
        tmp_path
        / "paper_trade_history.json",
        {
            "epoch_id": "active",
            "closed_trades": [],
            "open_positions": [],
        },
    )

    write_json(
        tmp_path
        / "backups"
        / "production_paper_epochs"
        / "old"
        / "paper_trade_history.json",
        {
            "epoch_id": "old",
            "closed_trades": [],
            "open_positions": [],
        },
    )

    write_json(
        tmp_path
        / "backups"
        / "phase24_pre_reset_emergency"
        / "old"
        / "paper_trade_history.json",
        {
            "epoch_id": "emergency",
            "closed_trades": [],
            "open_positions": [],
        },
    )

    write_json(
        tmp_path
        / "backups"
        / "production_paper_rollover_staging"
        / "stage"
        / "paper_trade_history.json",
        {
            "epoch_id": "stage",
            "closed_trades": [],
            "open_positions": [],
        },
    )

    selected = discover_sources(
        tmp_path
    )

    paths = {
        item.relative_path
        for item in selected
    }

    assert (
        "paper_trade_history.json"
        in paths
    )

    assert (
        (
            "backups/production_paper_epochs/"
            "old/paper_trade_history.json"
        )
        in paths
    )

    assert not any(
        "phase24_pre_reset_emergency"
        in path
        for path in paths
    )

    assert not any(
        "production_paper_rollover_staging"
        in path
        for path in paths
    )


def test_15_sqlite_is_read_only(
    tmp_path,
):
    path = (
        tmp_path
        / "experiment_database.sqlite3"
    )

    connection = sqlite3.connect(
        path
    )

    try:
        connection.execute(
            """
            CREATE TABLE source_records (
                source_record_id TEXT,
                source_kind TEXT
            )
            """
        )

        connection.execute(
            """
            CREATE TABLE experiment_records (
                record_id TEXT,
                test_id TEXT,
                decision TEXT
            )
            """
        )

        connection.execute(
            """
            INSERT INTO source_records
            VALUES ('source-1', 'proposal')
            """
        )

        connection.execute(
            """
            INSERT INTO experiment_records
            VALUES ('record-1', 'test-1', 'REJECT')
            """
        )

        connection.commit()

    finally:
        connection.close()

    before = sha256_file(
        path
    )

    records = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )

    after = sha256_file(
        path
    )

    assert before == after
    assert len(records) == 2

    assert {
        item.record_kind
        for item in records
    } == {
        "source_records",
        "experiment_records",
    }

    assert all(
        item.derived_research
        for item in records
    )


def test_16_normalization_is_deterministic(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "phase22_counterfactual_state.json",
        {
            "records": [
                {
                    "token_address": "A",
                    "decision": "REJECT",
                },
            ],
        },
    )

    descriptor = describe_source(
        path,
        root=tmp_path,
    )

    first = normalize_source(
        descriptor
    )

    second = normalize_source(
        descriptor
    )

    assert first == second

    assert (
        first[0].evidence_id
        == second[0].evidence_id
    )


def test_17_provenance_bridge_uses_step2_contract(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "phase22_market_observations.json",
        {
            "tokens": {
                "A": [
                    {
                        "observed_at":
                            "2026-10-01T01:00:00Z",
                    },
                ],
            },
        },
    )

    record = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )[0]

    provenance = build_provenance_ref(
        source_path=record.source_path,
        source_record_locator=(
            record.source_record_locator
        ),
    )

    assert provenance is not None


def test_18_step2_authority_remains_false():
    manifest = contract_manifest()

    assert (
        manifest["core_rules"][
            "production_promotion_authority"
        ]
        is False
    )

    assert (
        manifest["core_rules"][
            "wallet_authority"
        ]
        is False
    )

    assert (
        manifest["core_rules"][
            "real_money_execution_authority"
        ]
        is False
    )


def test_19_step3_has_zero_authority():
    assert READ_ONLY is True

    assert (
        AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED
        is False
    )

    assert (
        CHAMPION_MUTATION_ALLOWED
        is False
    )

    assert (
        PAPER_HISTORY_MUTATION_ALLOWED
        is False
    )

    assert WALLET_AUTHORITY is False

    assert (
        REAL_MONEY_EXECUTION_ALLOWED
        is False
    )


def test_20_manifest_has_zero_authority(
    tmp_path,
):
    write_json(
        tmp_path
        / "phase22_market_observations.json",
        {
            "tokens": {},
        },
    )

    manifest = build_ingestion_manifest(
        tmp_path
    )

    assert manifest["read_only"] is True

    assert (
        manifest[
            "production_promotion_authority"
        ]
        is False
    )

    assert (
        manifest[
            "champion_mutation_authority"
        ]
        is False
    )

    assert (
        manifest[
            "paper_history_mutation_authority"
        ]
        is False
    )

    assert (
        manifest["wallet_authority"]
        is False
    )

    assert (
        manifest[
            "real_money_execution_authority"
        ]
        is False
    )


def test_21_contract_manifest_preserves_reconstruction_boundary():
    manifest = source_contract_manifest()

    assert (
        manifest[
            "persistent_reference_count"
        ]
        == 26
    )

    rules = manifest["rules"]

    assert (
        rules[
            "only_market_observations_are_independent"
        ]
        is True
    )

    assert (
        rules[
            "counterfactuals_are_correlated"
        ]
        is True
    )

    assert (
        rules[
            "opportunity_reconstruction_occurs_later"
        ]
        is True
    )

    assert (
        rules[
            "rollover_staging_default_selected"
        ]
        is False
    )


def test_22_open_positions_never_become_realized_by_ingestion(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "paper_trade_history.json",
        {
            "epoch_id": "epoch",
            "closed_trades": [],
            "open_positions": [
                {
                    "token_address": "A",
                    "unrealized_pnl_usd": 500,
                },
            ],
        },
    )

    record = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )[0]

    assert (
        record.record_kind
        == "open_position_context"
    )

    assert (
        record.realized_outcome
        is False
    )


def test_23_counterfactual_never_becomes_realized_by_ingestion(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "phase22_counterfactual_state.json",
        {
            "records": [
                {
                    "token_address": "A",
                    "would_have_won": True,
                },
            ],
        },
    )

    record = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )[0]

    assert record.counterfactual is True
    assert record.realized_outcome is False

    assert (
        record.independent_sample_eligible
        is False
    )


def test_24_unknown_source_is_not_silently_ingested(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "mystery.json",
        {
            "records": [
                {"x": 1},
            ],
        },
    )

    assert (
        classify_source(
            path.name
        )
        is None
    )

    with pytest.raises(
        ValueError,
        match="Unrecognized historical source",
    ):
        describe_source(
            path,
            root=tmp_path,
        )


def test_25_source_payload_is_preserved(
    tmp_path,
):
    payload = {
        "token_address": "A",
        "custom_field": {
            "nested": [1, 2, 3],
        },
    }

    path = write_json(
        tmp_path
        / "phase22_counterfactual_state.json",
        {
            "records": [
                payload,
            ],
        },
    )

    record = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )[0]

    assert record.raw_payload == payload


def test_26_no_opportunity_identity_is_guessed(
    tmp_path,
):
    path = write_json(
        tmp_path
        / "phase22_market_observations.json",
        {
            "tokens": {
                "A": [
                    {
                        "observed_at":
                            "2026-10-01T01:00:00Z",
                        "token_address":
                            "A",
                    },
                ],
            },
        },
    )

    record = normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )[0]

    assert record.opportunity_id is None

    assert (
        record.correlation_group_id
        is None
    )