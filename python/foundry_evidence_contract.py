"""
Phase 24 Autonomous Strategy Foundry
Historical Evidence Lake Contract v1

This module defines the canonical identity and evidence boundaries used by
the Foundry.

It contains NO production trading authority, NO promotion authority, and
NO wallet authority.

Central rule:

    ONE underlying token/time market opportunity remains ONE independent
    market opportunity even if thousands of strategies evaluate it.

Strategy decisions, realized outcomes, exit variants, counterfactuals,
Phase 23 experiments, and other derived records may all link to that
opportunity without inflating the independent market sample count.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
from pathlib import PurePosixPath
from typing import Any, Mapping


CONTRACT_VERSION = "phase24_foundry_evidence_lake_contract_v1"
OPPORTUNITY_SCHEMA_VERSION = "foundry_market_opportunity_v1"
PROVENANCE_SCHEMA_VERSION = "foundry_provenance_v1"
DECISION_SCHEMA_VERSION = "foundry_strategy_decision_v1"
OUTCOME_SCHEMA_VERSION = "foundry_opportunity_outcome_v1"

DEFAULT_CHAIN = "solana"
DEFAULT_OPPORTUNITY_BUCKET_SECONDS = 60

ALLOWED_DECISIONS = frozenset(
    {
        "ENTER",
        "WAIT",
        "REJECT",
    }
)


class EvidenceRole(str, Enum):
    MARKET_OBSERVATION = "market_observation"
    PRODUCTION_PAPER_OUTCOME = "production_paper_outcome"
    HISTORICAL_PAPER_OUTCOME = "historical_paper_outcome"
    CHALLENGER_OUTCOME = "challenger_outcome"
    EXECUTION_EVIDENCE = "execution_evidence"
    COUNTERFACTUAL_EVIDENCE = "counterfactual_evidence"
    TRADE_QUALITY_EVIDENCE = "trade_quality_evidence"
    LEARNING_EVIDENCE = "learning_evidence"
    EVOLUTION_RESEARCH = "evolution_research"
    EXPERIMENT_EVIDENCE = "experiment_evidence"
    STRATEGY_METADATA = "strategy_metadata"
    UNKNOWN = "unknown"


class IndependenceClass(str, Enum):
    PRIMARY_MARKET_OPPORTUNITY = "primary_market_opportunity"
    LINKED_DECISION = "linked_decision"
    LINKED_REALIZED_OUTCOME = "linked_realized_outcome"
    DERIVED = "derived"
    COUNTERFACTUAL = "counterfactual"
    METADATA = "metadata"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class SourcePolicy:
    role: EvidenceRole
    independence_class: IndependenceClass
    may_define_opportunity: bool
    may_define_realized_outcome: bool
    may_be_counterfactual: bool
    description: str


SOURCE_POLICIES: dict[EvidenceRole, SourcePolicy] = {
    EvidenceRole.MARKET_OBSERVATION: SourcePolicy(
        EvidenceRole.MARKET_OBSERVATION,
        IndependenceClass.PRIMARY_MARKET_OPPORTUNITY,
        True,
        False,
        False,
        "Observed market state defining an underlying opportunity.",
    ),

    EvidenceRole.PRODUCTION_PAPER_OUTCOME: SourcePolicy(
        EvidenceRole.PRODUCTION_PAPER_OUTCOME,
        IndependenceClass.LINKED_REALIZED_OUTCOME,
        False,
        True,
        False,
        "Current production-paper outcome linked to market evidence.",
    ),

    EvidenceRole.HISTORICAL_PAPER_OUTCOME: SourcePolicy(
        EvidenceRole.HISTORICAL_PAPER_OUTCOME,
        IndependenceClass.LINKED_REALIZED_OUTCOME,
        False,
        True,
        False,
        "Archived predecessor production-paper outcome.",
    ),

    EvidenceRole.CHALLENGER_OUTCOME: SourcePolicy(
        EvidenceRole.CHALLENGER_OUTCOME,
        IndependenceClass.LINKED_REALIZED_OUTCOME,
        False,
        True,
        False,
        "Champion/challenger realized or shadow outcome.",
    ),

    EvidenceRole.EXECUTION_EVIDENCE: SourcePolicy(
        EvidenceRole.EXECUTION_EVIDENCE,
        IndependenceClass.DERIVED,
        False,
        False,
        False,
        "Execution, fee, fill, latency, and slippage evidence.",
    ),

    EvidenceRole.COUNTERFACTUAL_EVIDENCE: SourcePolicy(
        EvidenceRole.COUNTERFACTUAL_EVIDENCE,
        IndependenceClass.COUNTERFACTUAL,
        False,
        False,
        True,
        "Alternative simulated outcome linked to an observed opportunity.",
    ),

    EvidenceRole.TRADE_QUALITY_EVIDENCE: SourcePolicy(
        EvidenceRole.TRADE_QUALITY_EVIDENCE,
        IndependenceClass.DERIVED,
        False,
        False,
        False,
        "Derived trade-quality learning evidence.",
    ),

    EvidenceRole.LEARNING_EVIDENCE: SourcePolicy(
        EvidenceRole.LEARNING_EVIDENCE,
        IndependenceClass.DERIVED,
        False,
        False,
        False,
        "Derived learning-engine evidence.",
    ),

    EvidenceRole.EVOLUTION_RESEARCH: SourcePolicy(
        EvidenceRole.EVOLUTION_RESEARCH,
        IndependenceClass.DERIVED,
        False,
        False,
        False,
        "Evolution results derived from underlying opportunities.",
    ),

    EvidenceRole.EXPERIMENT_EVIDENCE: SourcePolicy(
        EvidenceRole.EXPERIMENT_EVIDENCE,
        IndependenceClass.DERIVED,
        False,
        False,
        False,
        "Champion/challenger and validation experiment evidence.",
    ),

    EvidenceRole.STRATEGY_METADATA: SourcePolicy(
        EvidenceRole.STRATEGY_METADATA,
        IndependenceClass.METADATA,
        False,
        False,
        False,
        "Strategy, Champion, lineage, and promotion metadata.",
    ),

    EvidenceRole.UNKNOWN: SourcePolicy(
        EvidenceRole.UNKNOWN,
        IndependenceClass.UNKNOWN,
        False,
        False,
        False,
        "Unclassified evidence cannot silently count as independent evidence.",
    ),
}


@dataclass(frozen=True)
class ProvenanceRef:
    schema_version: str
    source_path: str
    source_role: str
    source_record_locator: str | None
    source_sha256: str | None
    derived: bool
    counterfactual: bool


@dataclass(frozen=True)
class MarketOpportunity:
    schema_version: str
    opportunity_id: str
    correlation_group_id: str

    chain: str
    token_address: str

    observed_at: str
    opportunity_bucket_start: str
    opportunity_bucket_seconds: int

    source_snapshot_id: str | None

    features: dict[str, Any]
    feature_available_at: dict[str, str]

    provenance: tuple[dict[str, Any], ...]

    independent_market_observation: bool


@dataclass(frozen=True)
class StrategyDecision:
    schema_version: str
    decision_id: str

    opportunity_id: str
    strategy_id: str
    strategy_genome_id: str | None

    decision: str
    decided_at: str

    reason_codes: tuple[str, ...]

    independent_market_observation: bool


@dataclass(frozen=True)
class OpportunityOutcome:
    schema_version: str
    outcome_id: str

    opportunity_id: str
    outcome_type: str

    observed_from: str
    observed_until: str

    realized: bool
    counterfactual: bool

    metrics: dict[str, Any]

    independent_market_observation: bool


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def stable_hash(
    namespace: str,
    payload: Any,
    *,
    length: int = 32,
) -> str:
    if not isinstance(namespace, str) or not namespace:
        raise ValueError("namespace must be a non-empty string")

    if length < 16 or length > 64:
        raise ValueError("length must be between 16 and 64")

    material = (
        namespace
        + "\n"
        + _canonical_json(payload)
    ).encode("utf-8")

    return hashlib.sha256(material).hexdigest()[:length]


def normalize_chain(chain: str | None) -> str:
    value = str(chain or DEFAULT_CHAIN).strip().lower()

    if not value:
        raise ValueError("chain cannot be empty")

    return value


def normalize_token_address(token_address: str) -> str:
    value = str(token_address).strip()

    if not value:
        raise ValueError("token_address cannot be empty")

    # Solana addresses are case-sensitive.
    return value


def parse_utc_timestamp(
    value: str | datetime,
) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        text = str(value).strip()

        if not text:
            raise ValueError("timestamp cannot be empty")

        if text.endswith("Z"):
            text = text[:-1] + "+00:00"

        dt = datetime.fromisoformat(text)

    if dt.tzinfo is None:
        raise ValueError(
            "timestamp must be timezone-aware; naive timestamps are unsafe"
        )

    return dt.astimezone(timezone.utc)


def format_utc_timestamp(
    value: str | datetime,
) -> str:
    return (
        parse_utc_timestamp(value)
        .isoformat()
        .replace("+00:00", "Z")
    )


def opportunity_bucket_start(
    observed_at: str | datetime,
    *,
    bucket_seconds: int = DEFAULT_OPPORTUNITY_BUCKET_SECONDS,
) -> datetime:
    if not isinstance(bucket_seconds, int) or bucket_seconds <= 0:
        raise ValueError(
            "bucket_seconds must be a positive integer"
        )

    dt = parse_utc_timestamp(observed_at)

    epoch_seconds = int(dt.timestamp())

    bucket_epoch = (
        epoch_seconds
        - (epoch_seconds % bucket_seconds)
    )

    return datetime.fromtimestamp(
        bucket_epoch,
        tz=timezone.utc,
    )


def build_opportunity_id(
    token_address: str,
    observed_at: str | datetime,
    *,
    chain: str = DEFAULT_CHAIN,
    bucket_seconds: int = DEFAULT_OPPORTUNITY_BUCKET_SECONDS,
) -> str:
    """
    Canonical identity for ONE underlying market opportunity.

    Strategy identity is deliberately excluded.
    """

    normalized_chain = normalize_chain(chain)
    normalized_address = normalize_token_address(
        token_address
    )

    bucket = opportunity_bucket_start(
        observed_at,
        bucket_seconds=bucket_seconds,
    )

    digest = stable_hash(
        "foundry_market_opportunity",
        {
            "chain": normalized_chain,
            "token_address": normalized_address,
            "bucket_start": format_utc_timestamp(bucket),
            "bucket_seconds": bucket_seconds,
        },
    )

    return "opp_" + digest


def build_correlation_group_id(
    token_address: str,
    observed_at: str | datetime,
    *,
    chain: str = DEFAULT_CHAIN,
    bucket_seconds: int = DEFAULT_OPPORTUNITY_BUCKET_SECONDS,
) -> str:
    normalized_chain = normalize_chain(chain)
    normalized_address = normalize_token_address(
        token_address
    )

    bucket = opportunity_bucket_start(
        observed_at,
        bucket_seconds=bucket_seconds,
    )

    digest = stable_hash(
        "foundry_opportunity_correlation_group",
        {
            "chain": normalized_chain,
            "token_address": normalized_address,
            "bucket_start": format_utc_timestamp(bucket),
            "bucket_seconds": bucket_seconds,
        },
    )

    return "corr_" + digest


def build_source_snapshot_id(
    *,
    source_role: EvidenceRole | str,
    source_path: str,
    source_record_locator: str | None,
    observed_at: str | datetime,
    token_address: str,
    payload: Mapping[str, Any] | None = None,
) -> str:
    role = EvidenceRole(source_role)

    digest = stable_hash(
        "foundry_source_snapshot",
        {
            "source_role": role.value,
            "source_path": str(source_path),
            "source_record_locator":
                source_record_locator,
            "observed_at":
                format_utc_timestamp(observed_at),
            "token_address":
                normalize_token_address(token_address),
            "payload":
                dict(payload or {}),
        },
    )

    return "snap_" + digest


def classify_source_path(
    source_path: str,
) -> EvidenceRole:
    path = str(
        PurePosixPath(
            str(source_path).replace("\\", "/")
        )
    )

    lower = path.lower()
    name = PurePosixPath(lower).name

    if name == "phase22_market_observations.json":
        return EvidenceRole.MARKET_OBSERVATION

    if name == "phase22_counterfactual_state.json":
        return EvidenceRole.COUNTERFACTUAL_EVIDENCE

    if name == "simulated_execution_history.jsonl":
        return EvidenceRole.EXECUTION_EVIDENCE

    if name == "trade_quality_learning_evidence.json":
        return EvidenceRole.TRADE_QUALITY_EVIDENCE

    if name == "learning_history.json":
        return EvidenceRole.LEARNING_EVIDENCE

    if (
        name.startswith("phase23_")
        and (
            "evolution" in name
            or "strategy_archive" in name
            or "leaderboard" in name
        )
    ):
        return EvidenceRole.EVOLUTION_RESEARCH

    if (
        name in {
            "experiment_history.json",
            "strategy_proposal_history.json",
            "champion_challenger_history.json",
            "champion_challenger_shadow_history.json",
        }
        or "challenger_test_" in name
        or "challenger_observations" in lower
    ):
        return EvidenceRole.EXPERIMENT_EVIDENCE

    if name in {
        "champion_config.json",
        "phase23_manual_promotion_history.json",
        "promotion_audit_history.json",
        "rollback_snapshot_history.json",
    }:
        return EvidenceRole.STRATEGY_METADATA

    if name == "paper_trade_history.json":
        if "/backups/" in lower:
            return EvidenceRole.HISTORICAL_PAPER_OUTCOME

        return EvidenceRole.PRODUCTION_PAPER_OUTCOME

    return EvidenceRole.UNKNOWN


def source_policy(
    role: EvidenceRole | str,
) -> SourcePolicy:
    return SOURCE_POLICIES[EvidenceRole(role)]


def may_count_as_independent_market_opportunity(
    role: EvidenceRole | str,
) -> bool:
    policy = source_policy(role)

    return (
        policy.independence_class
        == IndependenceClass.PRIMARY_MARKET_OPPORTUNITY
        and policy.may_define_opportunity
    )


def build_provenance_ref(
    *,
    source_path: str,
    source_role: EvidenceRole | str | None = None,
    source_record_locator: str | None = None,
    source_sha256: str | None = None,
) -> ProvenanceRef:
    role = (
        EvidenceRole(source_role)
        if source_role is not None
        else classify_source_path(source_path)
    )

    policy = SOURCE_POLICIES[role]

    digest = None

    if source_sha256 is not None:
        digest = str(source_sha256).strip().lower()

        if (
            len(digest) != 64
            or any(
                char not in "0123456789abcdef"
                for char in digest
            )
        ):
            raise ValueError(
                "source_sha256 must be a 64-character SHA-256 hex digest"
            )

    return ProvenanceRef(
        schema_version=PROVENANCE_SCHEMA_VERSION,
        source_path=str(source_path),
        source_role=role.value,
        source_record_locator=(
            str(source_record_locator)
            if source_record_locator is not None
            else None
        ),
        source_sha256=digest,
        derived=(
            policy.independence_class
            in {
                IndependenceClass.DERIVED,
                IndependenceClass.METADATA,
            }
        ),
        counterfactual=policy.may_be_counterfactual,
    )


def validate_feature_availability(
    *,
    decision_at: str | datetime,
    feature_available_at: Mapping[
        str,
        str | datetime,
    ],
) -> None:
    """
    Look-ahead leakage barrier.

    Every strategy feature must have existed at or before decision time.
    """

    decision_time = parse_utc_timestamp(
        decision_at
    )

    for feature, available_at in feature_available_at.items():
        feature_time = parse_utc_timestamp(
            available_at
        )

        if feature_time > decision_time:
            raise ValueError(
                "look-ahead leakage detected: "
                f"feature {feature!r} became available at "
                f"{format_utc_timestamp(feature_time)}, "
                "after decision "
                f"{format_utc_timestamp(decision_time)}"
            )


def build_market_opportunity(
    *,
    token_address: str,
    observed_at: str | datetime,
    features: Mapping[str, Any] | None = None,
    feature_available_at: Mapping[
        str,
        str | datetime,
    ] | None = None,
    provenance: tuple[ProvenanceRef, ...]
        | list[ProvenanceRef] = (),
    chain: str = DEFAULT_CHAIN,
    bucket_seconds: int = DEFAULT_OPPORTUNITY_BUCKET_SECONDS,
    source_snapshot_id: str | None = None,
) -> MarketOpportunity:
    normalized_chain = normalize_chain(chain)
    normalized_address = normalize_token_address(
        token_address
    )

    observed = format_utc_timestamp(
        observed_at
    )

    bucket = opportunity_bucket_start(
        observed_at,
        bucket_seconds=bucket_seconds,
    )

    availability = {
        str(key): format_utc_timestamp(value)
        for key, value
        in dict(feature_available_at or {}).items()
    }

    snapshot_time = parse_utc_timestamp(
        observed
    )

    for feature, available_at in availability.items():
        if (
            parse_utc_timestamp(available_at)
            > snapshot_time
        ):
            raise ValueError(
                "market snapshot contains future feature availability: "
                f"{feature!r}"
            )

    opportunity_id = build_opportunity_id(
        normalized_address,
        observed,
        chain=normalized_chain,
        bucket_seconds=bucket_seconds,
    )

    correlation_group_id = (
        build_correlation_group_id(
            normalized_address,
            observed,
            chain=normalized_chain,
            bucket_seconds=bucket_seconds,
        )
    )

    return MarketOpportunity(
        schema_version=OPPORTUNITY_SCHEMA_VERSION,
        opportunity_id=opportunity_id,
        correlation_group_id=correlation_group_id,
        chain=normalized_chain,
        token_address=normalized_address,
        observed_at=observed,
        opportunity_bucket_start=
            format_utc_timestamp(bucket),
        opportunity_bucket_seconds=bucket_seconds,
        source_snapshot_id=source_snapshot_id,
        features=dict(features or {}),
        feature_available_at=availability,
        provenance=tuple(
            asdict(item)
            for item in provenance
        ),
        independent_market_observation=True,
    )


def build_strategy_decision(
    *,
    opportunity_id: str,
    strategy_id: str,
    decision: str,
    decided_at: str | datetime,
    strategy_genome_id: str | None = None,
    reason_codes: tuple[str, ...]
        | list[str] = (),
    feature_available_at: Mapping[
        str,
        str | datetime,
    ] | None = None,
) -> StrategyDecision:
    opportunity = str(
        opportunity_id
    ).strip()

    strategy = str(
        strategy_id
    ).strip()

    normalized_decision = str(
        decision
    ).strip().upper()

    if not opportunity.startswith("opp_"):
        raise ValueError(
            "opportunity_id must be a Foundry opportunity ID"
        )

    if not strategy:
        raise ValueError(
            "strategy_id cannot be empty"
        )

    if normalized_decision not in ALLOWED_DECISIONS:
        raise ValueError(
            "decision must be ENTER, WAIT, or REJECT"
        )

    decided = format_utc_timestamp(
        decided_at
    )

    validate_feature_availability(
        decision_at=decided,
        feature_available_at=dict(
            feature_available_at or {}
        ),
    )

    decision_id = "decision_" + stable_hash(
        "foundry_strategy_decision",
        {
            "opportunity_id": opportunity,
            "strategy_id": strategy,
            "strategy_genome_id":
                strategy_genome_id,
            "decision":
                normalized_decision,
            "decided_at":
                decided,
            "reason_codes":
                sorted(
                    str(item)
                    for item in reason_codes
                ),
        },
    )

    return StrategyDecision(
        schema_version=DECISION_SCHEMA_VERSION,
        decision_id=decision_id,
        opportunity_id=opportunity,
        strategy_id=strategy,
        strategy_genome_id=(
            str(strategy_genome_id)
            if strategy_genome_id is not None
            else None
        ),
        decision=normalized_decision,
        decided_at=decided,
        reason_codes=tuple(
            str(item)
            for item in reason_codes
        ),
        independent_market_observation=False,
    )


def build_opportunity_outcome(
    *,
    opportunity_id: str,
    outcome_type: str,
    observed_from: str | datetime,
    observed_until: str | datetime,
    metrics: Mapping[str, Any],
    realized: bool,
    counterfactual: bool,
) -> OpportunityOutcome:
    opportunity = str(
        opportunity_id
    ).strip()

    if not opportunity.startswith("opp_"):
        raise ValueError(
            "opportunity_id must be a Foundry opportunity ID"
        )

    start = parse_utc_timestamp(
        observed_from
    )

    end = parse_utc_timestamp(
        observed_until
    )

    if end < start:
        raise ValueError(
            "observed_until cannot be before observed_from"
        )

    if realized and counterfactual:
        raise ValueError(
            "an outcome cannot be both realized and counterfactual"
        )

    normalized_type = str(
        outcome_type
    ).strip()

    if not normalized_type:
        raise ValueError(
            "outcome_type cannot be empty"
        )

    outcome_id = "outcome_" + stable_hash(
        "foundry_opportunity_outcome",
        {
            "opportunity_id":
                opportunity,
            "outcome_type":
                normalized_type,
            "observed_from":
                format_utc_timestamp(start),
            "observed_until":
                format_utc_timestamp(end),
            "realized":
                bool(realized),
            "counterfactual":
                bool(counterfactual),
            "metrics":
                dict(metrics),
        },
    )

    return OpportunityOutcome(
        schema_version=OUTCOME_SCHEMA_VERSION,
        outcome_id=outcome_id,
        opportunity_id=opportunity,
        outcome_type=normalized_type,
        observed_from=
            format_utc_timestamp(start),
        observed_until=
            format_utc_timestamp(end),
        realized=bool(realized),
        counterfactual=bool(counterfactual),
        metrics=dict(metrics),
        independent_market_observation=False,
    )


def contract_manifest() -> dict[str, Any]:
    return {
        "contract_version":
            CONTRACT_VERSION,

        "opportunity_schema_version":
            OPPORTUNITY_SCHEMA_VERSION,

        "provenance_schema_version":
            PROVENANCE_SCHEMA_VERSION,

        "decision_schema_version":
            DECISION_SCHEMA_VERSION,

        "outcome_schema_version":
            OUTCOME_SCHEMA_VERSION,

        "default_chain":
            DEFAULT_CHAIN,

        "default_opportunity_bucket_seconds":
            DEFAULT_OPPORTUNITY_BUCKET_SECONDS,

        "allowed_decisions":
            sorted(ALLOWED_DECISIONS),

        "core_rules": {
            "one_underlying_opportunity_is_one_independent_observation":
                True,

            "strategy_decisions_are_independent_observations":
                False,

            "counterfactuals_are_independent_observations":
                False,

            "derived_research_is_independent_observation":
                False,

            "unknown_sources_default_to_independent":
                False,

            "future_features_allowed_at_decision_time":
                False,

            "production_promotion_authority":
                False,

            "wallet_authority":
                False,

            "real_money_execution_authority":
                False,
        },

        "source_policies": {
            role.value: {
                "independence_class":
                    policy.independence_class.value,

                "may_define_opportunity":
                    policy.may_define_opportunity,

                "may_define_realized_outcome":
                    policy.may_define_realized_outcome,

                "may_be_counterfactual":
                    policy.may_be_counterfactual,

                "description":
                    policy.description,
            }
            for role, policy
            in SOURCE_POLICIES.items()
        },
    }


__all__ = [
    "ALLOWED_DECISIONS",
    "CONTRACT_VERSION",
    "DEFAULT_CHAIN",
    "DEFAULT_OPPORTUNITY_BUCKET_SECONDS",
    "DECISION_SCHEMA_VERSION",
    "EvidenceRole",
    "IndependenceClass",
    "MarketOpportunity",
    "OPPORTUNITY_SCHEMA_VERSION",
    "OUTCOME_SCHEMA_VERSION",
    "OpportunityOutcome",
    "PROVENANCE_SCHEMA_VERSION",
    "ProvenanceRef",
    "SOURCE_POLICIES",
    "SourcePolicy",
    "StrategyDecision",
    "build_correlation_group_id",
    "build_market_opportunity",
    "build_opportunity_id",
    "build_opportunity_outcome",
    "build_provenance_ref",
    "build_source_snapshot_id",
    "build_strategy_decision",
    "classify_source_path",
    "contract_manifest",
    "format_utc_timestamp",
    "may_count_as_independent_market_opportunity",
    "normalize_chain",
    "normalize_token_address",
    "opportunity_bucket_start",
    "parse_utc_timestamp",
    "source_policy",
    "stable_hash",
    "validate_feature_availability",
]
