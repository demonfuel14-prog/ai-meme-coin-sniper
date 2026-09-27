from python.score_component_analysis import (
    SCORE_COMPONENT_ANALYSIS_VERSION,
    analyze_score_components,
    build_score_component_snapshot,
)


def _features(
    liquidity=20_000,
    volume=50_000,
    buys=300,
    sells=200,
    score=80,
):
    return {
        "liquidity_at_entry": liquidity,
        "volume_24h_at_entry": volume,
        "buys_at_entry": buys,
        "sells_at_entry": sells,
        "score": score,
    }


def _row(features, pnl, outcome):
    return {
        "features": features,
        "labels": {
            "realized_pnl_usd": pnl,
            "outcome": outcome,
        },
    }


def test_reconstructs_full_80_point_score():
    result = build_score_component_snapshot(
        _features()
    )

    assert result["liquidity_points"] == 30
    assert result["volume_points"] == 30
    assert result["transaction_points"] == 20
    assert result["buy_sell_ratio"] == 1.5
    assert result["reconstructed_score"] == 80
    assert result["score_match"] is True


def test_liquidity_component_boundaries():
    assert (
        build_score_component_snapshot(
            _features(liquidity=9_999)
        )["liquidity_points"]
        == 0
    )

    assert (
        build_score_component_snapshot(
            _features(liquidity=10_000)
        )["liquidity_points"]
        == 15
    )

    assert (
        build_score_component_snapshot(
            _features(liquidity=15_000)
        )["liquidity_points"]
        == 30
    )

    assert (
        build_score_component_snapshot(
            _features(liquidity=25_000)
        )["liquidity_points"]
        == 15
    )


def test_volume_exclusion_reconstructs_zero():
    result = build_score_component_snapshot(
        _features(
            volume=150_000,
            score=0,
        )
    )

    assert result["volume_exclusion_filter"] is True
    assert result["reconstructed_score"] == 0
    assert result["score_match"] is True


def test_buy_pressure_filter_reconstructs_zero():
    result = build_score_component_snapshot(
        _features(
            buys=100,
            sells=100,
            score=0,
        )
    )

    assert result["buy_pressure_filter"] is True
    assert result["reconstructed_score"] == 0
    assert result["score_match"] is True


def test_missing_market_data_is_not_fabricated():
    result = build_score_component_snapshot(
        {
            "liquidity_at_entry": 20_000,
            "score": 65,
        }
    )

    assert result["liquidity_points"] == 30
    assert result["volume_points"] is None
    assert result["transaction_points"] is None
    assert result["buy_sell_ratio"] is None
    assert result["reconstructed_score"] is None
    assert result["score_match"] is None


def test_component_analysis_uses_available_history():
    dataset = {
        "rows": [
            _row(
                {
                    "liquidity_at_entry": 20_000,
                    "score": 65,
                },
                10,
                "win",
            ),
            _row(
                {
                    "liquidity_at_entry": 30_000,
                    "score": 65,
                },
                -10,
                "loss",
            ),
        ]
    }

    report = analyze_score_components(
        dataset,
        minimum_samples=2,
    )

    assert (
        report["analysis_version"]
        == SCORE_COMPONENT_ANALYSIS_VERSION
    )
    assert (
        "liquidity_points"
        in report["usable_components"]
    )
    assert (
        "volume_points"
        in report["unavailable_components"]
    )
    assert (
        report["score_reconstruction"]["audited"]
        == 0
    )


def test_score_reconstruction_audit_detects_mismatch():
    dataset = {
        "rows": [
            _row(
                _features(score=80),
                10,
                "win",
            ),
            _row(
                _features(score=65),
                -10,
                "loss",
            ),
        ]
    }

    report = analyze_score_components(
        dataset,
        minimum_samples=1,
    )

    audit = report["score_reconstruction"]

    assert audit["audited"] == 2
    assert audit["matches"] == 1
    assert audit["mismatches"] == 1
    assert audit["match_pct"] == 50.0

def test_hard_filter_coverage_distinguishes_unknown_from_false():
    dataset = {
        "rows": [
            _row(
                {
                    "liquidity_at_entry": 20_000,
                    "score": 65,
                },
                10,
                "win",
            ),
        ]
    }

    report = analyze_score_components(
        dataset,
        minimum_samples=1,
    )

    assert (
        report["hard_filter_counts"][
            "high_transaction_filter"
        ]
        == 0
    )
    assert (
        report["hard_filter_evaluated"][
            "high_transaction_filter"
        ]
        == 0
    )
    assert (
        report["hard_filter_evaluated"][
            "volume_exclusion_filter"
        ]
        == 0
    )
    assert (
        report["hard_filter_evaluated"][
            "buy_pressure_filter"
        ]
        == 0
    )
