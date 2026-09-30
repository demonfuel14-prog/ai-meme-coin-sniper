from dataclasses import dataclass
from datetime import datetime

from python.multi_token_chronological_replay import MultiTokenChronologicalReplay
from python.token_risk_engine import TokenRiskEngine

PROTECTED_TOKEN_RISK_VERSION = "protected_token_risk_validation_v1"


def _timestamp(value):
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("timestamp must use UTC Z format")

    return datetime.fromisoformat(
        value[:-1] + "+00:00"
    )


@dataclass(frozen=True)
class ProtectedTokenRiskEvaluation:
    version: str
    validation_first_timestamp: str
    train_assessments: tuple
    validation_assessments: tuple


def evaluate_protected_token_risk(
    rows,
    *,
    train_fraction=0.70,
    risk_config=None,
):
    if not 0 < train_fraction < 1:
        raise ValueError("train_fraction must be between zero and one")

    events = tuple(MultiTokenChronologicalReplay(rows))

    timestamps = sorted({
        event.timestamp
        for event in events
    }, key=_timestamp)

    if len(timestamps) < 2:
        raise ValueError("at least two distinct timestamps required")

    boundary_index = int(len(timestamps) * train_fraction)
    boundary_index = max(1, min(boundary_index, len(timestamps) - 1))

    boundary = timestamps[boundary_index]
    boundary_dt = _timestamp(boundary)

    engine = TokenRiskEngine(risk_config)

    train = []
    validation = []

    for event in events:
        assessment = engine.assess(event.row)

        if _timestamp(event.timestamp) < boundary_dt:
            train.append(assessment)
        else:
            validation.append(assessment)

    if not train or not validation:
        raise ValueError("protected split produced an empty partition")

    return ProtectedTokenRiskEvaluation(
        version=PROTECTED_TOKEN_RISK_VERSION,
        validation_first_timestamp=boundary,
        train_assessments=tuple(train),
        validation_assessments=tuple(validation),
    )
