from __future__ import annotations

import hashlib
import json

from bisect import bisect_right
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Sequence

from python.foundry_evidence_contract import (
    build_market_opportunity,
    build_provenance_ref,
)

from python.foundry_historical_ingestion import (
    NormalizedHistoricalEvidence,
)


RECONSTRUCTION_VERSION = (
    "phase24_foundry_opportunity_reconstruction_v1"
)

CORRELATION_SCHEMA_VERSION = (
    "phase24_foundry_correlation_link_v1"
)

DEFAULT_MAX_LINK_AGE_SECONDS = 30 * 60

READ_ONLY = True
AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False
CHAMPION_MUTATION_ALLOWED = False
PAPER_HISTORY_MUTATION_ALLOWED = False
WALLET_AUTHORITY = False
REAL_MONEY_EXECUTION_ALLOWED = False


_IDENTITY_KEYS = {
    "token_address",
    "address",
    "mint",
    "base_token_address",
    "symbol",
    "name",
}

_TIME_KEYS = {
    "observed_at",
    "timestamp",
    "available_at",
    "collected_at",
    "recorded_at",
    "created_at",
    "updated_at",
}

_ENTRY_REFERENCE_KEYS = (
    "opened_at",
    "entry_time",
    "entered_at",
    "decision_at",
    "observed_at",
    "timestamp",
)

_GENERAL_REFERENCE_KEYS = (
    "decision_at",
    "observed_at",
    "timestamp",
    "executed_at",
    "opened_at",
    "entry_time",
    "entered_at",
    "created_at",
    "recorded_at",
)


@dataclass(frozen=True)
class ReconstructionIssue:
    evidence_id: str
    reason: str
    source_path: str
    source_record_locator: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CanonicalOpportunity:
    opportunity_id: str
    correlation_group_id: str

    token_address: str
    observed_at: str

    anchor_evidence_id: str
    market_evidence_ids: tuple[str, ...]

    source_paths: tuple[str, ...]

    features: Mapping[str, Any]
    feature_available_at: Mapping[str, str]

    independent_sample_contribution: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CorrelationLink:
    evidence_id: str
    opportunity_id: str
    correlation_group_id: str

    link_type: str

    evidence_reference_time: str
    opportunity_observed_at: str

    lag_seconds: float

    token_address: str

    independent_sample_contribution: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OpportunityBundle:
    opportunity: CanonicalOpportunity

    correlated_evidence_ids: tuple[str, ...]
    realized_outcome_evidence_ids: tuple[str, ...]
    counterfactual_evidence_ids: tuple[str, ...]
    execution_evidence_ids: tuple[str, ...]
    derived_research_evidence_ids: tuple[str, ...]
    context_evidence_ids: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "opportunity":
                self.opportunity.to_dict(),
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
        }


