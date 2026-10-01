from __future__ import annotations

import hashlib
import json

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from python.foundry_opportunity_reconstruction import (
    CanonicalOpportunity,
    OpportunityBundle,
    ReconstructionResult,
)


CONTEXT_VERSION = (
    "phase24_foundry_unified_intelligence_context_v1"
)

FEATURE_LEDGER_SCHEMA_VERSION = (
    "phase24_foundry_feature_availability_ledger_v1"
)

READ_ONLY = True

AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False
CHAMPION_MUTATION_ALLOWED = False
PAPER_HISTORY_MUTATION_ALLOWED = False
WALLET_AUTHORITY = False
REAL_MONEY_EXECUTION_ALLOWED = False


_FAMILY_RULES: tuple[
    tuple[
        str,
        tuple[str, ...],
    ],
    ...,
] = (
    (
        "momentum",
        (
            "momentum",
            "acceleration",
            "velocity",
            "return",
            "price_change",
            "change_pct",
            "roc_",
            "1m",
            "5m",
            "15m",
        ),
    ),
    (
        "liquidity",
        (
            "liquidity",
            "volume",
            "turnover",
            "transaction",
            "txn",
            "buy_sell",
            "buys",
            "sells",
            "depth",
        ),
    ),
    (
        "confirmation",
        (
            "confirmation",
            "breakout",
            "pullback",
            "pressure",
            "consecutive",
            "retest",
        ),
    ),
    (
        "risk",
        (
            "risk",
            "token_age",
            "holder",
            "concentration",
            "mint_",
            "freeze_",
            "honeypot",
            "rug",
            "authority",
        ),
    ),
    (
        "regime",
        (
            "regime",
            "volatility",
            "trend",
            "chop",
            "market_state",
        ),
    ),
    (
        "execution",
        (
            "slippage",
            "fee",
            "latency",
            "fill",
            "spread",
            "capacity",
            "utilization",
        ),
    ),
    (
        "setup_quality",
        (
            "score",
            "setup",
            "quality",
            "signal_strength",
        ),
    ),
)


@dataclass(frozen=True)
class SupplementalFeature:
    """
    Leakage-safe feature produced by an intelligence subsystem.

    Examples include:

    - multi-timeframe momentum;
    - liquidity quality;
    - entry confirmation;
    - token risk;
    - market regime;
    - setup quality;
    - execution-cost estimates.

    Outcomes and post-decision research results are not valid
    SupplementalFeature inputs.
    """

    feature_key: str
    value: Any
    available_at: str

    family: str | None = None

    source_evidence_ids: tuple[str, ...] = ()
    source_paths: tuple[str, ...] = ()

    evidence_role: str = "decision_context"


@dataclass(frozen=True)
class FeatureAvailabilityEntry:
    feature_key: str
    family: str

    value: Any

    available_at: str | None

    source_evidence_ids: tuple[str, ...]
    source_paths: tuple[str, ...]

    value_state: str

    eligible_at_decision: bool
    block_reason: str | None

    def to_dict(
        self,
        *,
        safe: bool = True,
    ) -> dict[str, Any]:
        result = asdict(self)

        if (
            safe
            and not self.eligible_at_decision
        ):
            # Future/invalid values remain represented in the
            # ledger but their value is not exposed through the
            # decision-safe serialization.
            result["value"] = None

        return result


