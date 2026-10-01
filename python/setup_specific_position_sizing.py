"""Phase 24 Profitability Add-On 7.

Research-only setup-specific position sizing.

The engine proposes simulated research sizes from existing Phase 24
Entry Confirmation, Liquidity Quality, Market Regime, and Token Risk
evidence. It never changes PaperTrader, strategy_16, production sizing,
wallet behavior, or live execution.
"""

from __future__ import annotations

import math
from typing import Any, Mapping

from python.execution_simulator import (
    get_execution_model_config,
)


VERSION = (
    "phase24_setup_specific_position_sizing_v1"
)

BASE_RESEARCH_SIZE_USD = 100.0
MIN_RESEARCH_SIZE_USD = 25.0
MAX_RESEARCH_SIZE_USD = 125.0

REGIME_MIN_TRADES = 20


SAFETY = {
    "research_only": True,
    "simulation_only": True,
    "controls_production_position_size": False,
    "controls_production_entries": False,
    "mutates_paper_history": False,
    "production_champion_mutation_allowed": False,
    "automatic_production_promotion_allowed": False,
    "live_execution_allowed": False,
}


def _number(
    value: Any,
) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(result):
        return None

    return result


def _clamp(
    value: float,
    low: float,
    high: float,
) -> float:
    return max(
        low,
        min(
            high,
            value,
        ),
    )


def _text(
    value: Any,
) -> str:
    if value is None:
        return ""

    return str(value).strip()


def _first(
    mapping: Mapping[str, Any],
    *keys: str,
) -> Any:
    for key in keys:
        if (
            key in mapping
            and mapping.get(key)
            is not None
        ):
            return mapping.get(key)

    return None


def _decision(
    confirmation: Mapping[str, Any],
) -> str:
    value = _text(
        _first(
            confirmation,
            "decision",
            "recommendation",
            "entry_decision",
            "classification",
            "status",
        )
    ).upper()

    if value in {
        "ENTER",
        "WAIT",
        "REJECT",
    }:
        return value

    return "COLLECTING"


def _confirmation_score(
    confirmation: Mapping[str, Any],
) -> float | None:
    value = _number(
        _first(
            confirmation,
            "confirmation_score",
            "setup_quality_score",
            "quality_score",
            "score",
            "strength",
        )
    )

    if value is not None:
        return _clamp(
            value,
            0.0,
            100.0,
        )

    count = _number(
        confirmation.get(
            "confirmation_count"
        )
    )

    if count is not None:
        return _clamp(
            count
            / 4.0
            * 100.0,
            0.0,
            100.0,
        )

    return None


def _liquidity_grade(
    liquidity: Mapping[str, Any],
) -> str:
    grade = _text(
        _first(
            liquidity,
            "grade",
            "liquidity_grade",
            "quality_grade",
        )
    ).upper()

    if grade in {
        "A",
        "B",
        "C",
        "D",
        "F",
    }:
        return grade

    return "COLLECTING"


def _liquidity_score(
    liquidity: Mapping[str, Any],
) -> float | None:
    value = _number(
        _first(
            liquidity,
            "quality_score",
            "liquidity_quality_score",
            "score",
        )
    )

    if value is not None:
        return _clamp(
            value,
            0.0,
            100.0,
        )

    grade = _liquidity_grade(
        liquidity
    )

    grade_scores = {
        "A": 92.5,
        "B": 77.5,
        "C": 62.5,
        "D": 47.5,
        "F": 20.0,
    }

    return grade_scores.get(
        grade
    )


def _liquidity_usd(
    liquidity: Mapping[str, Any],
) -> float | None:
    value = _number(
        _first(
            liquidity,
            "liquidity_usd",
            "current_liquidity_usd",
            "latest_liquidity_usd",
        )
    )

    if (
        value is None
        or value <= 0
    ):
        return None

    return value


def _deteriorating(
    liquidity: Mapping[str, Any],
) -> bool:
    return (
        _first(
            liquidity,
            "sudden_deterioration",
            "deteriorating",
            "liquidity_deteriorating",
        )
        is True
    )


def _risk_classification(
    risk: Mapping[str, Any],
) -> str:
    value = _text(
        _first(
            risk,
            "classification",
            "risk_classification",
            "decision",
            "status",
        )
    ).upper()

    if value in {
        "PASS",
        "WARN",
        "BLOCK",
    }:
        return value

    return "COLLECTING"


