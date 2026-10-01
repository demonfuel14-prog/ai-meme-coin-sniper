from __future__ import annotations

import json
import math

from collections import Counter
from pathlib import Path
from typing import Any, Iterable


from python import (
    market_regime_classifier as phase9_classifier,
)

from python.entry_confirmation_engine import (
    status as entry_confirmation_status,
)

from python.phase22_winrate_intelligence import (
    MARKET_STATE_PATH,
    PAPER_HISTORY_PATH,
    RESEARCH_STATE_PATH,
    classify_regime,
    load_market_state,
    repeated_snapshot_features,
)


VERSION = (
    "phase24_market_regime_intelligence_v1"
)


PHASE9_COMPONENTS = (
    "market_regime_contract",
    "market_regime_config",
    "regime_features",
    "regime_lookahead_guard",
    "volatility_regime",
    "trend_regime",
    "liquidity_regime",
    "activity_regime",
    "market_regime_classifier",
)


def contract() -> dict[str, Any]:
    return {
        "version": VERSION,
        "simulation_only": True,
        "research_only": True,
        "controls_entries": False,
        "regime_controls_entries": False,
        "production_champion_mutation_allowed": False,
        "automatic_production_promotion_allowed": False,
        "live_execution_allowed": False,
        "historical_regime_engine": (
            "phase9_market_regime_classifier"
        ),
        "live_regime_engine": (
            "phase22_winrate_intelligence"
        ),
        "phase9_components": list(
            PHASE9_COMPONENTS
        ),
    }


def _number(
    value: Any,
) -> float | None:
    try:
        result = float(
            value
        )
    except (
        TypeError,
        ValueError,
    ):
        return None

    if not math.isfinite(
        result
    ):
        return None

    return result


def phase9_bridge_status() -> dict[str, Any]:
    classifier_type = getattr(
        phase9_classifier,
        "MarketRegimeClassifier",
        None,
    )

    if classifier_type is None:
        return {
            "available": False,
            "classifier": None,
            "version": None,
        }

    version = getattr(
        phase9_classifier,
        "MARKET_REGIME_CLASSIFIER_VERSION",
        None,
    )

    return {
        "available": True,
        "classifier": (
            "MarketRegimeClassifier"
        ),
        "version": version,
    }


def classify_phase9_rows(
    rows: Iterable[Any],
):
    classifier_type = getattr(
        phase9_classifier,
        "MarketRegimeClassifier",
        None,
    )

    if classifier_type is None:
        raise RuntimeError(
            "Phase 9 MarketRegimeClassifier "
            "is unavailable."
        )

    classifier = (
        classifier_type()
    )

    return classifier.classify(
        rows
    )


def _extract_addresses(
    state: dict[str, Any],
) -> list[str]:
    tokens = (
        state.get("tokens")
        or {}
    )

    addresses: set[str] = set()

    if isinstance(
        tokens,
        dict,
    ):
        for address in tokens:
            if address:
                addresses.add(
                    str(address)
                )

    elif isinstance(
        tokens,
        list,
    ):
        for item in tokens:
            if not isinstance(
                item,
                dict,
            ):
                continue

            address = item.get(
                "address"
            )

            if address:
                addresses.add(
                    str(address)
                )

    return sorted(
        addresses
    )


def _normalize_features(
    value: Any,
) -> dict[str, Any]:
    if not isinstance(
        value,
        dict,
    ):
        return {}

    nested = value.get(
        "features"
    )

    if isinstance(
        nested,
        dict,
    ):
        return dict(
            nested
        )

    return dict(
        value
    )


def classify_current_feature_rows(
    rows: Iterable[
        dict[str, Any]
    ],
) -> dict[str, Any]:
    token_regimes = []

    for row in rows:
        if not isinstance(
            row,
            dict,
        ):
            continue

        features = (
            _normalize_features(
                row.get(
                    "features"
                )
            )
        )

        if not features:
            continue

        regime = classify_regime(
            features
        )

        token_regimes.append(
            {
                "address": row.get(
                    "address"
                ),
                "symbol": (
                    row.get(
                        "symbol"
                    )
                    or row.get(
                        "address"
                    )
                    or "UNKNOWN"
                ),
                "regime": regime,
                "price_change_m5_pct": (
                    _number(
                        features.get(
                            "price_change_m5_pct"
                        )
                    )
                ),
                "volume_velocity_ratio_m5_vs_h1": (
                    _number(
                        features.get(
                            "volume_velocity_ratio_m5_vs_h1"
                        )
                    )
                ),
                "buy_pressure_m5": (
                    _number(
                        features.get(
                            "buy_pressure_m5"
                        )
                    )
                ),
                "volume_to_liquidity": (
                    _number(
                        features.get(
                            "volume_to_liquidity"
                        )
                    )
                ),
            }
        )

    counts = Counter(
        item["regime"]
        for item in token_regimes
    )

    if counts:
        dominant = sorted(
            counts.items(),
            key=lambda item: (
                -item[1],
                item[0],
            ),
        )[0][0]

    else:
        dominant = "collecting"

    return {
        "current_regime": dominant,
        "classified_tokens": len(
            token_regimes
        ),
        "regime_counts": dict(
            sorted(
                counts.items()
            )
        ),
        "tokens": token_regimes,
    }