@dataclass(frozen=True)
class UnifiedIntelligenceContext:
    context_id: str
    context_version: str

    opportunity_id: str
    correlation_group_id: str

    token_address: str

    opportunity_observed_at: str
    decision_at: str

    feature_ledger: tuple[
        FeatureAvailabilityEntry,
        ...,
    ]

    decision_features: Mapping[
        str,
        Any,
    ]

    feature_families: Mapping[
        str,
        tuple[str, ...],
    ]

    required_features: tuple[str, ...]

    missing_required_features: tuple[str, ...]
    blocked_required_features: tuple[str, ...]

    correlated_evidence_ids: tuple[str, ...]
    realized_outcome_evidence_ids: tuple[str, ...]
    counterfactual_evidence_ids: tuple[str, ...]
    execution_evidence_ids: tuple[str, ...]
    derived_research_evidence_ids: tuple[str, ...]
    context_evidence_ids: tuple[str, ...]

    @property
    def usable_feature_count(
        self,
    ) -> int:
        return sum(
            1
            for entry
            in self.feature_ledger
            if (
                entry.eligible_at_decision
                and entry.value is not None
            )
        )

    @property
    def blocked_feature_count(
        self,
    ) -> int:
        return sum(
            1
            for entry
            in self.feature_ledger
            if not entry.eligible_at_decision
        )

    def to_dict(
        self,
    ) -> dict[str, Any]:
        return {
            "context_id":
                self.context_id,

            "context_version":
                self.context_version,

            "opportunity_id":
                self.opportunity_id,

            "correlation_group_id":
                self.correlation_group_id,

            "token_address":
                self.token_address,

            "opportunity_observed_at":
                self.opportunity_observed_at,

            "decision_at":
                self.decision_at,

            "feature_ledger": [
                entry.to_dict(
                    safe=True
                )
                for entry
                in self.feature_ledger
            ],

            "decision_features":
                dict(
                    self.decision_features
                ),

            "feature_families": {
                key: list(value)
                for key, value
                in self.feature_families.items()
            },

            "required_features":
                list(
                    self.required_features
                ),

            "missing_required_features":
                list(
                    self.missing_required_features
                ),

            "blocked_required_features":
                list(
                    self.blocked_required_features
                ),

            "correlated_evidence_ids":
                list(
                    self.correlated_evidence_ids
                ),

            "realized_outcome_evidence_ids":
                list(
                    self.realized_outcome_evidence_ids
                ),

            "counterfactual_evidence_ids":
                list(
                    self.counterfactual_evidence_ids
                ),

            "execution_evidence_ids":
                list(
                    self.execution_evidence_ids
                ),

            "derived_research_evidence_ids":
                list(
                    self.derived_research_evidence_ids
                ),

            "context_evidence_ids":
                list(
                    self.context_evidence_ids
                ),

            "usable_feature_count":
                self.usable_feature_count,

            "blocked_feature_count":
                self.blocked_feature_count,
        }


def _canonical_json(
    value: Any,
) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def _sha256_text(
    value: str,
) -> str:
    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def _parse_time(
    value: str,
) -> datetime:
    text = str(
        value
    ).strip()

    if text.endswith("Z"):
        text = (
            text[:-1]
            + "+00:00"
        )

    parsed = datetime.fromisoformat(
        text
    )

    if parsed.tzinfo is None:
        raise ValueError(
            "Timestamp must include timezone information."
        )

    return parsed.astimezone(
        timezone.utc
    )


def _canonical_time(
    value: str,
) -> str:
    return (
        _parse_time(
            value
        )
        .isoformat(
            timespec="microseconds"
        )
        .replace(
            "+00:00",
            "Z",
        )
    )


def classify_feature_family(
    feature_key: str,
) -> str:
    """
    Assign a stable research family to a feature.

    Unknown measurable market features remain available as
    generic market features rather than being discarded.
    """

    key = str(
        feature_key
    ).strip().lower()

    for family, needles in _FAMILY_RULES:
        if any(
            needle in key
            for needle in needles
        ):
            return family

    return "market"


def _bundle_for_opportunity(
    opportunity: CanonicalOpportunity,
    bundle: OpportunityBundle | None,
) -> OpportunityBundle:
    if bundle is not None:
        if (
            bundle.opportunity.opportunity_id
            != opportunity.opportunity_id
        ):
            raise ValueError(
                "Bundle does not belong to Opportunity."
            )

        return bundle

    return OpportunityBundle(
        opportunity=opportunity,

        correlated_evidence_ids=(),

        realized_outcome_evidence_ids=(),
        counterfactual_evidence_ids=(),
        execution_evidence_ids=(),
        derived_research_evidence_ids=(),
        context_evidence_ids=(),
    )


