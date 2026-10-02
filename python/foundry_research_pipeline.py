from __future__ import annotations

from dataclasses import (
    asdict,
    dataclass,
    is_dataclass,
    replace,
)
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
from typing import Any, Mapping

from python.foundry_historical_ingestion import (
    deduplicate_sources,
    discover_sources,
    iter_deduplicated_evidence,
)
from python.foundry_opportunity_reconstruction import (
    OpportunityBundle,
    ReconstructionResult,
    reconstruct_opportunities,
)


VERSION = "phase24_foundry_research_pipeline_v1"

CHECKPOINT_SCHEMA_VERSION = (
    "phase24_foundry_research_checkpoint_v1"
)

DEFAULT_MAX_CHECKPOINT_EVIDENCE_IDS = 10000
DEFAULT_MAX_CHECKPOINT_OPPORTUNITIES = 10000

_lock = threading.Lock()


def _utc_now() -> str:
    return datetime.now(
        timezone.utc
    ).isoformat()


def _jsonable(
    value: Any,
) -> Any:
    if is_dataclass(value):
        return _jsonable(
            asdict(value)
        )

    if isinstance(value, Mapping):
        return {
            str(key): _jsonable(item)
            for key, item
            in sorted(
                value.items(),
                key=lambda pair: str(pair[0]),
            )
        }

    if isinstance(
        value,
        (tuple, list),
    ):
        return [
            _jsonable(item)
            for item in value
        ]

    if isinstance(value, set):
        converted = [
            _jsonable(item)
            for item in value
        ]

        return sorted(
            converted,
            key=lambda item: json.dumps(
                item,
                sort_keys=True,
                default=str,
            ),
        )

    return value