def current_market_regime(
    *,
    market_path: str | Path = (
        MARKET_STATE_PATH
    ),
) -> dict[str, Any]:
    try:
        state = load_market_state(
            market_path
        )
    except Exception:
        state = {}

    if not isinstance(
        state,
        dict,
    ):
        state = {}

    addresses = (
        _extract_addresses(
            state
        )
    )

    rows = []

    for address in addresses:
        try:
            raw_features = (
                repeated_snapshot_features(
                    address,
                    path=market_path,
                )
            )
        except Exception:
            continue

        features = (
            _normalize_features(
                raw_features
            )
        )

        if not features:
            continue

        rows.append(
            {
                "address": address,
                "symbol": address,
                "features": features,
            }
        )

    result = (
        classify_current_feature_rows(
            rows
        )
    )

    result[
        "tracked_market_addresses"
    ] = len(
        addresses
    )

    return result


def _load_closed_trades(
    path: str | Path = (
        PAPER_HISTORY_PATH
    ),
) -> list[dict[str, Any]]:
    try:
        payload = json.loads(
            Path(path).read_text(
                encoding="utf-8"
            )
        )
    except (
        OSError,
        json.JSONDecodeError,
    ):
        return []

    if isinstance(
        payload,
        dict,
    ):
        candidates = (
            payload.get(
                "closed_trades"
            )
            or []
        )

    elif isinstance(
        payload,
        list,
    ):
        candidates = payload

    else:
        return []

    return [
        item
        for item in candidates
        if (
            isinstance(
                item,
                dict,
            )
            and str(
                item.get(
                    "status",
                    "closed",
                )
            ).lower()
            == "closed"
        )
    ]


def _trade_pnl(
    trade: dict[str, Any],
) -> float | None:
    if (
        "realized_pnl_usd"
        in trade
    ):
        value = _number(
            trade.get(
                "realized_pnl_usd"
            )
        )

        if value is not None:
            return value

    return _number(
        trade.get(
            "pnl_usd"
        )
    )


def performance_by_regime(
    closed_trades: Iterable[
        dict[str, Any]
    ],
) -> dict[str, Any]:
    grouped: dict[
        str,
        list[
            dict[str, Any]
        ],
    ] = {}

    unclassified = 0

    for trade in closed_trades:
        if not isinstance(
            trade,
            dict,
        ):
            continue

        features = trade.get(
            "phase22_features_at_entry"
        )

        if not isinstance(
            features,
            dict,
        ) or not features:
            unclassified += 1
            continue

        regime = classify_regime(
            features
        )

        grouped.setdefault(
            regime,
            [],
        ).append(
            trade
        )

    result = []

    for regime, trades in (
        grouped.items()
    ):
        pnl_values = []

        for trade in trades:
            pnl = _trade_pnl(
                trade
            )

            if pnl is not None:
                pnl_values.append(
                    pnl
                )

        wins = sum(
            1
            for pnl in pnl_values
            if pnl > 0
        )

        losses = sum(
            1
            for pnl in pnl_values
            if pnl < 0
        )

        flats = sum(
            1
            for pnl in pnl_values
            if pnl == 0
        )

        gross_profit = sum(
            pnl
            for pnl in pnl_values
            if pnl > 0
        )

        gross_loss = sum(
            pnl
            for pnl in pnl_values
            if pnl < 0
        )

        total_pnl = sum(
            pnl_values
        )

        profit_factor = None

        if gross_loss < 0:
            profit_factor = (
                gross_profit
                / abs(
                    gross_loss
                )
            )

        strategies = Counter(
            str(
                trade.get(
                    "strategy_version",
                    "UNKNOWN",
                )
            )
            for trade in trades
        )

        scores = [
            _number(
                trade.get(
                    "score"
                )
            )
            for trade in trades
        ]

        scores = [
            value
            for value in scores
            if value is not None
        ]

        result.append(
            {
                "regime": regime,
                "observations": len(
                    trades
                ),
                "pnl_observations": len(
                    pnl_values
                ),
                "wins": wins,
                "losses": losses,
                "flats": flats,
                "win_rate_pct": (
                    wins
                    / len(
                        pnl_values
                    )
                    * 100.0
                    if pnl_values
                    else None
                ),
                "total_realized_pnl_usd": (
                    total_pnl
                ),
                "average_realized_pnl_usd": (
                    total_pnl
                    / len(
                        pnl_values
                    )
                    if pnl_values
                    else None
                ),
                "gross_profit_usd": (
                    gross_profit
                ),
                "gross_loss_usd": (
                    gross_loss
                ),
                "profit_factor": (
                    profit_factor
                ),
                "average_entry_score": (
                    sum(
                        scores
                    )
                    / len(
                        scores
                    )
                    if scores
                    else None
                ),
                "strategy_versions": dict(
                    sorted(
                        strategies.items()
                    )
                ),
            }
        )

    result.sort(
        key=lambda item: (
            -item[
                "observations"
            ],
            item[
                "regime"
            ],
        )
    )

    return {
        "classified_trades": sum(
            item[
                "observations"
            ]
            for item in result
        ),
        "unclassified_trades": (
            unclassified
        ),
        "regimes": result,
    }