def build_unified_intelligence_context(
    opportunity: CanonicalOpportunity,
    *,
    decision_at: str | None = None,
    required_features: Sequence[str] = (),
    bundle: OpportunityBundle | None = None,
    supplemental_features: Sequence[
        SupplementalFeature
    ] = (),
) -> UnifiedIntelligenceContext:
    """
    Build the leakage-safe feature context available to a
    strategy at one specific decision time.

    Values that were unavailable at decision time remain in
    the audit ledger but are never exposed through
    decision_features.
    """

    opportunity_time = _canonical_time(
        opportunity.observed_at
    )

    decision_time = _canonical_time(
        decision_at
        or opportunity.observed_at
    )

    if (
        _parse_time(
            decision_time
        )
        < _parse_time(
            opportunity_time
        )
    ):
        raise ValueError(
            "decision_at cannot precede the "
            "Opportunity observation time."
        )

    attached = _bundle_for_opportunity(
        opportunity,
        bundle,
    )

    required = tuple(
        sorted(
            {
                str(item)
                for item
                in required_features
            }
        )
    )

    ledger: list[
        FeatureAvailabilityEntry
    ] = []

    decision_features: dict[
        str,
        Any,
    ] = {}

    family_members: dict[
        str,
        list[str],
    ] = {}

    # ---------------------------------------------------------
    # Canonical market features from the Opportunity anchor.
    # ---------------------------------------------------------

    for feature_key in sorted(
        opportunity.features
    ):
        value = (
            opportunity.features[
                feature_key
            ]
        )

        raw_available_at = (
            opportunity
            .feature_available_at
            .get(
                feature_key
            )
        )

        eligible = False
        block_reason: str | None = None
        available_at: str | None = None

        if raw_available_at is None:
            block_reason = (
                "missing_feature_availability_time"
            )

        else:
            try:
                available_at = _canonical_time(
                    raw_available_at
                )

                if (
                    _parse_time(
                        available_at
                    )
                    <= _parse_time(
                        decision_time
                    )
                ):
                    eligible = True

                else:
                    block_reason = (
                        "feature_available_after_decision"
                    )

            except Exception:
                block_reason = (
                    "invalid_feature_availability_time"
                )

        family = classify_feature_family(
            feature_key
        )

        family_members.setdefault(
            family,
            [],
        ).append(
            feature_key
        )

        entry = FeatureAvailabilityEntry(
            feature_key=feature_key,
            family=family,
            value=value,
            available_at=available_at,

            source_evidence_ids=tuple(
                sorted(
                    set(
                        opportunity
                        .market_evidence_ids
                    )
                )
            ),

            source_paths=tuple(
                sorted(
                    set(
                        opportunity
                        .source_paths
                    )
                )
            ),

            value_state=(
                "EXPLICIT_NULL"
                if value is None
                else "PRESENT"
            ),

            eligible_at_decision=eligible,
            block_reason=block_reason,
        )

        ledger.append(
            entry
        )

        if eligible:
            decision_features[
                feature_key
            ] = value

    # ---------------------------------------------------------
    # Supplemental decision-time intelligence.
    #
    # This is the bridge for the existing Phase 24 intelligence
    # systems:
    #
    # MTF momentum
    # liquidity quality
    # entry confirmation
    # token risk
    # market regime
    # setup quality
    # execution-cost/capacity estimates
    #
    # Outcome evidence is deliberately rejected.
    # ---------------------------------------------------------

    existing_keys = {
        entry.feature_key
        for entry
        in ledger
    }

    allowed_roles = {
        "market_context",
        "decision_context",
        "execution_estimate",
    }

    for feature in sorted(
        supplemental_features,
        key=lambda item:
            item.feature_key,
    ):
        feature_key = str(
            feature.feature_key
        ).strip()

        if not feature_key:
            raise ValueError(
                "Supplemental feature_key cannot be empty."
            )

        if feature_key in existing_keys:
            raise ValueError(
                f"Duplicate feature_key={feature_key!r}."
            )

        if (
            feature.evidence_role
            not in allowed_roles
        ):
            raise ValueError(
                "Outcome/research evidence cannot be "
                "injected as a decision-time feature."
            )

        existing_keys.add(
            feature_key
        )

        if feature.family is None:
            family = classify_feature_family(
                feature_key
            )

        else:
            family = str(
                feature.family
            ).strip()

            if not family:
                family = classify_feature_family(
                    feature_key
                )

        eligible = False
        block_reason: str | None = None
        available_at: str | None = None

        try:
            available_at = _canonical_time(
                feature.available_at
            )

            if (
                _parse_time(
                    available_at
                )
                <= _parse_time(
                    decision_time
                )
            ):
                eligible = True

            else:
                block_reason = (
                    "feature_available_after_decision"
                )

        except Exception:
            block_reason = (
                "invalid_feature_availability_time"
            )

        family_members.setdefault(
            family,
            [],
        ).append(
            feature_key
        )

        entry = FeatureAvailabilityEntry(
            feature_key=feature_key,
            family=family,
            value=feature.value,
            available_at=available_at,

            source_evidence_ids=tuple(
                sorted(
                    set(
                        feature
                        .source_evidence_ids
                    )
                )
            ),

            source_paths=tuple(
                sorted(
                    set(
                        feature
                        .source_paths
                    )
                )
            ),

            value_state=(
                "EXPLICIT_NULL"
                if feature.value is None
                else "PRESENT"
            ),

            eligible_at_decision=eligible,
            block_reason=block_reason,
        )

        ledger.append(
            entry
        )

        if eligible:
            decision_features[
                feature_key
            ] = feature.value

    ledger.sort(
        key=lambda item:
            item.feature_key
    )

    by_key = {
        entry.feature_key:
            entry
        for entry
        in ledger
    }

    missing_required: list[str] = []
    blocked_required: list[str] = []

    for feature_key in required:
        entry = by_key.get(
            feature_key
        )

        if (
            entry is None
            or entry.value is None
        ):
            missing_required.append(
                feature_key
            )

            continue

        if not entry.eligible_at_decision:
            blocked_required.append(
                feature_key
            )

    families = {
        family: tuple(
            sorted(
                keys
            )
        )
        for family, keys
        in sorted(
            family_members.items()
        )
    }

    # Correlated outcomes deliberately do NOT participate in
    # context identity. The exact same entry context therefore
    # remains identical when fixed, trailing, hybrid, or other
    # exit outcomes are attached later.
    context_identity = {
        "context_version":
            CONTEXT_VERSION,

        "opportunity_id":
            opportunity.opportunity_id,

        "decision_at":
            decision_time,

        "feature_ledger": [
            {
                "feature_key":
                    entry.feature_key,

                "family":
                    entry.family,

                "available_at":
                    entry.available_at,

                "value_state":
                    entry.value_state,

                "eligible_at_decision":
                    entry.eligible_at_decision,

                "block_reason":
                    entry.block_reason,

                "value": (
                    entry.value
                    if entry.eligible_at_decision
                    else None
                ),
            }
            for entry
            in ledger
        ],

        "required_features":
            required,
    }

    context_id = (
        "intelligence_"
        + _sha256_text(
            _canonical_json(
                context_identity
            )
        )[:32]
    )

    return UnifiedIntelligenceContext(
        context_id=context_id,
        context_version=CONTEXT_VERSION,

        opportunity_id=(
            opportunity.opportunity_id
        ),

        correlation_group_id=(
            opportunity.correlation_group_id
        ),

        token_address=(
            opportunity.token_address
        ),

        opportunity_observed_at=(
            opportunity_time
        ),

        decision_at=(
            decision_time
        ),

        feature_ledger=tuple(
            ledger
        ),

        decision_features={
            key:
                decision_features[key]
            for key
            in sorted(
                decision_features
            )
        },

        feature_families=(
            families
        ),

        required_features=(
            required
        ),

        missing_required_features=tuple(
            sorted(
                missing_required
            )
        ),

        blocked_required_features=tuple(
            sorted(
                blocked_required
            )
        ),

        correlated_evidence_ids=(
            attached
            .correlated_evidence_ids
        ),

        realized_outcome_evidence_ids=(
            attached
            .realized_outcome_evidence_ids
        ),

        counterfactual_evidence_ids=(
            attached
            .counterfactual_evidence_ids
        ),

        execution_evidence_ids=(
            attached
            .execution_evidence_ids
        ),

        derived_research_evidence_ids=(
            attached
            .derived_research_evidence_ids
        ),

        context_evidence_ids=(
            attached
            .context_evidence_ids
        ),
    )