def _risk_score(
    risk: Mapping[str, Any],
) -> float | None:
    value = _number(
        _first(
            risk,
            "risk_score",
            "score",
        )
    )

    if value is not None:
        return _clamp(
            value,
            0.0,
            100.0,
        )

    classification = (
        _risk_classification(
            risk
        )
    )

    defaults = {
        "PASS": 10.0,
        "WARN": 45.0,
        "BLOCK": 100.0,
    }

    return defaults.get(
        classification
    )


def _regime_name(
    regime: Mapping[str, Any],
) -> str:
    value = _first(
        regime,
        "regime",
        "current_regime",
        "classification",
        "label",
    )

    text = _text(
        value
    )

    return (
        text
        if text
        else "collecting"
    )


def _regime_metrics(
    regime: Mapping[str, Any],
) -> dict[str, Any]:
    nested = _first(
        regime,
        "performance",
        "performance_metrics",
        "metrics",
    )

    source = (
        nested
        if isinstance(
            nested,
            Mapping,
        )
        else regime
    )

    trades = _number(
        _first(
            source,
            "trades",
            "closed_trades",
            "observations",
            "sample_size",
        )
    )

    expectancy = _number(
        _first(
            source,
            "after_fee_expectancy_usd",
            "average_realized_pnl_usd",
            "average_pnl_usd",
            "avg_pnl_usd",
            "average_after_fee_pnl_usd",
        )
    )

    profit_factor = _number(
        _first(
            source,
            "profit_factor",
        )
    )

    return {
        "trades": int(
            trades
            or 0
        ),
        "expectancy": expectancy,
        "profit_factor": (
            profit_factor
        ),
    }


def _regime_multiplier(
    regime: Mapping[str, Any],
) -> tuple[
    float,
    str,
]:
    name = _regime_name(
        regime
    )

    metrics = _regime_metrics(
        regime
    )

    trades = int(
        metrics[
            "trades"
        ]
    )

    expectancy = metrics[
        "expectancy"
    ]

    profit_factor = metrics[
        "profit_factor"
    ]

    if (
        name.lower()
        == "collecting"
    ):
        return (
            1.0,
            (
                "Regime evidence collecting; "
                "no size adjustment."
            ),
        )

    if trades < REGIME_MIN_TRADES:
        return (
            1.0,
            (
                f"{name}: only {trades} "
                "regime trades; neutral until "
                f"{REGIME_MIN_TRADES}."
            ),
        )

    if (
        expectancy is not None
        and expectancy > 0
        and profit_factor is not None
        and profit_factor > 1.0
    ):
        return (
            1.10,
            (
                f"{name}: validated positive "
                "after-fee regime evidence."
            ),
        )

    if (
        expectancy is not None
        and expectancy < 0
        and profit_factor is not None
        and profit_factor < 1.0
    ):
        return (
            0.75,
            (
                f"{name}: validated negative "
                "after-fee regime evidence."
            ),
        )

    return (
        1.0,
        (
            f"{name}: regime evidence is mixed; "
            "neutral size adjustment."
        ),
    )


def _quality_multiplier(
    score: float,
) -> float:
    if score >= 85.0:
        return 1.25

    if score >= 75.0:
        return 1.00

    if score >= 65.0:
        return 0.75

    return 0.50


def _risk_multiplier(
    classification: str,
) -> float:
    if classification == "PASS":
        return 1.0

    if classification == "WARN":
        return 0.50

    return 0.0


def _liquidity_multiplier(
    grade: str,
) -> float:
    return {
        "A": 1.10,
        "B": 1.00,
        "C": 0.75,
        "D": 0.50,
        "F": 0.0,
    }.get(
        grade,
        0.0,
    )


def _round_size(
    value: float,
) -> float:
    if value <= 0:
        return 0.0

    rounded = (
        round(
            value / 5.0
        )
        * 5.0
    )

    return round(
        max(
            MIN_RESEARCH_SIZE_USD,
            rounded,
        ),
        2,
    )


