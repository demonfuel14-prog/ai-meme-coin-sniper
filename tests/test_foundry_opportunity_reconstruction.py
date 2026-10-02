from __future__ import annotations

import json

from pathlib import Path

from python.foundry_historical_ingestion import (
    describe_source,
    normalize_source,
)

from python.foundry_opportunity_reconstruction import (
    AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED,
    CHAMPION_MUTATION_ALLOWED,
    CORRELATION_SCHEMA_VERSION,
    DEFAULT_MAX_LINK_AGE_SECONDS,
    PAPER_HISTORY_MUTATION_ALLOWED,
    REAL_MONEY_EXECUTION_ALLOWED,
    READ_ONLY,
    RECONSTRUCTION_VERSION,
    WALLET_AUTHORITY,
    reconstruct_opportunities,
    reconstruction_contract_manifest,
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


def market_records(
    tmp_path: Path,
    tokens,
):
    path = write_json(
        tmp_path
        / "phase22_market_observations.json",
        {
            "tokens": tokens,
        },
    )

    return normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )


def counterfactual_records(
    tmp_path: Path,
    records,
):
    path = write_json(
        tmp_path
        / "phase22_counterfactual_state.json",
        {
            "records": records,
        },
    )

    return normalize_source(
        describe_source(
            path,
            root=tmp_path,
        )
    )


def test_01_versioned_contract():
    assert (
        RECONSTRUCTION_VERSION
        == "phase24_foundry_opportunity_reconstruction_v1"
    )

    assert (
        CORRELATION_SCHEMA_VERSION
        == "phase24_foundry_correlation_link_v1"
    )

    assert (
        DEFAULT_MAX_LINK_AGE_SECONDS
        == 1800
    )


def test_02_one_market_record_one_opportunity(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                    "price": 1.0,
                    "liquidity_usd": 50000,
                },
            ],
        },
    )

    result = reconstruct_opportunities(
        market
    )

    assert len(result.opportunities) == 1
    assert result.independent_sample_count == 1
    assert len(result.links) == 0

    opportunity = result.opportunities[0]

    assert opportunity.token_address == "A"

    assert (
        opportunity.independent_sample_contribution
        == 1
    )


def test_03_same_token_time_does_not_inflate_samples(
    tmp_path,
):
    first = market_records(
        tmp_path / "first",
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                    "price": 1.0,
                },
            ],
        },
    )

    second = market_records(
        tmp_path / "second",
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00+00:00",
                    "price": 1.0,
                },
            ],
        },
    )

    result = reconstruct_opportunities(
        [
            *first,
            *second,
        ]
    )

    assert result.independent_sample_count == 1

    assert (
        len(
            result.opportunities[0]
            .market_evidence_ids
        )
        == 2
    )


def test_04_two_times_are_two_opportunities(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                    "price": 1.0,
                },
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:01:00Z",
                    "price": 1.1,
                },
            ],
        },
    )

    result = reconstruct_opportunities(
        market
    )

    assert result.independent_sample_count == 2


def test_05_two_tokens_are_two_opportunities(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
            "B": [
                {
                    "token_address": "B",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    result = reconstruct_opportunities(
        market
    )

    assert result.independent_sample_count == 2


def test_06_missing_explicit_token_address_is_unresolved(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "ContainerKey": [
                {
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    result = reconstruct_opportunities(
        market
    )

    assert result.independent_sample_count == 0
    assert len(result.unresolved) == 1

    assert (
        result.unresolved[0].reason
        == "market_missing_explicit_token_address"
    )


def test_07_missing_market_time_is_unresolved(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "price": 1.0,
                },
            ],
        },
    )

    result = reconstruct_opportunities(
        market
    )

    assert result.independent_sample_count == 0

    assert (
        result.unresolved[0].reason
        == "market_missing_observation_time"
    )


def test_08_counterfactual_links_to_same_token_opportunity(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    counterfactual = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:00:10Z",
                "decision": "REJECT",
            },
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *counterfactual,
        ]
    )

    assert result.independent_sample_count == 1
    assert len(result.links) == 1

    link = result.links[0]

    assert link.link_type == "counterfactual"

    assert (
        link.opportunity_id
        == result.opportunities[0].opportunity_id
    )

    assert (
        link.independent_sample_contribution
        == 0
    )


def test_09_fixed_and_trailing_share_opportunity(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                    "price": 1.0,
                },
            ],
        },
    )

    variants = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:00:10Z",
                "outcome_type":
                    "fixed_tp_sl",
                "after_fee_pnl_usd":
                    4.0,
            },
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:00:10Z",
                "outcome_type":
                    "trailing_tp_sl",
                "after_fee_pnl_usd":
                    6.0,
            },
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *variants,
        ]
    )

    assert result.independent_sample_count == 1
    assert len(result.links) == 2

    assert len({
        link.opportunity_id
        for link in result.links
    }) == 1

    assert len({
        link.correlation_group_id
        for link in result.links
    }) == 1


