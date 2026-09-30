from dataclasses import dataclass

REGIME_TRANSITION_VERSION = "regime_transition_analysis_v1"


@dataclass(frozen=True)
class RegimeTransition:
    from_regime: str
    to_regime: str
    count: int


@dataclass(frozen=True)
class TradeRegimeTransition:
    entry_regime: str
    exit_regime: str
    trade_count: int
    realized_pnl_usd: float


def analyze_observation_transitions(regimes):
    previous = {}
    counts = {}

    for snapshot in regimes:
        before = previous.get(snapshot.address)

        if before is not None:
            key = (
                before.composite_regime,
                snapshot.composite_regime,
            )

            counts[key] = counts.get(key, 0) + 1

        previous[snapshot.address] = snapshot

    return tuple(
        RegimeTransition(
            from_regime=key[0],
            to_regime=key[1],
            count=counts[key],
        )
        for key in sorted(counts)
    )


def analyze_trade_transitions(trades):
    groups = {}

    for trade in trades:
        key = (
            trade.entry_regime,
            trade.exit_regime,
        )

        groups.setdefault(key, []).append(
            trade.realized_pnl_usd
        )

    return tuple(
        TradeRegimeTransition(
            entry_regime=key[0],
            exit_regime=key[1],
            trade_count=len(groups[key]),
            realized_pnl_usd=sum(groups[key]),
        )
        for key in sorted(groups)
    )