def _zero_result(
    *,
    address: str,
    symbol: str,
    status: str,
    decision: str,
    confirmation_score: float | None,
    classification: str,
    risk_score: float | None,
    grade: str,
    liquidity_score: float | None,
    liquidity_usd: float | None,
    regime_name: str,
    reasons: list[str],
) -> dict[str, Any]:
    return {
        "address": address,
        "symbol": symbol,
        "status": status,
        "proposed_size_usd": 0.0,
        "base_size_usd": (
            BASE_RESEARCH_SIZE_USD
        ),
        "setup_quality_score": None,
        "entry_confirmation": decision,
        "confirmation_score": (
            confirmation_score
        ),
        "token_risk": classification,
        "risk_score": risk_score,
        "liquidity_grade": grade,
        "liquidity_quality_score": (
            liquidity_score
        ),
        "liquidity_usd": (
            liquidity_usd
        ),
        "regime": regime_name,
        "multipliers": {},
        "liquidity_cap_usd": None,
        "reasons": reasons,
    }


def propose_research_size(
    *,
    address: str,
    symbol: str,
    confirmation: Mapping[str, Any],
    liquidity: Mapping[str, Any],
    risk: Mapping[str, Any],
    regime: Mapping[str, Any],
) -> dict[str, Any]:
    decision = _decision(
        confirmation
    )

    confirmation_score = (
        _confirmation_score(
            confirmation
        )
    )

    grade = _liquidity_grade(
        liquidity
    )

    liquidity_score = (
        _liquidity_score(
            liquidity
        )
    )

    liquidity_usd = (
        _liquidity_usd(
            liquidity
        )
    )

    deteriorating = (
        _deteriorating(
            liquidity
        )
    )

    classification = (
        _risk_classification(
            risk
        )
    )

    risk_score = _risk_score(
        risk
    )

    regime_name = _regime_name(
        regime
    )

    (
        regime_multiplier,
        regime_reason,
    ) = _regime_multiplier(
        regime
    )

    reasons: list[str] = []

    if decision != "ENTER":
        reasons.append(
            (
                f"Entry Confirmation is {decision}; "
                "no research size proposed."
            )
        )

        return _zero_result(
            address=address,
            symbol=symbol,
            status="NO_SIZE",
            decision=decision,
            confirmation_score=(
                confirmation_score
            ),
            classification=(
                classification
            ),
            risk_score=risk_score,
            grade=grade,
            liquidity_score=(
                liquidity_score
            ),
            liquidity_usd=(
                liquidity_usd
            ),
            regime_name=(
                regime_name
            ),
            reasons=reasons,
        )

    if classification in {
        "BLOCK",
        "COLLECTING",
    }:
        reasons.append(
            (
                f"Token Risk is {classification}; "
                "fail-closed research size is $0."
            )
        )

        return _zero_result(
            address=address,
            symbol=symbol,
            status="BLOCKED",
            decision=decision,
            confirmation_score=(
                confirmation_score
            ),
            classification=(
                classification
            ),
            risk_score=risk_score,
            grade=grade,
            liquidity_score=(
                liquidity_score
            ),
            liquidity_usd=(
                liquidity_usd
            ),
            regime_name=(
                regime_name
            ),
            reasons=reasons,
        )

    if (
        grade in {
            "F",
            "COLLECTING",
        }
        or deteriorating
    ):
        reason = (
            "Liquidity is deteriorating."
            if deteriorating
            else (
                f"Liquidity grade is {grade}."
            )
        )

        reasons.append(
            (
                reason
                + " Fail-closed research size is $0."
            )
        )

        return _zero_result(
            address=address,
            symbol=symbol,
            status="BLOCKED",
            decision=decision,
            confirmation_score=(
                confirmation_score
            ),
            classification=(
                classification
            ),
            risk_score=risk_score,
            grade=grade,
            liquidity_score=(
                liquidity_score
            ),
            liquidity_usd=(
                liquidity_usd
            ),
            regime_name=(
                regime_name
            ),
            reasons=reasons,
        )

    if confirmation_score is None:
        reasons.append(
            (
                "Confirmation quality is unavailable; "
                "fail-closed research size is $0."
            )
        )

        return _zero_result(
            address=address,
            symbol=symbol,
            status="COLLECTING",
            decision=decision,
            confirmation_score=None,
            classification=(
                classification
            ),
            risk_score=risk_score,
            grade=grade,
            liquidity_score=(
                liquidity_score
            ),
            liquidity_usd=(
                liquidity_usd
            ),
            regime_name=(
                regime_name
            ),
            reasons=reasons,
        )

    if (
        liquidity_score is None
        or risk_score is None
    ):
        reasons.append(
            (
                "Required numeric liquidity/risk "
                "evidence is incomplete; "
                "fail-closed research size is $0."
            )
        )

        return _zero_result(
            address=address,
            symbol=symbol,
            status="COLLECTING",
            decision=decision,
            confirmation_score=(
                confirmation_score
            ),
            classification=(
                classification
            ),
            risk_score=risk_score,
            grade=grade,
            liquidity_score=(
                liquidity_score
            ),
            liquidity_usd=(
                liquidity_usd
            ),
            regime_name=(
                regime_name
            ),
            reasons=reasons,
        )

    risk_quality = (
        100.0
        - risk_score
    )

    setup_quality = (
        confirmation_score
        * 0.45
        + liquidity_score
        * 0.30
        + risk_quality
        * 0.25
    )

    setup_quality = _clamp(
        setup_quality,
        0.0,
        100.0,
    )

    quality_multiplier = (
        _quality_multiplier(
            setup_quality
        )
    )

    risk_multiplier = (
        _risk_multiplier(
            classification
        )
    )

    liquidity_multiplier = (
        _liquidity_multiplier(
            grade
        )
    )

    raw_size = (
        BASE_RESEARCH_SIZE_USD
        * quality_multiplier
        * risk_multiplier
        * liquidity_multiplier
        * regime_multiplier
    )

    execution = (
        get_execution_model_config()
    )

    max_liquidity_ratio = (
        _number(
            execution.get(
                "max_order_liquidity_ratio"
            )
        )
    )

    liquidity_cap = None

    if (
        liquidity_usd is not None
        and max_liquidity_ratio is not None
        and max_liquidity_ratio > 0
    ):
        liquidity_cap = (
            liquidity_usd
            * max_liquidity_ratio
        )

        raw_size = min(
            raw_size,
            liquidity_cap,
        )

    raw_size = min(
        raw_size,
        MAX_RESEARCH_SIZE_USD,
    )

    proposed = _round_size(
        raw_size
    )

    if (
        liquidity_cap is not None
        and proposed > liquidity_cap
    ):
        proposed = round(
            max(
                0.0,
                math.floor(
                    liquidity_cap
                    / 5.0
                )
                * 5.0,
            ),
            2,
        )

    if proposed < MIN_RESEARCH_SIZE_USD:
        proposed = 0.0

    reasons.extend(
        [
            (
                f"Setup quality "
                f"{setup_quality:.1f}/100 "
                f"=> x{quality_multiplier:.2f}."
            ),
            (
                f"Token Risk {classification} "
                f"(score {risk_score:.1f}) "
                f"=> x{risk_multiplier:.2f}."
            ),
            (
                f"Liquidity grade {grade} "
                f"(quality {liquidity_score:.1f}) "
                f"=> x{liquidity_multiplier:.2f}."
            ),
            regime_reason,
        ]
    )

    if liquidity_cap is not None:
        reasons.append(
            (
                "execution_v1 liquidity cap "
                f"({max_liquidity_ratio * 100.0:.2f}% "
                "of liquidity) "
                f"= ${liquidity_cap:.2f}."
            )
        )

    else:
        reasons.append(
            (
                "No current liquidity-dollar cap "
                "available."
            )
        )

    reasons.append(
        (
            f"Research proposal: ${proposed:.2f}; "
            "production size unchanged."
        )
    )

    return {
        "address": address,
        "symbol": symbol,
        "status": (
            "PROPOSED"
            if proposed > 0
            else "NO_SIZE"
        ),
        "proposed_size_usd": (
            proposed
        ),
        "base_size_usd": (
            BASE_RESEARCH_SIZE_USD
        ),
        "setup_quality_score": round(
            setup_quality,
            4,
        ),
        "entry_confirmation": (
            decision
        ),
        "confirmation_score": (
            confirmation_score
        ),
        "token_risk": (
            classification
        ),
        "risk_score": (
            risk_score
        ),
        "liquidity_grade": (
            grade
        ),
        "liquidity_quality_score": (
            liquidity_score
        ),
        "liquidity_usd": (
            liquidity_usd
        ),
        "regime": (
            regime_name
        ),
        "multipliers": {
            "setup_quality": (
                quality_multiplier
            ),
            "token_risk": (
                risk_multiplier
            ),
            "liquidity_quality": (
                liquidity_multiplier
            ),
            "regime": (
                regime_multiplier
            ),
        },
        "liquidity_cap_usd": (
            round(
                liquidity_cap,
                4,
            )
            if liquidity_cap
            is not None
            else None
        ),
        "reasons": reasons,
    }