@dataclass(frozen=True)
class ReconstructionResult:
    opportunities: tuple[CanonicalOpportunity, ...]
    links: tuple[CorrelationLink, ...]
    unresolved: tuple[ReconstructionIssue, ...]
    bundles: tuple[OpportunityBundle, ...]

    @property
    def independent_sample_count(self) -> int:
        return len(
            self.opportunities
        )

    @property
    def correlated_evidence_count(self) -> int:
        return len(
            self.links
        )

    def manifest(self) -> dict[str, Any]:
        link_types: dict[str, int] = {}

        for link in self.links:
            link_types[link.link_type] = (
                link_types.get(
                    link.link_type,
                    0,
                )
                + 1
            )

        return {
            "reconstruction_version":
                RECONSTRUCTION_VERSION,
            "correlation_schema_version":
                CORRELATION_SCHEMA_VERSION,
            "independent_opportunities":
                self.independent_sample_count,
            "correlated_evidence":
                self.correlated_evidence_count,
            "unresolved_evidence":
                len(
                    self.unresolved
                ),
            "link_type_counts":
                dict(
                    sorted(
                        link_types.items()
                    )
                ),
            "production_promotion_authority":
                False,
            "champion_mutation_authority":
                False,
            "paper_history_mutation_authority":
                False,
            "wallet_authority":
                False,
            "real_money_execution_authority":
                False,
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


def _string_or_none(
    value: Any,
) -> str | None:
    if value is None:
        return None

    text = str(value).strip()

    return text or None


def _parse_time(
    value: str,
) -> datetime:
    text = str(value).strip()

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
    parsed = _parse_time(
        value
    )

    return (
        parsed.isoformat(
            timespec="microseconds"
        )
        .replace(
            "+00:00",
            "Z",
        )
    )


def _correlation_group_id(
    opportunity_id: str,
) -> str:
    return (
        "correlation_"
        + _sha256_text(
            opportunity_id
        )[:32]
    )


def _extract_market_features(
    record: NormalizedHistoricalEvidence,
) -> dict[str, Any]:
    features: dict[str, Any] = {}

    for key, value in record.raw_payload.items():
        if key in _IDENTITY_KEYS:
            continue

        if key in _TIME_KEYS:
            continue

        features[str(key)] = value

    return features


def _market_record_time(
    record: NormalizedHistoricalEvidence,
) -> str | None:
    for key in (
        "observed_at",
        "timestamp",
    ):
        value = _string_or_none(
            record.raw_payload.get(
                key
            )
        )

        if value is not None:
            return value

    return _string_or_none(
        record.event_time
    )


def _reference_time(
    record: NormalizedHistoricalEvidence,
) -> str | None:
    payload = record.raw_payload

    if record.record_kind in {
        "closed_trade",
        "open_position_context",
    }:
        keys = _ENTRY_REFERENCE_KEYS

        for key in keys:
            value = _string_or_none(
                payload.get(
                    key
                )
            )

            if value is not None:
                return value

        # A closed trade with only closed_at must not
        # be attached to a market snapshot near its exit.
        return None

    for key in _GENERAL_REFERENCE_KEYS:
        value = _string_or_none(
            payload.get(
                key
            )
        )

        if value is not None:
            return value

    return _string_or_none(
        record.event_time
    )


def _link_type(
    record: NormalizedHistoricalEvidence,
) -> str:
    if record.realized_outcome:
        return "realized_outcome"

    if record.counterfactual:
        return "counterfactual"

    if (
        record.source_kind
        == "execution_evidence"
    ):
        return "execution"

    if (
        record.record_kind
        == "open_position_context"
    ):
        return "open_position_context"

    if record.derived_research:
        return "derived_research"

    return "correlated_context"


def _deduplicate_evidence(
    records: Iterable[
        NormalizedHistoricalEvidence
    ],
) -> tuple[
    NormalizedHistoricalEvidence,
    ...,
]:
    by_id: dict[
        str,
        NormalizedHistoricalEvidence,
    ] = {}

    for record in records:
        existing = by_id.get(
            record.evidence_id
        )

        if existing is None:
            by_id[
                record.evidence_id
            ] = record
            continue

        if existing != record:
            raise ValueError(
                "Conflicting normalized evidence "
                f"shares evidence_id={record.evidence_id}"
            )

    return tuple(
        by_id[key]
        for key in sorted(by_id)
    )


def reconstruct_opportunities(
    records: Iterable[
        NormalizedHistoricalEvidence
    ],
    *,
    max_link_age_seconds: int = (
        DEFAULT_MAX_LINK_AGE_SECONDS
    ),
) -> ReconstructionResult:
    if max_link_age_seconds < 0:
        raise ValueError(
            "max_link_age_seconds must be >= 0"
        )

    evidence = _deduplicate_evidence(
        records
    )

    issues: list[
        ReconstructionIssue
    ] = []

    market_groups: dict[
        tuple[str, str],
        list[
            NormalizedHistoricalEvidence
        ],
    ] = {}

    non_market: list[
        NormalizedHistoricalEvidence
    ] = []

    for record in evidence:
        if (
            record.source_kind
            != "market_observation"
        ):
            non_market.append(
                record
            )
            continue

        token_address = _string_or_none(
            record.token_address
        )

        if token_address is None:
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "market_missing_explicit_token_address"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        observed_at = _market_record_time(
            record
        )

        if observed_at is None:
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "market_missing_observation_time"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        try:
            canonical_time = _canonical_time(
                observed_at
            )
        except Exception:
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "market_invalid_observation_time"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        key = (
            token_address,
            canonical_time,
        )

        market_groups.setdefault(
            key,
            [],
        ).append(
            record
        )

    opportunities: list[
        CanonicalOpportunity
    ] = []

    for (
        token_address,
        observed_at,
    ), group in sorted(
        market_groups.items(),
        key=lambda item: (
            item[0][0],
            item[0][1],
        ),
    ):
        ordered_group = sorted(
            group,
            key=lambda item: (
                item.evidence_id,
                item.source_path,
                item.source_record_locator,
            ),
        )

        anchor = ordered_group[0]

        features = _extract_market_features(
            anchor
        )

        feature_available_at = {
            key: observed_at
            for key in sorted(
                features
            )
        }

        provenance = [
            build_provenance_ref(
                source_path=(
                    anchor.source_path
                ),
                source_record_locator=(
                    anchor.source_record_locator
                ),
            )
        ]

        contract_opportunity = (
            build_market_opportunity(
                token_address=token_address,
                observed_at=observed_at,
                features=features,
                feature_available_at=(
                    feature_available_at
                ),
                provenance=provenance,
            )
        )

        opportunity_id = (
            contract_opportunity
            .opportunity_id
        )

        opportunities.append(
            CanonicalOpportunity(
                opportunity_id=(
                    opportunity_id
                ),
                correlation_group_id=(
                    _correlation_group_id(
                        opportunity_id
                    )
                ),
                token_address=(
                    token_address
                ),
                observed_at=(
                    observed_at
                ),
                anchor_evidence_id=(
                    anchor.evidence_id
                ),
                market_evidence_ids=tuple(
                    sorted(
                        item.evidence_id
                        for item in ordered_group
                    )
                ),
                source_paths=tuple(
                    sorted(
                        {
                            item.source_path
                            for item
                            in ordered_group
                        }
                    )
                ),
                features=features,
                feature_available_at=(
                    feature_available_at
                ),
            )
        )


    # phase24 canonical-bucket collision repair
    #
    # build_market_opportunity() deliberately assigns identity by
    # token + canonical time bucket. Historical market evidence may
    # contain several legitimate observations inside that same bucket.
    #
    # Those observations are correlated evidence for ONE independent
    # market Opportunity. They must not create multiple independent
    # samples and must not trigger a canonical-ID collision.
    #
    # Use the earliest observation as the canonical feature snapshot.
    # Later observations in the bucket remain attached as evidence but
    # cannot leak later feature values into the earlier Opportunity.
    coalesced_opportunities: dict[
        str,
        CanonicalOpportunity,
    ] = {}

    for opportunity in opportunities:
        existing = coalesced_opportunities.get(
            opportunity.opportunity_id
        )

        if existing is None:
            coalesced_opportunities[
                opportunity.opportunity_id
            ] = opportunity
            continue

        if (
            existing.token_address
            != opportunity.token_address
        ):
            raise ValueError(
                "Canonical Opportunity ID collision "
                "across different tokens."
            )

        if (
            existing.correlation_group_id
            != opportunity.correlation_group_id
        ):
            raise ValueError(
                "Canonical Opportunity ID collision "
                "across correlation groups."
            )

        canonical = min(
            (existing, opportunity),
            key=lambda item: (
                item.observed_at,
                item.anchor_evidence_id,
            ),
        )

        market_evidence_ids = tuple(
            sorted(
                set(existing.market_evidence_ids)
                | set(opportunity.market_evidence_ids)
            )
        )

        source_paths = tuple(
            sorted(
                set(existing.source_paths)
                | set(opportunity.source_paths)
            )
        )

        coalesced_opportunities[
            opportunity.opportunity_id
        ] = CanonicalOpportunity(
            opportunity_id=(
                canonical.opportunity_id
            ),
            correlation_group_id=(
                canonical.correlation_group_id
            ),
            token_address=(
                canonical.token_address
            ),
            observed_at=(
                canonical.observed_at
            ),
            anchor_evidence_id=(
                canonical.anchor_evidence_id
            ),
            market_evidence_ids=(
                market_evidence_ids
            ),
            source_paths=(
                source_paths
            ),
            features=dict(
                canonical.features
            ),
            feature_available_at=dict(
                canonical.feature_available_at
            ),
            independent_sample_contribution=1,
        )

    opportunities = sorted(
        coalesced_opportunities.values(),
        key=lambda item: (
            item.token_address,
            item.observed_at,
            item.opportunity_id,
        ),
    )

    opportunity_ids = [
        item.opportunity_id
        for item in opportunities
    ]

    if (
        len(opportunity_ids)
        != len(set(opportunity_ids))
    ):
        raise ValueError(
            "Canonical Opportunity ID collision detected."
        )

    by_token: dict[
        str,
        list[
            tuple[
                datetime,
                CanonicalOpportunity,
            ]
        ],
    ] = {}

    for opportunity in opportunities:
        by_token.setdefault(
            opportunity.token_address,
            [],
        ).append(
            (
                _parse_time(
                    opportunity.observed_at
                ),
                opportunity,
            )
        )

    for token in by_token:
        by_token[token].sort(
            key=lambda item: (
                item[0],
                item[1].opportunity_id,
            )
        )

    links: list[
        CorrelationLink
    ] = []

    for record in sorted(
        non_market,
        key=lambda item: (
            item.evidence_id,
            item.source_path,
            item.source_record_locator,
        ),
    ):
        token_address = _string_or_none(
            record.token_address
        )

        if token_address is None:
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "correlated_evidence_missing_explicit_token_address"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        reference_time = _reference_time(
            record
        )

        if reference_time is None:
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "correlated_evidence_missing_entry_or_decision_time"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        try:
            reference_dt = _parse_time(
                reference_time
            )

            reference_time_canonical = (
                _canonical_time(
                    reference_time
                )
            )
        except Exception:
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "correlated_evidence_invalid_reference_time"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        token_candidates = by_token.get(
            token_address
        )

        if not token_candidates:
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "no_market_opportunity_for_token"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        candidate_times = [
            item[0]
            for item in token_candidates
        ]

        index = (
            bisect_right(
                candidate_times,
                reference_dt,
            )
            - 1
        )

        if index < 0:
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "future_market_opportunity_not_allowed"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        opportunity_dt, opportunity = (
            token_candidates[index]
        )

        lag_seconds = (
            reference_dt
            - opportunity_dt
        ).total_seconds()

        if lag_seconds < 0:
            raise AssertionError(
                "Future Opportunity linkage escaped protection."
            )

        if (
            lag_seconds
            > max_link_age_seconds
        ):
            issues.append(
                ReconstructionIssue(
                    evidence_id=(
                        record.evidence_id
                    ),
                    reason=(
                        "market_opportunity_outside_link_window"
                    ),
                    source_path=(
                        record.source_path
                    ),
                    source_record_locator=(
                        record.source_record_locator
                    ),
                )
            )
            continue

        links.append(
            CorrelationLink(
                evidence_id=(
                    record.evidence_id
                ),
                opportunity_id=(
                    opportunity.opportunity_id
                ),
                correlation_group_id=(
                    opportunity
                    .correlation_group_id
                ),
                link_type=(
                    _link_type(
                        record
                    )
                ),
                evidence_reference_time=(
                    reference_time_canonical
                ),
                opportunity_observed_at=(
                    opportunity.observed_at
                ),
                lag_seconds=(
                    lag_seconds
                ),
                token_address=(
                    token_address
                ),
            )
        )

    links.sort(
        key=lambda item: (
            item.opportunity_id,
            item.evidence_id,
            item.link_type,
        )
    )

    issues.sort(
        key=lambda item: (
            item.evidence_id,
            item.reason,
        )
    )

    links_by_opportunity: dict[
        str,
        list[
            CorrelationLink
        ],
    ] = {}

    for link in links:
        links_by_opportunity.setdefault(
            link.opportunity_id,
            [],
        ).append(
            link
        )

    bundles: list[
        OpportunityBundle
    ] = []

    for opportunity in sorted(
        opportunities,
        key=lambda item: (
            item.token_address,
            item.observed_at,
            item.opportunity_id,
        ),
    ):
        opportunity_links = (
            links_by_opportunity.get(
                opportunity.opportunity_id,
                [],
            )
        )

        correlated = tuple(
            sorted(
                link.evidence_id
                for link
                in opportunity_links
            )
        )

        realized = tuple(
            sorted(
                link.evidence_id
                for link
                in opportunity_links
                if (
                    link.link_type
                    == "realized_outcome"
                )
            )
        )

        counterfactual = tuple(
            sorted(
                link.evidence_id
                for link
                in opportunity_links
                if (
                    link.link_type
                    == "counterfactual"
                )
            )
        )

        execution = tuple(
            sorted(
                link.evidence_id
                for link
                in opportunity_links
                if (
                    link.link_type
                    == "execution"
                )
            )
        )

        derived = tuple(
            sorted(
                link.evidence_id
                for link
                in opportunity_links
                if (
                    link.link_type
                    == "derived_research"
                )
            )
        )

        context = tuple(
            sorted(
                link.evidence_id
                for link
                in opportunity_links
                if link.link_type in {
                    "open_position_context",
                    "correlated_context",
                }
            )
        )

        bundles.append(
            OpportunityBundle(
                opportunity=opportunity,
                correlated_evidence_ids=(
                    correlated
                ),
                realized_outcome_evidence_ids=(
                    realized
                ),
                counterfactual_evidence_ids=(
                    counterfactual
                ),
                execution_evidence_ids=(
                    execution
                ),
                derived_research_evidence_ids=(
                    derived
                ),
                context_evidence_ids=(
                    context
                ),
            )
        )

    return ReconstructionResult(
        opportunities=tuple(
            sorted(
                opportunities,
                key=lambda item: (
                    item.token_address,
                    item.observed_at,
                    item.opportunity_id,
                ),
            )
        ),
        links=tuple(
            links
        ),
        unresolved=tuple(
            issues
        ),
        bundles=tuple(
            bundles
        ),
    )


def reconstruction_contract_manifest() -> dict[str, Any]:
    return {
        "reconstruction_version":
            RECONSTRUCTION_VERSION,
        "correlation_schema_version":
            CORRELATION_SCHEMA_VERSION,
        "default_max_link_age_seconds":
            DEFAULT_MAX_LINK_AGE_SECONDS,
        "rules": {
            "one_token_time_market_snapshot_one_independent_sample":
                True,
            "market_anchor_requires_explicit_token_address":
                True,
            "market_anchor_requires_observation_time":
                True,
            "token_key_does_not_replace_missing_token_address":
                True,
            "correlated_evidence_requires_explicit_token_address":
                True,
            "correlated_evidence_requires_entry_or_decision_time":
                True,
            "latest_prior_opportunity_only":
                True,
            "future_opportunity_linking":
                False,
            "link_window_is_bounded":
                True,
            "strategy_decisions_add_independent_samples":
                False,
            "realized_outcomes_add_independent_samples":
                False,
            "counterfactuals_add_independent_samples":
                False,
            "execution_records_add_independent_samples":
                False,
            "derived_research_adds_independent_samples":
                False,
            "fixed_and_trailing_variants_share_underlying_opportunity":
                True,
            "closed_trade_exit_time_not_used_as_entry_identity":
                True,
            "input_order_changes_identity":
                False,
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
