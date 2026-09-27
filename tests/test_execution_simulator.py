import json

import pytest

import python.execution_simulator as sim


def test_execution_model_is_v1():
    config = sim.get_execution_model_config()

    assert config["version"] == "execution_v1"
    assert config["default_network_fee_usd"] == 0.01
    assert config["default_trading_fee_pct"] == 0.003
    assert config["min_latency_ms"] == 100
    assert config["max_latency_ms"] == 1500
    assert config["min_liquidity_usd"] == 5000.0
    assert config["max_order_liquidity_ratio"] == 0.02


def test_basic_slippage_without_liquidity():
    slippage = sim.calculate_slippage(
        requested_usd=100.0,
        liquidity_usd=None,
    )

    assert slippage == pytest.approx(0.005)


def test_liquidity_increases_slippage():
    low_impact = sim.calculate_slippage(
        requested_usd=100.0,
        liquidity_usd=100000.0,
    )

    high_impact = sim.calculate_slippage(
        requested_usd=100.0,
        liquidity_usd=10000.0,
    )

    assert high_impact > low_impact
    assert high_impact <= sim.MAX_SLIPPAGE_PCT


def test_buy_rejects_insufficient_liquidity():
    result = sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=4999.0,
        simulation_seed=0,
    )

    assert result.success is False
    assert result.filled_usd == 0.0
    assert result.failure_reason == "insufficient_liquidity"


def test_buy_rejects_order_too_large_for_liquidity():
    result = sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=300.0,
        liquidity_usd=10000.0,
        simulation_seed=0,
    )

    assert result.success is False
    assert result.failure_reason == (
        "order_too_large_for_liquidity"
    )


def test_successful_buy_accounts_for_fees():
    result = sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=0,
    )

    assert result.success is True
    assert result.filled_usd == pytest.approx(100.0)

    assert result.trading_fee_usd == pytest.approx(
        0.30
    )

    assert result.network_fee_usd == pytest.approx(
        0.01
    )

    assert result.total_fees_usd == pytest.approx(
        0.31
    )

    assert result.cash_change_usd == pytest.approx(
        -100.31
    )

    assert result.execution_price > 0
    assert result.token_amount > 0


def test_successful_sell_accounts_for_fees():
    result = sim.simulate_execution(
        side="sell",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=0,
    )

    assert result.success is True
    assert result.filled_usd == pytest.approx(100.0)

    assert result.total_fees_usd == pytest.approx(
        0.31
    )

    assert result.cash_change_usd == pytest.approx(
        99.69
    )


def test_execution_latency_stays_inside_v1_bounds():
    result = sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=0,
    )

    assert (
        sim.MIN_LATENCY_MS
        <= result.latency_ms
        <= sim.MAX_LATENCY_MS
    )

    assert abs(
        result.latency_price_move_pct
    ) <= sim.MAX_LATENCY_PRICE_MOVE_PCT


def test_transaction_failure_is_accounted_for():
    # Seed 15 deterministically triggers the
    # execution_v1 transaction-failure path.
    result = sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=15,
    )

    assert result.success is False
    assert result.failure_reason == "transaction_failed"
    assert result.filled_usd == 0.0

    assert result.total_fees_usd == pytest.approx(
        sim.DEFAULT_NETWORK_FEE_USD
    )

    assert result.cash_change_usd == pytest.approx(
        -sim.DEFAULT_NETWORK_FEE_USD
    )


def test_random_partial_fill():
    # Seed 34 deterministically triggers the
    # execution_v1 random partial-fill path.
    result = sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=34,
    )

    assert result.success is True
    assert result.partial_fill is True

    assert 0 < result.filled_usd < 100.0

    assert (
        sim.MIN_PARTIAL_FILL_PCT * 100.0
        <= result.filled_usd
        <= sim.MAX_PARTIAL_FILL_PCT * 100.0
    )


def test_low_liquidity_sell_can_unwind():
    result = sim.simulate_execution(
        side="sell",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=1000.0,
        simulation_seed=0,
    )

    assert result.success is True
    assert result.partial_fill is True

    max_allowed_fill = (
        1000.0
        * sim.MAX_ORDER_LIQUIDITY_RATIO
    )

    assert result.filled_usd == pytest.approx(
        max_allowed_fill
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {
            "side": "hold",
            "market_price": 1.0,
            "requested_usd": 100.0,
        },
        {
            "side": "buy",
            "market_price": 0.0,
            "requested_usd": 100.0,
        },
        {
            "side": "buy",
            "market_price": 1.0,
            "requested_usd": 0.0,
        },
    ],
)
def test_invalid_inputs_raise_value_error(kwargs):
    with pytest.raises(ValueError):
        sim.simulate_execution(**kwargs)