def _rows(
    payload: Any,
) -> list[
    Mapping[str, Any]
]:
    if isinstance(
        payload,
        list,
    ):
        return [
            row
            for row in payload
            if isinstance(
                row,
                Mapping,
            )
        ]

    if not isinstance(
        payload,
        Mapping,
    ):
        return []

    current = payload.get(
        "current"
    )

    if isinstance(
        current,
        Mapping,
    ):
        nested_rows = _rows(
            current
        )

        if nested_rows:
            return nested_rows

    for key in (
        "tokens",
        "results",
        "decisions",
        "assessments",
        "entries",
        "items",
    ):
        value = payload.get(
            key
        )

        if isinstance(
            value,
            list,
        ):
            return [
                row
                for row in value
                if isinstance(
                    row,
                    Mapping,
                )
            ]

        if isinstance(
            value,
            Mapping,
        ):
            rows = []

            for (
                address,
                row,
            ) in value.items():
                if not isinstance(
                    row,
                    Mapping,
                ):
                    continue

                item = dict(
                    row
                )

                item.setdefault(
                    "address",
                    str(address),
                )

                rows.append(
                    item
                )

            return rows

    return []


def _index(
    payload: Any,
) -> dict[
    str,
    Mapping[str, Any],
]:
    result = {}

    for row in _rows(
        payload
    ):
        address = _text(
            _first(
                row,
                "address",
                "token_address",
            )
        )

        if address:
            result[
                address
            ] = row

    return result


