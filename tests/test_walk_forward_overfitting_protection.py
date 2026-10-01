from __future__ import annotations

import json
from datetime import (
    datetime,
    timedelta,
    timezone,
)

import pytest

from python.learning_dataset import (
    build_learning_dataset,
)

import python.walk_forward_overfitting_protection as wf


def _trade(
    index: int,
) -> dict:
    opened = (
        datetime(
            2026,
            1,
            1,
            tzinfo=timezone.utc,
        )
        + timedelta(
            hours=index * 2
        )
    )

    closed = (
        opened
        + timedelta(
            minutes=30
        )
    )

    pnl = (
        10.0
        if index % 2 == 0
        else -8.0
    )

    return {
        "status":
            "closed",
        "entry_execution_id":
            f"entry-{index:04d}",
        "address":
            f"TOKEN-{index:04d}",
        "symbol":
            f"T{index:04d}",
        "strategy_version":
            "strategy_16",
        "opened_at":
            opened.isoformat(),
        "closed_at":
            closed.isoformat(),

        "score":
            70,
        "liquidity_at_entry":
            25000.0,
        "market_price_at_signal":
            0.001,
        "entry_price":
            0.00101,
        "entry_slippage_pct":
            1.0,
        "entry_latency_ms":
            500,
        "entry_fees_usd":
            0.31,
        "entry_partial_fill":
            False,

        "volume_at_entry":
            50000.0,
        "volume_24h_at_entry":
            100000.0,
        "buys_at_entry":
            150,
        "sells_at_entry":
            75,
        "transactions_at_entry":
            225,
        "buy_sell_ratio_at_entry":
            2.0,
        "momentum_at_entry":
            4.0,
        "token_age_at_entry":
            120.0,

        "exit_price":
            0.0011,
        "exit_slippage_pct":
            1.0,
        "exit_latency_ms":
            500,
        "exit_fees_usd":
            0.31,
        "exit_partial_fill":
            False,

        "realized_pnl_usd":
            pnl,
        "realized_pnl_pct":
            pnl,
        "exit_reason":
            (
                "take_profit"
                if pnl > 0
                else "stop_loss"
            ),

        "entry_filled_usd":
            100.0,
        "initial_cost_basis_usd":
            100.31,
    }


def _dataset(
    count: int = 100,
) -> dict:
    return build_learning_dataset(
        [
            _trade(index)
            for index in range(
                count
            )
        ]
    )


def test_research_only_contract():
    assert wf.RESEARCH_ONLY is True
    assert wf.SIMULATION_ONLY is True

    assert (
        wf.DEVELOPMENT_ONLY_SELECTION
        is True
    )

    assert (
        wf.VALIDATION_SELECTION_ALLOWED
        is False
    )

    assert (
        wf.SEALED_FORWARD_SELECTION_ALLOWED
        is False
    )

    assert (
        wf.SEALED_FORWARD_TUNING_ALLOWED
        is False
    )

    assert (
        wf.SEALED_FORWARD_PERFORMANCE_EXPOSED
        is False
    )

    assert (
        wf.SEALED_FORWARD_OPENED
        is False
    )

    assert (
        wf.PRODUCTION_CHAMPION_MUTATION_ALLOWED
        is False
    )

    assert (
        wf.AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED
        is False
    )

    assert (
        wf.LIVE_EXECUTION_ALLOWED
        is False
    )


def test_three_way_partition_exists():
    partition = (
        wf._build_walk_forward_partition(
            _dataset()
        )
    )

    assert partition[
        "development"
    ]["rows"]

    assert partition[
        "validation"
    ]["rows"]

    assert partition[
        "sealed_forward"
    ]["rows"]


def test_three_way_trade_ids_are_disjoint():
    partition = (
        wf._build_walk_forward_partition(
            _dataset()
        )
    )

    development = wf._trade_ids(
        partition["development"]
    )

    validation = wf._trade_ids(
        partition["validation"]
    )

    forward = wf._trade_ids(
        partition["sealed_forward"]
    )

    assert not (
        development
        & validation
    )

    assert not (
        development
        & forward
    )

    assert not (
        validation
        & forward
    )


def test_partition_is_strictly_chronological():
    partition = (
        wf._build_walk_forward_partition(
            _dataset()
        )
    )

    development = (
        wf._time_manifest(
            partition[
                "development"
            ]
        )
    )

    validation = (
        wf._time_manifest(
            partition[
                "validation"
            ]
        )
    )

    forward = (
        wf._time_manifest(
            partition[
                "sealed_forward"
            ]
        )
    )

    assert (
        development[
            "last_opened_at"
        ]
        <
        validation[
            "first_opened_at"
        ]
    )

    assert (
        validation[
            "last_opened_at"
        ]
        <
        forward[
            "first_opened_at"
        ]
    )