def build_contexts_from_reconstruction(
    result: ReconstructionResult,
    *,
    required_features: Sequence[str] = (),
    decision_at_by_opportunity: Mapping[
        str,
        str,
    ] | None = None,
    supplemental_features_by_opportunity: Mapping[
        str,
        Sequence[
            SupplementalFeature
        ],
    ] | None = None,
) -> tuple[
    UnifiedIntelligenceContext,
    ...,
]:
    decisions = dict(
        decision_at_by_opportunity
        or {}
    )

    supplemental = dict(
        supplemental_features_by_opportunity
        or {}
    )

    bundle_by_id = {
        bundle.opportunity.opportunity_id:
            bundle
        for bundle
        in result.bundles
    }

    contexts = [
        build_unified_intelligence_context(
            opportunity,

            decision_at=(
                decisions.get(
                    opportunity.opportunity_id
                )
            ),

            required_features=(
                required_features
            ),

            bundle=(
                bundle_by_id.get(
                    opportunity.opportunity_id
                )
            ),

            supplemental_features=(
                supplemental.get(
                    opportunity.opportunity_id,
                    (),
                )
            ),
        )

        for opportunity
        in result.opportunities
    ]

    return tuple(
        sorted(
            contexts,
            key=lambda item: (
                item.token_address,
                item.opportunity_observed_at,
                item.opportunity_id,
            ),
        )
    )