def _regime_performance_index(
    payload: Any,
) -> dict[
    str,
    Mapping[str, Any],
]:
    if not isinstance(
        payload,
        Mapping,
    ):
        return {}

    for key in (
        "paper_performance_by_regime",
        "performance_by_regime",
        "regime_performance",
        "performance",
    ):
        value = payload.get(
            key
        )

        if isinstance(
            value,
            list,
        ):
            result = {}

            for row in value:
                if not isinstance(
                    row,
                    Mapping,
                ):
                    continue

                name = _text(
                    _first(
                        row,
                        "regime",
                        "name",
                        "label",
                    )
                )

                if name:
                    result[
                        name
                    ] = row

            return result

        if isinstance(
            value,
            Mapping,
        ):
            return {
                str(name): (
                    row
                    if isinstance(
                        row,
                        Mapping,
                    )
                    else {}
                )
                for (
                    name,
                    row,
                ) in value.items()
            }

    return {}


def build_research_sizing(
    *,
    confirmation_payload: Any,
    liquidity_payload: Any,
    risk_payload: Any,
    regime_payload: Any,
) -> list[
    dict[str, Any]
]:
    confirmation_index = (
        _index(
            confirmation_payload
        )
    )

    liquidity_index = _index(
        liquidity_payload
    )

    risk_index = _index(
        risk_payload
    )

    regime_index = _index(
        regime_payload
    )

    regime_performance = (
        _regime_performance_index(
            regime_payload
        )
    )

    results = []

    for (
        address,
        confirmation,
    ) in confirmation_index.items():
        symbol = _text(
            _first(
                confirmation,
                "symbol",
                "name",
            )
        ) or address

        liquidity = (
            liquidity_index.get(
                address,
                {},
            )
        )

        risk = risk_index.get(
            address,
            {},
        )

        regime = dict(
            regime_index.get(
                address,
                {},
            )
        )

        if (
            not regime
            and isinstance(
                regime_payload,
                Mapping,
            )
        ):
            current_payload = (
                regime_payload.get(
                    "current"
                )
            )

            if isinstance(
                current_payload,
                Mapping,
            ):
                current_regime = (
                    _first(
                        current_payload,
                        "current_regime",
                        "dominant_regime",
                    )
                )

            else:
                current_regime = (
                    _first(
                        regime_payload,
                        "current_regime",
                        "dominant_regime",
                    )
                )

            if (
                current_regime
                is not None
            ):
                regime[
                    "regime"
                ] = current_regime

        regime_name = (
            _regime_name(
                regime
            )
        )

        performance = (
            regime_performance.get(
                regime_name
            )
        )

        if isinstance(
            performance,
            Mapping,
        ):
            regime[
                "performance"
            ] = performance

        result = (
            propose_research_size(
                address=address,
                symbol=symbol,
                confirmation=(
                    confirmation
                ),
                liquidity=liquidity,
                risk=risk,
                regime=regime,
            )
        )

        results.append(
            result
        )

    results.sort(
        key=lambda item: (
            -float(
                item[
                    "proposed_size_usd"
                ]
            ),
            str(
                item[
                    "symbol"
                ]
            ),
        )
    )

    return results