def test_10_ten_thousand_strategy_results_still_one_sample(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    variants = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:00:10Z",
                "strategy_id":
                    f"strategy_{index}",
                "decision":
                    (
                        "ENTER"
                        if index % 3 == 0
                        else "WAIT"
                        if index % 3 == 1
                        else "REJECT"
                    ),
            }
            for index in range(10_000)
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *variants,
        ]
    )

    assert result.independent_sample_count == 1
    assert len(result.links) == 10_000

    assert sum(
        link.independent_sample_contribution
        for link in result.links
    ) == 0


def test_11_latest_prior_opportunity_is_selected(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:05:00Z",
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:06:00Z",
            },
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *evidence,
        ]
    )

    assert len(result.links) == 1

    assert (
        result.links[0].opportunity_observed_at
        == "2026-10-01T10:05:00.000000Z"
    )


def test_12_future_market_opportunity_never_links_backward(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:10:00Z",
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:05:00Z",
            },
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *evidence,
        ]
    )

    assert len(result.links) == 0

    assert any(
        item.reason
        == "future_market_opportunity_not_allowed"
        for item in result.unresolved
    )


def test_13_link_window_is_bounded(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T11:00:00Z",
            },
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *evidence,
        ],
        max_link_age_seconds=1800,
    )

    assert len(result.links) == 0

    assert any(
        item.reason
        == "market_opportunity_outside_link_window"
        for item in result.unresolved
    )


def test_14_wrong_token_never_links(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "B",
                "decision_at":
                    "2026-10-01T10:00:10Z",
            },
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *evidence,
        ]
    )

    assert len(result.links) == 0

    assert any(
        item.reason
        == "no_market_opportunity_for_token"
        for item in result.unresolved
    )


def test_15_missing_correlated_token_is_unresolved(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "decision_at":
                    "2026-10-01T10:00:10Z",
            },
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *evidence,
        ]
    )

    assert len(result.links) == 0

    assert any(
        item.reason
        == "correlated_evidence_missing_explicit_token_address"
        for item in result.unresolved
    )


def test_16_closed_trade_uses_entry_time_not_exit_time(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T11:00:00Z",
                },
            ],
        },
    )

    paper_path = write_json(
        tmp_path
        / "paper_trade_history.json",
        {
            "epoch_id": "epoch",
            "closed_trades": [
                {
                    "token_address": "A",
                    "opened_at":
                        "2026-10-01T10:00:10Z",
                    "closed_at":
                        "2026-10-01T11:00:10Z",
                },
            ],
            "open_positions": [],
        },
    )

    paper = normalize_source(
        describe_source(
            paper_path,
            root=tmp_path,
        )
    )

    result = reconstruct_opportunities(
        [
            *market,
            *paper,
        ]
    )

    assert len(result.links) == 1

    assert (
        result.links[0].opportunity_observed_at
        == "2026-10-01T10:00:00.000000Z"
    )

    assert (
        result.links[0].link_type
        == "realized_outcome"
    )


def test_17_closed_trade_with_only_exit_time_is_not_guessed(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T11:00:00Z",
                },
            ],
        },
    )

    paper_path = write_json(
        tmp_path
        / "paper_trade_history.json",
        {
            "epoch_id": "epoch",
            "closed_trades": [
                {
                    "token_address": "A",
                    "closed_at":
                        "2026-10-01T11:00:10Z",
                },
            ],
            "open_positions": [],
        },
    )

    paper = normalize_source(
        describe_source(
            paper_path,
            root=tmp_path,
        )
    )

    result = reconstruct_opportunities(
        [
            *market,
            *paper,
        ]
    )

    assert len(result.links) == 0

    assert any(
        item.reason
        == "correlated_evidence_missing_entry_or_decision_time"
        for item in result.unresolved
    )