def _stable_hash(
    value: Any,
) -> str:
    payload = json.dumps(
        _jsonable(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        default=str,
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def _empty_checkpoint() -> dict[str, Any]:
    return {
        "schema_version":
            CHECKPOINT_SCHEMA_VERSION,

        "pipeline_version":
            VERSION,

        "seen_evidence_ids":
            [],

        "opportunity_fingerprints":
            {},

        "last_source_snapshot_fingerprint":
            None,

        "last_evidence_snapshot_fingerprint":
            None,

        "committed_batch_count":
            0,

        "total_opportunity_versions_committed":
            0,

        "updated_at":
            None,
    }


def load_checkpoint(
    path: Path,
) -> dict[str, Any]:
    path = Path(path)

    if not path.exists():
        return _empty_checkpoint()

    try:
        data = json.loads(
            path.read_text(
                encoding="utf-8"
            )
        )
    except Exception as exc:
        raise ValueError(
            "invalid Foundry research checkpoint: "
            + str(exc)
        ) from exc

    if not isinstance(data, dict):
        raise ValueError(
            "invalid Foundry research checkpoint: "
            "root must be an object"
        )

    if (
        data.get("schema_version")
        != CHECKPOINT_SCHEMA_VERSION
    ):
        raise ValueError(
            "invalid Foundry research checkpoint: "
            "schema version mismatch"
        )

    if (
        data.get("pipeline_version")
        != VERSION
    ):
        raise ValueError(
            "invalid Foundry research checkpoint: "
            "pipeline version mismatch"
        )

    seen = data.get(
        "seen_evidence_ids"
    )

    fingerprints = data.get(
        "opportunity_fingerprints"
    )

    if (
        not isinstance(seen, list)
        or not all(
            isinstance(item, str)
            and item
            for item in seen
        )
    ):
        raise ValueError(
            "invalid Foundry research checkpoint: "
            "seen_evidence_ids"
        )

    if (
        not isinstance(fingerprints, dict)
        or not all(
            isinstance(key, str)
            and key
            and isinstance(value, str)
            and value
            for key, value
            in fingerprints.items()
        )
    ):
        raise ValueError(
            "invalid Foundry research checkpoint: "
            "opportunity_fingerprints"
        )

    for field in (
        "committed_batch_count",
        "total_opportunity_versions_committed",
    ):
        value = data.get(field, 0)

        if (
            not isinstance(value, int)
            or value < 0
        ):
            raise ValueError(
                "invalid Foundry research checkpoint: "
                + field
            )

    return {
        **_empty_checkpoint(),
        **data,

        "seen_evidence_ids":
            sorted(
                set(seen)
            ),

        "opportunity_fingerprints":
            dict(
                sorted(
                    fingerprints.items()
                )
            ),
    }


def _atomic_write(
    path: Path,
    payload: Mapping[str, Any],
) -> None:
    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Intentionally do NOT use .tmp, .partial,
    # or .pending suffixes. Production startup
    # hardening treats old files with those
    # suffixes as stale artifacts.
    fd, temp_name = tempfile.mkstemp(
        prefix=(
            "."
            + path.name
            + ".write-"
        ),
        dir=str(path.parent),
    )

    try:
        with os.fdopen(
            fd,
            "w",
            encoding="utf-8",
            newline="\n",
        ) as handle:
            json.dump(
                payload,
                handle,
                indent=2,
                sort_keys=True,
                default=str,
            )

            handle.write("\n")
            handle.flush()
            os.fsync(
                handle.fileno()
            )

        os.replace(
            temp_name,
            path,
        )

    finally:
        if os.path.exists(
            temp_name
        ):
            os.unlink(
                temp_name
            )


@dataclass(frozen=True)
class OpportunityWorkItem:
    opportunity_id: str
    correlation_group_id: str
    observed_at: str
    fingerprint: str
    opportunity: Mapping[str, Any]
    bundle: Mapping[str, Any]


@dataclass(frozen=True)
class ResearchPipelineBatch:
    pipeline_version: str
    checkpoint_fingerprint: str
    source_snapshot_fingerprint: str
    evidence_snapshot_fingerprint: str
    source_count: int
    evidence_count: int
    opportunity_count: int
    unresolved_count: int
    new_evidence_ids: tuple[str, ...]
    pending_opportunities: tuple[
        OpportunityWorkItem,
        ...,
    ]
    all_evidence_ids: tuple[str, ...]
    all_opportunity_fingerprints: Mapping[
        str,
        str,
    ]


def _bundle_payload(
    bundle: OpportunityBundle | None,
) -> Mapping[str, Any]:
    if bundle is None:
        return {
            "correlated_evidence_ids":
                (),

            "realized_outcome_evidence_ids":
                (),

            "counterfactual_evidence_ids":
                (),

            "execution_evidence_ids":
                (),

            "derived_research_evidence_ids":
                (),

            "context_evidence_ids":
                (),
        }

    payload = asdict(
        bundle
    )

    payload.pop(
        "opportunity",
        None,
    )

    return payload


def _checkpoint_fingerprint(
    checkpoint: Mapping[str, Any],
) -> str:
    # updated_at is deliberately excluded.
    # Logical checkpoint identity must not
    # change because of wall-clock time.
    identity = {
        key: value
        for key, value
        in checkpoint.items()
        if key != "updated_at"
    }

    return _stable_hash(
        identity
    )


def prepare_batch_from_reconstruction(
    reconstruction: ReconstructionResult,
    *,
    checkpoint_path: Path,
    source_snapshot_fingerprint: str,
    evidence_ids: tuple[str, ...] = (),
) -> ResearchPipelineBatch:
    checkpoint = load_checkpoint(
        checkpoint_path
    )

    previous_fingerprints = (
        checkpoint[
            "opportunity_fingerprints"
        ]
    )

    seen_evidence = set(
        checkpoint[
            "seen_evidence_ids"
        ]
    )

    bundle_by_id = {
        bundle.opportunity.opportunity_id:
            bundle
        for bundle
        in reconstruction.bundles
    }

    work_items: list[
        OpportunityWorkItem
    ] = []

    all_fingerprints: dict[
        str,
        str,
    ] = {}

    for opportunity in (
        reconstruction.opportunities
    ):
        bundle = bundle_by_id.get(
            opportunity.opportunity_id
        )

        opportunity_payload = asdict(
            opportunity
        )

        bundle_payload = (
            _bundle_payload(
                bundle
            )
        )

        fingerprint = _stable_hash(
            {
                "opportunity":
                    opportunity_payload,

                "bundle":
                    bundle_payload,
            }
        )

        all_fingerprints[
            opportunity.opportunity_id
        ] = fingerprint

        if (
            previous_fingerprints.get(
                opportunity.opportunity_id
            )
            == fingerprint
        ):
            continue

        work_items.append(
            OpportunityWorkItem(
                opportunity_id=(
                    opportunity
                    .opportunity_id
                ),

                correlation_group_id=(
                    opportunity
                    .correlation_group_id
                ),

                observed_at=(
                    opportunity
                    .observed_at
                ),

                fingerprint=(
                    fingerprint
                ),

                opportunity=(
                    opportunity_payload
                ),

                bundle=(
                    bundle_payload
                ),
            )
        )

    normalized_evidence_ids = tuple(
        sorted(
            set(
                evidence_ids
            )
        )
    )

    new_evidence_ids = tuple(
        evidence_id
        for evidence_id
        in normalized_evidence_ids
        if evidence_id
        not in seen_evidence
    )

    evidence_snapshot_fingerprint = (
        _stable_hash(
            normalized_evidence_ids
        )
    )

    return ResearchPipelineBatch(
        pipeline_version=VERSION,

        checkpoint_fingerprint=(
            _checkpoint_fingerprint(
                checkpoint
            )
        ),

        source_snapshot_fingerprint=(
            source_snapshot_fingerprint
        ),

        evidence_snapshot_fingerprint=(
            evidence_snapshot_fingerprint
        ),

        source_count=0,

        evidence_count=len(
            normalized_evidence_ids
        ),

        opportunity_count=len(
            reconstruction.opportunities
        ),

        unresolved_count=len(
            reconstruction.unresolved
        ),

        new_evidence_ids=(
            new_evidence_ids
        ),

        pending_opportunities=(
            tuple(
                work_items
            )
        ),

        all_evidence_ids=(
            normalized_evidence_ids
        ),

        all_opportunity_fingerprints=(
            dict(
                sorted(
                    all_fingerprints.items()
                )
            )
        ),
    )


def prepare_research_batch(
    evidence_root: str | Path,
    checkpoint_path: Path,
    *,
    include_noncanonical: bool = False,
    max_link_age_seconds: int = 1800,
) -> ResearchPipelineBatch:
    # IMPORTANT:
    # The cursor does NOT filter source evidence
    # before reconstruction.
    #
    # Every pass reconstructs from the complete
    # canonical evidence view. The checkpoint is
    # used only to decide which reconstructed
    # Opportunity versions still require research.
    sources = discover_sources(
        evidence_root,
        include_noncanonical=(
            include_noncanonical
        ),
    )

    deduplicated = (
        deduplicate_sources(
            sources
        )
    )

    evidence = tuple(
        iter_deduplicated_evidence(
            deduplicated
        )
    )

    reconstruction = (
        reconstruct_opportunities(
            evidence,
            max_link_age_seconds=(
                max_link_age_seconds
            ),
        )
    )

    source_snapshot = [
        {
            "canonical_path":
                item
                .canonical
                .relative_path,

            "canonical_sha256":
                item
                .canonical
                .content_sha256,

            "aliases":
                sorted(
                    alias.relative_path
                    for alias
                    in item.aliases
                ),
        }

        for item
        in deduplicated
    ]

    batch = (
        prepare_batch_from_reconstruction(
            reconstruction,

            checkpoint_path=(
                checkpoint_path
            ),

            source_snapshot_fingerprint=(
                _stable_hash(
                    source_snapshot
                )
            ),

            evidence_ids=tuple(
                item.evidence_id
                for item
                in evidence
            ),
        )
    )

    return replace(
        batch,
        source_count=len(
            deduplicated
        ),
    )


def commit_pipeline_batch(
    checkpoint_path: Path,
    batch: ResearchPipelineBatch,
) -> dict[str, Any]:
    if (
        batch.pipeline_version
        != VERSION
    ):
        raise ValueError(
            "cannot commit a batch "
            "from another pipeline version"
        )

    with _lock:
        current = load_checkpoint(
            checkpoint_path
        )

        current_fingerprint = (
            _checkpoint_fingerprint(
                current
            )
        )

        if (
            current_fingerprint
            != batch.checkpoint_fingerprint
        ):
            # Re-committing a batch that was
            # already successfully committed is
            # an exact no-op.
            already_applied = (
                all(
                    current[
                        "opportunity_fingerprints"
                    ].get(
                        item.opportunity_id
                    )
                    == item.fingerprint

                    for item
                    in batch.pending_opportunities
                )

                and set(
                    batch.all_evidence_ids
                ).issubset(
                    set(
                        current[
                            "seen_evidence_ids"
                        ]
                    )
                )

                and current.get(
                    "last_source_snapshot_fingerprint"
                )
                == batch.source_snapshot_fingerprint

                and current.get(
                    "last_evidence_snapshot_fingerprint"
                )
                == batch.evidence_snapshot_fingerprint
            )

            if already_applied:
                return current

            # A genuinely newer checkpoint must
            # never be overwritten by stale work.
            raise ValueError(
                "Foundry research checkpoint "
                "advanced since batch preparation"
            )

        fingerprints = dict(
            current[
                "opportunity_fingerprints"
            ]
        )

        for item in (
            batch.pending_opportunities
        ):
            expected = (
                batch
                .all_opportunity_fingerprints
                .get(
                    item.opportunity_id
                )
            )

            if (
                expected
                != item.fingerprint
            ):
                raise ValueError(
                    "batch opportunity "
                    "fingerprint mismatch"
                )

            fingerprints[
                item.opportunity_id
            ] = item.fingerprint

        seen_evidence = sorted(
            set(
                current[
                    "seen_evidence_ids"
                ]
            )
            |
            set(
                batch.all_evidence_ids
            )
        )

        max_evidence_ids = int(os.environ.get(
            "FOUNDRY_MAX_CHECKPOINT_EVIDENCE_IDS",
            str(DEFAULT_MAX_CHECKPOINT_EVIDENCE_IDS),
        ))
        max_opportunities = int(os.environ.get(
            "FOUNDRY_MAX_CHECKPOINT_OPPORTUNITIES",
            str(DEFAULT_MAX_CHECKPOINT_OPPORTUNITIES),
        ))
        if max_evidence_ids < 1000 or max_opportunities < 1000:
            raise ValueError("Foundry checkpoint bounds must be >= 1000")

        # The live evidence window is bounded. Older raw evidence remains on
        # disk, so the checkpoint only needs a bounded dedupe horizon.
        if len(seen_evidence) > max_evidence_ids:
            seen_evidence = seen_evidence[-max_evidence_ids:]

        if len(fingerprints) > max_opportunities:
            active_ids = set(batch.all_opportunity_fingerprints)
            retained = {
                key: value
                for key, value in fingerprints.items()
                if key in active_ids
            }
            if len(retained) < max_opportunities:
                for key in reversed(list(fingerprints)):
                    if key not in retained:
                        retained[key] = fingerprints[key]
                    if len(retained) >= max_opportunities:
                        break
            fingerprints = dict(list(retained.items())[:max_opportunities])

        newly_committed = sum(
            1
            for item
            in batch.pending_opportunities
            if (
                current[
                    "opportunity_fingerprints"
                ].get(
                    item.opportunity_id
                )
                != item.fingerprint
            )
        )

        new_evidence_count = len(
            set(
                batch.all_evidence_ids
            )
            -
            set(
                current[
                    "seen_evidence_ids"
                ]
            )
        )

        snapshot_changed = (
            current.get(
                "last_source_snapshot_fingerprint"
            )
            != batch.source_snapshot_fingerprint

            or current.get(
                "last_evidence_snapshot_fingerprint"
            )
            != batch.evidence_snapshot_fingerprint
        )

        # Exact replay of an already committed
        # logical state performs no write at all.
        if (
            newly_committed == 0
            and new_evidence_count == 0
            and not snapshot_changed
        ):
            return current

        payload = {
            "schema_version":
                CHECKPOINT_SCHEMA_VERSION,

            "pipeline_version":
                VERSION,

            "seen_evidence_ids":
                seen_evidence,

            "opportunity_fingerprints":
                dict(
                    sorted(
                        fingerprints.items()
                    )
                ),

            "last_source_snapshot_fingerprint":
                batch
                .source_snapshot_fingerprint,

            "last_evidence_snapshot_fingerprint":
                batch
                .evidence_snapshot_fingerprint,

            "committed_batch_count":
                int(
                    current.get(
                        "committed_batch_count",
                        0,
                    )
                )
                + 1,

            "total_opportunity_versions_committed":
                int(
                    current.get(
                        "total_opportunity_versions_committed",
                        0,
                    )
                )
                + newly_committed,

            "updated_at":
                _utc_now(),
        }

        _atomic_write(
            checkpoint_path,
            payload,
        )

        return payload


def pipeline_manifest() -> dict[str, Any]:
    return {
        "version":
            VERSION,

        "checkpoint_schema_version":
            CHECKPOINT_SCHEMA_VERSION,

        "full_evidence_reconstruction_each_pass":
            True,

        "cursor_filters_source_evidence":
            False,

        "opportunity_idempotency":
            (
                "canonical_opportunity_plus_"
                "bundle_fingerprint"
            ),

        "atomic_checkpoint_write":
            True,

        "stale_preflight_suffixes_used":
            False,

        "production_authority":
            False,

        "automatic_production_promotion":
            False,

        "wallet_authority":
            False,

        "real_money_execution_authority":
            False,
    }