def status(
    *,
    confirmation_payload: Any = None,
    liquidity_payload: Any = None,
    risk_payload: Any = None,
    regime_payload: Any = None,
) -> dict[str, Any]:
    if confirmation_payload is None:
        from python.entry_confirmation_engine import (
            status as confirmation_status,
        )

        confirmation_payload = (
            confirmation_status()
        )

    if liquidity_payload is None:
        from python.liquidity_quality_intelligence import (
            status as liquidity_status,
        )

        liquidity_payload = (
            liquidity_status()
        )

    if risk_payload is None:
        from python.token_risk_intelligence import (
            build_token_risk_intelligence as risk_status,
        )

        risk_payload = (
            risk_status()
        )

    if regime_payload is None:
        from python.market_regime_intelligence import (
            status as regime_status,
        )

        regime_payload = (
            regime_status()
        )

    rows = build_research_sizing(
        confirmation_payload=(
            confirmation_payload
        ),
        liquidity_payload=(
            liquidity_payload
        ),
        risk_payload=(
            risk_payload
        ),
        regime_payload=(
            regime_payload
        ),
    )

    proposed = [
        row
        for row in rows
        if (
            row[
                "proposed_size_usd"
            ]
            > 0
        )
    ]

    blocked = [
        row
        for row in rows
        if (
            row[
                "status"
            ]
            == "BLOCKED"
        )
    ]

    no_size = [
        row
        for row in rows
        if (
            row[
                "proposed_size_usd"
            ]
            <= 0
        )
    ]

    average = (
        sum(
            row[
                "proposed_size_usd"
            ]
            for row in proposed
        )
        / len(
            proposed
        )
        if proposed
        else None
    )

    return {
        "version": VERSION,
        **SAFETY,
        "status": (
            "ready"
            if rows
            else "collecting"
        ),
        "base_research_size_usd": (
            BASE_RESEARCH_SIZE_USD
        ),
        "minimum_research_size_usd": (
            MIN_RESEARCH_SIZE_USD
        ),
        "maximum_research_size_usd": (
            MAX_RESEARCH_SIZE_USD
        ),
        "regime_minimum_trades": (
            REGIME_MIN_TRADES
        ),
        "tracked_setups": len(
            rows
        ),
        "proposed_setups": len(
            proposed
        ),
        "blocked_setups": len(
            blocked
        ),
        "no_size_setups": len(
            no_size
        ),
        "average_proposed_size_usd": (
            round(
                average,
                4,
            )
            if average
            is not None
            else None
        ),
        "rows": rows,
        "methodology": {
            "confirmation_weight": (
                0.45
            ),
            "liquidity_weight": (
                0.30
            ),
            "risk_quality_weight": (
                0.25
            ),
            "risk_warn_multiplier": (
                0.50
            ),
            "liquidity_deterioration_policy": (
                "zero research size"
            ),
            "risk_block_policy": (
                "zero research size"
            ),
            "entry_wait_reject_policy": (
                "zero research size"
            ),
            "liquidity_cap": (
                "execution_v1 "
                "max_order_liquidity_ratio"
            ),
            "production_effect": (
                "none"
            ),
        },
    }