def test_18_open_position_is_context_not_realized(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    paper_path = write_json(
        tmp_path
        / "paper_trade_history.json",
        {
            "epoch_id": "epoch",
            "closed_trades": [],
            "open_positions": [
                {
                    "token_address": "A",
                    "opened_at":
                        "2026-10-01T10:00:10Z",
                },
            ],
        },
    )

    paper = normalize_source(
        describe_source(
            paper_path,
            root=tmp_path,
        )
    )

    result = reconstruct_opportunities(
        [
            *market,
            *paper,
        ]
    )

    assert len(result.links) == 1

    assert (
        result.links[0].link_type
        == "open_position_context"
    )

    assert (
        result.links[0]
        .independent_sample_contribution
        == 0
    )


def test_19_input_order_does_not_change_result(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                    "price": 1.0,
                },
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:01:00Z",
                    "price": 1.1,
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:01:10Z",
            },
        ],
    )

    records = [
        *market,
        *evidence,
    ]

    forward = reconstruct_opportunities(
        records
    )

    reverse = reconstruct_opportunities(
        list(reversed(records))
    )

    assert forward == reverse


def test_20_duplicate_evidence_id_does_not_duplicate_link(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:00:10Z",
            },
        ],
    )

    duplicated = [
        *market,
        *evidence,
        *evidence,
        *evidence,
    ]

    result = reconstruct_opportunities(
        duplicated
    )

    assert result.independent_sample_count == 1
    assert len(result.links) == 1


def test_21_feature_availability_is_market_time(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                    "price": 1.0,
                    "liquidity_usd": 50000,
                },
            ],
        },
    )

    result = reconstruct_opportunities(
        market
    )

    opportunity = result.opportunities[0]

    assert (
        opportunity.feature_available_at[
            "price"
        ]
        == "2026-10-01T10:00:00.000000Z"
    )

    assert (
        opportunity.feature_available_at[
            "liquidity_usd"
        ]
        == "2026-10-01T10:00:00.000000Z"
    )


def test_22_correlation_group_is_stable(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                    "price": 1.0,
                },
            ],
        },
    )

    first = reconstruct_opportunities(
        market
    )

    second = reconstruct_opportunities(
        market
    )

    assert (
        first.opportunities[0]
        .correlation_group_id
        == second.opportunities[0]
        .correlation_group_id
    )


def test_23_bundle_contains_correlated_evidence(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:00:10Z",
            },
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:00:20Z",
            },
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *evidence,
        ]
    )

    assert len(result.bundles) == 1

    assert (
        len(
            result.bundles[0]
            .counterfactual_evidence_ids
        )
        == 2
    )

    assert (
        len(
            result.bundles[0]
            .correlated_evidence_ids
        )
        == 2
    )


def test_24_manifest_reports_independent_count_not_link_count(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    evidence = counterfactual_records(
        tmp_path,
        [
            {
                "token_address": "A",
                "decision_at":
                    "2026-10-01T10:00:10Z",
                    "strategy_id":
                        f"s{index}",
            }
            for index in range(100)
        ],
    )

    result = reconstruct_opportunities(
        [
            *market,
            *evidence,
        ]
    )

    manifest = result.manifest()

    assert (
        manifest[
            "independent_opportunities"
        ]
        == 1
    )

    assert (
        manifest[
            "correlated_evidence"
        ]
        == 100
    )


def test_25_zero_authority():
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


def test_26_contract_manifest_safety():
    manifest = (
        reconstruction_contract_manifest()
    )

    rules = manifest["rules"]

    assert (
        rules[
            "one_token_time_market_snapshot_one_independent_sample"
        ]
        is True
    )

    assert (
        rules[
            "future_opportunity_linking"
        ]
        is False
    )

    assert (
        rules[
            "strategy_decisions_add_independent_samples"
        ]
        is False
    )

    assert (
        rules[
            "counterfactuals_add_independent_samples"
        ]
        is False
    )

    assert (
        rules[
            "fixed_and_trailing_variants_share_underlying_opportunity"
        ]
        is True
    )

    assert (
        rules[
            "closed_trade_exit_time_not_used_as_entry_identity"
        ]
        is True
    )

    assert (
        rules[
            "production_promotion_authority"
        ]
        is False
    )

    assert (
        rules[
            "wallet_authority"
        ]
        is False
    )


def test_27_negative_link_window_rejected(
    tmp_path,
):
    market = market_records(
        tmp_path,
        {
            "A": [
                {
                    "token_address": "A",
                    "observed_at":
                        "2026-10-01T10:00:00Z",
                },
            ],
        },
    )

    try:
        reconstruct_opportunities(
            market,
            max_link_age_seconds=-1,
        )

    except ValueError as exc:
        assert (
            "max_link_age_seconds"
            in str(exc)
        )

    else:
        raise AssertionError(
            "Negative link window was accepted."
        )