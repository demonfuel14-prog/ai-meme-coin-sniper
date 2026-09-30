from dataclasses import dataclass

from python.market_regime_classifier import MarketRegimeClassifier
from python.multi_token_chronological_replay import MultiTokenChronologicalReplay
from python.token_risk_engine import TokenRiskEngine

REGIME_RISK_MATRIX_VERSION = "regime_risk_matrix_v1"


@dataclass(frozen=True)
class RegimeRiskCell:
    regime: str
    risk_classification: str
    observations: int
    allowed_observations: int
    blocked_observations: int


def build_regime_risk_matrix(
    rows,
    *,
    regime_config=None,
    risk_config=None,
):
    rows = tuple(dict(row) for row in rows)

    regimes = MarketRegimeClassifier(
        regime_config
    ).classify(rows)

    regime_map = {
        (item.address, item.timestamp): item
        for item in regimes
    }

    risk_engine = TokenRiskEngine(risk_config)
    groups = {}

    for event in MultiTokenChronologicalReplay(rows):
        key = (event.address, event.timestamp)
        regime = regime_map[key]
        risk = risk_engine.assess(event.row)

        group_key = (
            regime.composite_regime,
            risk.classification,
        )

        bucket = groups.setdefault(
            group_key,
            {
                "observations": 0,
                "allowed": 0,
                "blocked": 0,
            },
        )

        bucket["observations"] += 1
        bucket["allowed"] += int(risk.allowed)
        bucket["blocked"] += int(not risk.allowed)

    return tuple(
        RegimeRiskCell(
            regime=key[0],
            risk_classification=key[1],
            observations=value["observations"],
            allowed_observations=value["allowed"],
            blocked_observations=value["blocked"],
        )
        for key, value in sorted(groups.items())
    )
