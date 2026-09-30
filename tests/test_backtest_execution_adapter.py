from python.backtest_execution_adapter import BacktestExecutionAdapter
from python.execution_simulator import EXECUTION_LOG_PATH


def snapshot_log():
    if EXECUTION_LOG_PATH.exists():
        return EXECUTION_LOG_PATH.read_bytes()
    return None


def test_seeded_execution_is_deterministic():
    adapter = BacktestExecutionAdapter()

    first = adapter.execute(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=50000.0,
        simulation_seed=0,
    )

    second = adapter.execute(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=50000.0,
        simulation_seed=0,
    )

    assert first == second
    assert first.simulation_seed == 0


def test_backtest_execution_never_logs_runtime_execution():
    before = snapshot_log()

    BacktestExecutionAdapter().execute(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=50000.0,
        simulation_seed=0,
    )

    after = snapshot_log()
    assert after == before


def test_execution_contains_realism_fields():
    result = BacktestExecutionAdapter().execute(
        side="buy",
        market_price=1.0,
        requested_usd=100.0,
        liquidity_usd=50000.0,
        simulation_seed=0,
    )

    assert result.latency_ms >= 0
    assert result.total_fees_usd >= 0
    assert result.slippage_pct >= 0
    assert isinstance(result.partial_fill, bool)