def _load_phase22_regime_research(
    path: str | Path = (
        RESEARCH_STATE_PATH
    ),
) -> list[dict[str, Any]]:
    try:
        payload = json.loads(
            Path(path).read_text(
                encoding="utf-8"
            )
        )
    except (
        OSError,
        json.JSONDecodeError,
    ):
        return []

    if not isinstance(
        payload,
        dict,
    ):
        return []

    value = payload.get(
        "regime_analysis"
    )

    if not isinstance(
        value,
        list,
    ):
        return []

    return [
        item
        for item in value
        if isinstance(
            item,
            dict,
        )
    ]


def confirmation_mix_by_regime(
    *,
    current: dict[str, Any],
    confirmation_payload: (
        dict[str, Any]
        | None
    ) = None,
) -> list[dict[str, Any]]:
    if confirmation_payload is None:
        try:
            confirmation_payload = (
                entry_confirmation_status(
                    limit=100
                )
            )
        except Exception:
            confirmation_payload = {}

    if not isinstance(
        confirmation_payload,
        dict,
    ):
        confirmation_payload = {}

    regime_by_address = {
        str(
            item.get(
                "address"
            )
        ): item.get(
            "regime",
            "collecting",
        )
        for item in (
            current.get(
                "tokens"
            )
            or []
        )
        if (
            isinstance(
                item,
                dict,
            )
            and item.get(
                "address"
            )
        )
    }

    grouped: dict[
        str,
        Counter,
    ] = {}

    for item in (
        confirmation_payload.get(
            "tokens"
        )
        or []
    ):
        if not isinstance(
            item,
            dict,
        ):
            continue

        address = item.get(
            "address"
        )

        if not address:
            continue

        regime = (
            regime_by_address.get(
                str(address),
                "collecting",
            )
        )

        decision = str(
            item.get(
                "decision",
                "WAIT",
            )
        ).upper()

        grouped.setdefault(
            regime,
            Counter(),
        )[decision] += 1

    return [
        {
            "regime": regime,
            "ENTER": counts.get(
                "ENTER",
                0,
            ),
            "WAIT": counts.get(
                "WAIT",
                0,
            ),
            "REJECT": counts.get(
                "REJECT",
                0,
            ),
        }
        for regime, counts in sorted(
            grouped.items()
        )
    ]


def status(
    *,
    closed_trades: (
        Iterable[
            dict[str, Any]
        ]
        | None
    ) = None,
    current_override: (
        dict[str, Any]
        | None
    ) = None,
    confirmation_payload: (
        dict[str, Any]
        | None
    ) = None,
) -> dict[str, Any]:

    if current_override is None:
        current = (
            current_market_regime()
        )
    else:
        current = dict(
            current_override
        )

    if closed_trades is None:
        trades = (
            _load_closed_trades()
        )
    else:
        trades = list(
            closed_trades
        )

    performance = (
        performance_by_regime(
            trades
        )
    )

    phase22_research = (
        _load_phase22_regime_research()
    )

    confirmation_mix = (
        confirmation_mix_by_regime(
            current=current,
            confirmation_payload=(
                confirmation_payload
            ),
        )
    )

    return {
        **contract(),
        "phase9_bridge": (
            phase9_bridge_status()
        ),
        "current": current,
        "paper_performance_by_regime": (
            performance
        ),
        "phase22_research_regime_analysis": (
            phase22_research
        ),
        "confirmation_mix_by_regime": (
            confirmation_mix
        ),
    }
