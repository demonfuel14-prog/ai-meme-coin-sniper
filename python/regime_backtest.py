from dataclasses import dataclass

from python.advanced_backtest_engine import AdvancedBacktestEngine
from python.backtest_execution_adapter import BacktestExecutionAdapter
from python.backtest_position import apply_sell, open_position
from python.market_regime_classifier import (
    MarketRegimeClassifier,
    MarketRegimeSnapshot,
)
from python.multi_token_chronological_replay import (
    MultiTokenChronologicalReplay,
)

REGIME_BACKTEST_VERSION = "regime_backtest_evidence_v1"


@dataclass(frozen=True)
class RecordedBacktestExecution:
    event_index: int
    side: str
    outcome: object


class RecordingExecutionAdapter:
    def __init__(self, *, base_seed, delegate=None):
        self.base_seed = int(base_seed)
        self.delegate = delegate or BacktestExecutionAdapter()
        self.records = []

    def execute(
        self,
        *,
        side,
        market_price,
        requested_usd,
        liquidity_usd,
        simulation_seed,
    ):
        side_offset = 1 if side == "sell" else 0
        delta = simulation_seed - self.base_seed - side_offset

        if delta < 0 or delta % 2:
            raise ValueError("execution seed cannot map to replay event")

        event_index = delta // 2

        outcome = self.delegate.execute(
            side=side,
            market_price=market_price,
            requested_usd=requested_usd,
            liquidity_usd=liquidity_usd,
            simulation_seed=simulation_seed,
        )

        self.records.append(
            RecordedBacktestExecution(
                event_index=event_index,
                side=side,
                outcome=outcome,
            )
        )

        return outcome


@dataclass(frozen=True)
class RegimeTradeRecord:
    address: str
    symbol: str
    entry_timestamp: str
    exit_timestamp: str
    entry_regime: str
    exit_regime: str
    initial_cost_basis_usd: float
    realized_pnl_usd: float
    realized_pnl_pct: float


@dataclass(frozen=True)
class RegimeBacktestEvidence:
    version: str
    base_result: object
    regimes: tuple[MarketRegimeSnapshot, ...]
    trades: tuple[RegimeTradeRecord, ...]


class RegimeBacktestRunner:
    version = REGIME_BACKTEST_VERSION

    def run(
        self,
        *,
        dataset_id,
        rows,
        config,
        regime_rows=None,
        regime_config=None,
    ):
        execution_rows = tuple(dict(row) for row in rows)

        classification_rows = (
            execution_rows
            if regime_rows is None
            else tuple(dict(row) for row in regime_rows)
        )

        classifier = MarketRegimeClassifier(regime_config)

        regimes = classifier.classify(
            classification_rows
        )

        regime_map = {
            (item.address, item.timestamp): item
            for item in regimes
        }

        replay = tuple(
            MultiTokenChronologicalReplay(execution_rows)
        )

        event_map = {
            event.index: event
            for event in replay
        }

        execution_keys = {
            (event.address, event.timestamp)
            for event in replay
        }

        if execution_keys != set(regime_map):
            raise ValueError(
                "execution and regime evidence identities differ"
            )

        recorder = RecordingExecutionAdapter(
            base_seed=config.simulation_seed,
        )

        engine = AdvancedBacktestEngine(
            execution_adapter=recorder,
        )

        base_result = engine.run(
            dataset_id=dataset_id,
            rows=execution_rows,
            config=config,
        )

        positions = {}
        entry_context = {}
        trades = []

        for record in recorder.records:
            event = event_map[record.event_index]
            row = event.row
            key = (event.address, event.timestamp)
            regime = regime_map[key]
            execution = record.outcome

            if not execution.success:
                continue

            if record.side == "buy":
                position = open_position(
                    address=event.address,
                    symbol=row["symbol"],
                    timestamp=row["timestamp"],
                    execution=execution,
                )

                positions[event.address] = position
                entry_context[event.address] = regime
                continue

            if record.side != "sell":
                raise ValueError("unknown execution side")

            if event.address not in positions:
                raise ValueError(
                    "recorded sell has no reconstructed position"
                )

            result = apply_sell(
                positions[event.address],
                execution,
            )

            positions[event.address] = result.position

            if result.closed:
                position = result.position
                entry_regime = entry_context[event.address]

                basis = position.initial_cost_basis_usd

                realized_pct = (
                    position.realized_pnl_usd
                    / basis
                    * 100.0
                )

                trades.append(
                    RegimeTradeRecord(
                        address=event.address,
                        symbol=position.symbol,
                        entry_timestamp=position.entry_timestamp,
                        exit_timestamp=event.timestamp,
                        entry_regime=entry_regime.composite_regime,
                        exit_regime=regime.composite_regime,
                        initial_cost_basis_usd=basis,
                        realized_pnl_usd=position.realized_pnl_usd,
                        realized_pnl_pct=realized_pct,
                    )
                )

                del positions[event.address]
                del entry_context[event.address]

        return RegimeBacktestEvidence(
            version=self.version,
            base_result=base_result,
            regimes=regimes,
            trades=tuple(trades),
        )