def test_only_development_becomes_selection_view():
    partition = (
        wf._build_walk_forward_partition(
            _dataset()
        )
    )

    selection = partition[
        "development_selection"
    ]

    assert (
        selection[
            "metadata"
        ][
            "selection_view"
        ]
        is True
    )

    assert (
        partition[
            "validation"
        ].get(
            "metadata",
            {}
        ).get(
            "selection_view"
        )
        is not True
    )

    assert (
        partition[
            "sealed_forward"
        ].get(
            "metadata",
            {}
        ).get(
            "selection_view"
        )
        is not True
    )


def test_public_protocol_does_not_expose_sealed_rows():
    result = (
        wf.build_research_protocol(
            _dataset()
        )
    )

    assert (
        "sealed_forward"
        not in result
    )

    manifest = result[
        "sealed_forward_manifest"
    ]

    assert (
        "rows"
        in manifest
    )

    assert (
        "fingerprint"
        in manifest
    )

    assert (
        "labels"
        not in manifest
    )

    assert (
        "performance"
        not in manifest
    )


def test_sufficient_unseen_evidence_is_reported():
    result = (
        wf.build_research_protocol(
            _dataset(100)
        )
    )

    assert (
        result[
            "validation_ready"
        ]
        is True
    )

    assert (
        result[
            "unseen_evidence_sufficient"
        ]
        is True
    )

    assert (
        result["status"]
        == "READY"
    )


def test_small_dataset_fails_readiness_closed():
    result = (
        wf.build_research_protocol(
            _dataset(20)
        )
    )

    assert (
        result[
            "validation_ready"
        ]
        is False
    )

    assert (
        result[
            "unseen_evidence_sufficient"
        ]
        is False
    )

    assert (
        result["status"]
        == "COLLECTING"
    )

    assert result[
        "blocking_reasons"
    ]


def test_fingerprints_exist_for_all_partitions():
    result = (
        wf.build_research_protocol(
            _dataset()
        )
    )

    for name in (
        "development",
        "validation",
        "sealed_forward_manifest",
    ):
        fingerprint = (
            result[name][
                "fingerprint"
            ]
        )

        assert isinstance(
            fingerprint,
            str,
        )

        assert len(
            fingerprint
        ) == 64


def test_status_reads_paper_history_without_mutation(
    tmp_path,
):
    path = (
        tmp_path
        / "paper.json"
    )

    payload = {
        "closed_trades": [
            _trade(index)
            for index in range(
                100
            )
        ]
    }

    path.write_text(
        json.dumps(
            payload,
            indent=2,
        ),
        encoding="utf-8",
    )

    before = path.read_bytes()

    result = wf.status(
        path
    )

    after = path.read_bytes()

    assert before == after

    assert (
        result[
            "usable_learning_rows"
        ]
        == 100
    )

    assert (
        result["status"]
        == "READY"
    )


def test_status_with_no_history_collects(
    tmp_path,
):
    path = (
        tmp_path
        / "missing.json"
    )

    result = wf.status(
        path
    )

    assert (
        result["status"]
        == "COLLECTING"
    )

    assert (
        result[
            "validation_ready"
        ]
        is False
    )

    assert (
        result[
            "unseen_evidence_sufficient"
        ]
        is False
    )


def test_protocol_never_grants_promotion_authority():
    result = (
        wf.build_research_protocol(
            _dataset()
        )
    )

    assert (
        result[
            "production_champion_mutation_allowed"
        ]
        is False
    )

    assert (
        result[
            "automatic_production_promotion_allowed"
        ]
        is False
    )

    assert (
        result[
            "protocol"
        ][
            "promotion_remains_manual"
        ]
        is True
    )


def test_validation_cannot_select_parameters():
    result = (
        wf.build_research_protocol(
            _dataset()
        )
    )

    assert (
        result[
            "validation_selection_allowed"
        ]
        is False
    )

    assert (
        result[
            "protocol"
        ][
            "validation_can_select_parameters"
        ]
        is False
    )


def test_sealed_forward_cannot_tune_parameters():
    result = (
        wf.build_research_protocol(
            _dataset()
        )
    )

    assert (
        result[
            "sealed_forward_tuning_allowed"
        ]
        is False
    )

    assert (
        result[
            "sealed_forward_performance_exposed"
        ]
        is False
    )

    assert (
        result[
            "sealed_forward_opened"
        ]
        is False
    )