def test_same_seed_produces_same_execution_behavior():
    first = sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=0,
    )

    second = sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=0,
    )

    assert first.success == second.success
    assert first.filled_usd == second.filled_usd
    assert first.slippage_pct == second.slippage_pct
    assert first.latency_ms == second.latency_ms

    assert (
        first.latency_price_move_pct
        == second.latency_price_move_pct
    )

    assert first.execution_price == second.execution_price
    assert first.total_fees_usd == second.total_fees_usd
    assert first.cash_change_usd == second.cash_change_usd


def test_execution_logging_uses_isolated_file(
    tmp_path,
    monkeypatch,
):
    log_path = tmp_path / "execution_test.jsonl"

    monkeypatch.setattr(
        sim,
        "EXECUTION_LOG_PATH",
        log_path,
    )

    sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=0,
        log_execution=True,
    )

    sim.simulate_execution(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=10000.0,
        simulation_seed=15,
        log_execution=True,
    )

    lines = log_path.read_text(
        encoding="utf-8"
    ).splitlines()

    assert len(lines) == 2

    records = [
        json.loads(line)
        for line in lines
    ]

    assert records[0]["success"] is True
    assert records[1]["success"] is False

    assert records[1]["failure_reason"] == (
        "transaction_failed"
    )

def test_buy_execution_stress_invariants():
    for seed in range(1000):
        result = sim.simulate_execution(
            side="buy",
            market_price=1.0,
            requested_usd=100.0,
            liquidity_usd=10000.0,
            simulation_seed=seed,
        )

        if not result.success:
            assert result.failure_reason == (
                "transaction_failed"
            )
            assert result.filled_usd == 0.0
            assert result.total_fees_usd == pytest.approx(
                sim.DEFAULT_NETWORK_FEE_USD
            )
            assert result.cash_change_usd == pytest.approx(
                -sim.DEFAULT_NETWORK_FEE_USD
            )
            continue

        assert 0 < result.filled_usd <= 100.0
        assert result.execution_price > 0
        assert result.token_amount > 0

        assert (
            sim.MIN_LATENCY_MS
            <= result.latency_ms
            <= sim.MAX_LATENCY_MS
        )

        assert (
            sim.DEFAULT_SLIPPAGE_PCT
            <= result.slippage_pct
            <= sim.MAX_SLIPPAGE_PCT
        )

        expected_trading_fee = (
            result.filled_usd
            * sim.DEFAULT_TRADING_FEE_PCT
        )

        expected_total_fees = (
            expected_trading_fee
            + sim.DEFAULT_NETWORK_FEE_USD
        )

        assert result.trading_fee_usd == pytest.approx(
            expected_trading_fee
        )

        assert result.total_fees_usd == pytest.approx(
            expected_total_fees
        )

        assert result.cash_change_usd == pytest.approx(
            -(
                result.filled_usd
                + result.total_fees_usd
            )
        )

        assert result.token_amount == pytest.approx(
            result.filled_usd
            / result.execution_price
        )


def test_sell_execution_stress_invariants():
    for seed in range(1000):
        result = sim.simulate_execution(
            side="sell",
            market_price=1.0,
            requested_usd=100.0,
            liquidity_usd=1000.0,
            simulation_seed=seed,
        )

        if not result.success:
            assert result.failure_reason == (
                "transaction_failed"
            )
            assert result.filled_usd == 0.0
            assert result.cash_change_usd == pytest.approx(
                -sim.DEFAULT_NETWORK_FEE_USD
            )
            continue

        max_liquidity_fill = (
            1000.0
            * sim.MAX_ORDER_LIQUIDITY_RATIO
        )

        assert 0 < result.filled_usd <= (
            max_liquidity_fill
        )

        assert result.partial_fill is True
        assert result.execution_price > 0

        assert (
            sim.MIN_LATENCY_MS
            <= result.latency_ms
            <= sim.MAX_LATENCY_MS
        )

        assert result.cash_change_usd == pytest.approx(
            result.filled_usd
            - result.total_fees_usd
        )

        assert result.token_amount == pytest.approx(
            result.filled_usd
            / result.execution_price
        )