def context_contract_manifest(
) -> dict[str, Any]:
    return {
        "context_version":
            CONTEXT_VERSION,

        "feature_ledger_schema_version":
            FEATURE_LEDGER_SCHEMA_VERSION,

        "feature_families": [
            "market",
            "momentum",
            "liquidity",
            "confirmation",
            "risk",
            "regime",
            "execution",
            "setup_quality",
        ],

        "rules": {
            "missing_features_are_not_invented":
                True,

            "explicit_null_is_preserved":
                True,

            "every_feature_requires_availability_time":
                True,

            "future_features_are_blocked":
                True,

            "invalid_availability_is_blocked":
                True,

            "decision_time_precedes_opportunity_allowed":
                False,

            "outcomes_are_decision_features":
                False,

            "counterfactuals_are_decision_features":
                False,

            "execution_outcomes_are_decision_features":
                False,

            "derived_research_is_decision_feature_input":
                False,

            "correlated_evidence_is_reference_only":
                True,

            "supplemental_decision_features_require_availability_time":
                True,

            "outcome_roles_cannot_be_injected_as_features":
                True,

            "duplicate_feature_keys_are_rejected":
                True,

            "fixed_and_trailing_outcomes_do_not_change_context":
                True,

            "read_only":
                READ_ONLY,

            "production_promotion_authority":
                AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED,

            "champion_mutation_authority":
                CHAMPION_MUTATION_ALLOWED,

            "paper_history_mutation_authority":
                PAPER_HISTORY_MUTATION_ALLOWED,

            "wallet_authority":
                WALLET_AUTHORITY,

            "real_money_execution_authority":
                REAL_MONEY_EXECUTION_ALLOWED,
        },
    }