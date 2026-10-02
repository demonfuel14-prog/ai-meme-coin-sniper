from __future__ import annotations

import csv
import hashlib
import json
import ijson
import sqlite3

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator, Mapping, Sequence


INGESTION_VERSION = (
    "phase24_foundry_historical_ingestion_v1"
)

NORMALIZED_EVIDENCE_SCHEMA_VERSION = (
    "phase24_foundry_normalized_evidence_v1"
)

READ_ONLY = True
AUTOMATIC_PRODUCTION_PROMOTION_ALLOWED = False
WALLET_AUTHORITY = False
REAL_MONEY_EXECUTION_ALLOWED = False
CHAMPION_MUTATION_ALLOWED = False
PAPER_HISTORY_MUTATION_ALLOWED = False


PERSISTENT_REFERENCE_PATTERNS = (
    "challenger_test_state.json",
    "champion_challenger_history.json",
    "champion_challenger_shadow_history.json",
    "champion_config.json",
    "experiment_database.sqlite3",
    "experiment_database_recovery_state.json",
    "experiment_history.json",
    "learning_history.json",
    "paper_trade_history.json",
    "phase21_candidate_leaderboard.json",
    "phase22_counterfactual_state.json",
    "phase22_market_observations.json",
    "phase22_winrate_research.json",
    "phase23_evolution_leaderboard.json",
    "phase23_evolution_state.json",
    "phase23_manual_promotion_history.json",
    "phase23_strategy_archive.json",
    "production_paper_epoch.json",
    "production_paper_rollover_request.json",
    "production_paper_rollover_state.json",
    "simulated_execution_history.jsonl",
    "strategy_proposal_history.json",
    "trade_quality_learning_evidence.json",
    "{safe_test_id}_champion_paper_trade_history.json",
    "{safe_test_id}_observations.json",
    "{safe_test_id}_paper_trade_history.json",
)


@dataclass(frozen=True)
class SourceClassification:
    source_kind: str
    evidence_role: str
    independent_opportunity_evidence: bool
    realized_outcome_source: bool
    counterfactual_source: bool
    derived_research_source: bool


@dataclass(frozen=True)
class SourceDescriptor:
    absolute_path: str
    relative_path: str
    basename: str
    content_sha256: str
    byte_size: int
    scope: str
    default_selected: bool
    source_kind: str
    evidence_role: str
    independent_opportunity_evidence: bool
    realized_outcome_source: bool
    counterfactual_source: bool
    derived_research_source: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DeduplicatedSource:
    canonical: SourceDescriptor
    aliases: tuple[SourceDescriptor, ...]

    @property
    def content_sha256(self) -> str:
        return self.canonical.content_sha256

    @property
    def copy_count(self) -> int:
        return 1 + len(self.aliases)

    def to_dict(self) -> dict[str, Any]:
        return {
            "canonical": self.canonical.to_dict(),
            "aliases": [
                item.to_dict()
                for item in self.aliases
            ],
            "copy_count": self.copy_count,
            "content_sha256": self.content_sha256,
        }


@dataclass(frozen=True)
class NormalizedHistoricalEvidence:
    schema_version: str
    ingestion_version: str

    evidence_id: str

    source_path: str
    source_basename: str
    source_hash: str
    source_record_locator: str
    source_record_hash: str

    source_kind: str
    evidence_role: str

    record_kind: str

    event_time: str | None
    available_at: str | None

    token_address: str | None
    token_key: str | None
    symbol: str | None

    epoch_id: str | None
    strategy_id: str | None
    test_id: str | None
    decision: str | None

    independent_sample_eligible: bool
    realized_outcome: bool
    counterfactual: bool
    derived_research: bool

    opportunity_id: None
    correlation_group_id: None

    raw_payload: Mapping[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_MARKET = SourceClassification(
    source_kind="market_observation",
    evidence_role="independent_market_evidence",
    independent_opportunity_evidence=True,
    realized_outcome_source=False,
    counterfactual_source=False,
    derived_research_source=False,
)

_PAPER = SourceClassification(
    source_kind="paper_outcome",
    evidence_role="linked_realized_outcome",
    independent_opportunity_evidence=False,
    realized_outcome_source=True,
    counterfactual_source=False,
    derived_research_source=False,
)

_CHALLENGER_PAPER = SourceClassification(
    source_kind="challenger_paper_outcome",
    evidence_role="linked_challenger_outcome",
    independent_opportunity_evidence=False,
    realized_outcome_source=True,
    counterfactual_source=False,
    derived_research_source=True,
)

_EXECUTION = SourceClassification(
    source_kind="execution_evidence",
    evidence_role="derived_execution_cost_evidence",
    independent_opportunity_evidence=False,
    realized_outcome_source=False,
    counterfactual_source=False,
    derived_research_source=True,
)

_COUNTERFACTUAL = SourceClassification(
    source_kind="counterfactual_evidence",
    evidence_role="correlated_counterfactual_evidence",
    independent_opportunity_evidence=False,
    realized_outcome_source=False,
    counterfactual_source=True,
    derived_research_source=True,
)

_LEARNING = SourceClassification(
    source_kind="learning_evidence",
    evidence_role="derived_learning_evidence",
    independent_opportunity_evidence=False,
    realized_outcome_source=False,
    counterfactual_source=False,
    derived_research_source=True,
)

_EVOLUTION = SourceClassification(
    source_kind="evolution_research",
    evidence_role="derived_evolution_research",
    independent_opportunity_evidence=False,
    realized_outcome_source=False,
    counterfactual_source=False,
    derived_research_source=True,
)

_EXPERIMENT = SourceClassification(
    source_kind="experiment_challenger",
    evidence_role="derived_experiment_evidence",
    independent_opportunity_evidence=False,
    realized_outcome_source=False,
    counterfactual_source=False,
    derived_research_source=True,
)

_METADATA = SourceClassification(
    source_kind="strategy_metadata",
    evidence_role="metadata_only",
    independent_opportunity_evidence=False,
    realized_outcome_source=False,
    counterfactual_source=False,
    derived_research_source=True,
)


def _normalized_path_text(
    relative_path: str | Path,
) -> str:
    return (
        str(relative_path)
        .replace("\\", "/")
        .lstrip("./")
    )


def classify_source(
    relative_path: str | Path,
) -> SourceClassification | None:
    relative = _normalized_path_text(
        relative_path
    )

    lower = relative.lower()
    name = Path(relative).name.lower()

    is_challenger_path = (
        "challenger_observations/" in lower
        or "challenger_test_archives/" in lower
        or "challenger_test_results/" in lower
        or name.startswith("challenger_test_")
    )

    if name == "phase22_market_observations.json":
        return _MARKET

    if "paper_trade_history" in name:
        if is_challenger_path:
            return _CHALLENGER_PAPER

        return _PAPER

    if name == "simulated_execution_history.jsonl":
        return _EXECUTION

    if name == "phase22_counterfactual_state.json":
        return _COUNTERFACTUAL

    if name in {
        "trade_quality_learning_evidence.json",
        "learning_history.json",
    }:
        return _LEARNING

    if name in {
        "phase21_candidate_leaderboard.json",
        "phase22_winrate_research.json",
        "phase23_evolution_leaderboard.json",
        "phase23_evolution_state.json",
        "phase23_manual_promotion_history.json",
        "phase23_strategy_archive.json",
    }:
        return _EVOLUTION

    if name in {
        "challenger_test_state.json",
        "champion_challenger_history.json",
        "champion_challenger_shadow_history.json",
        "experiment_database.sqlite3",
        "experiment_database_recovery_state.json",
        "experiment_history.json",
        "strategy_proposal_history.json",
    }:
        return _EXPERIMENT

    if is_challenger_path:
        return _EXPERIMENT

    if name in {
        "champion_config.json",
        "production_paper_epoch.json",
        "production_paper_rollover_request.json",
        "production_paper_rollover_state.json",
    }:
        return _METADATA

    return None


def classify_scope(
    relative_path: str | Path,
) -> tuple[str, bool]:
    relative = (
        _normalized_path_text(relative_path)
        .lower()
    )

    if relative.startswith(
        "backups/production_paper_rollover_staging/"
    ):
        return (
            "rollover_staging",
            False,
        )

    if relative.startswith(
        "backups/phase24_pre_reset_emergency/"
    ):
        return (
            "duplicate_audit_backup",
            False,
        )

    if relative.startswith(
        "backups/production_paper_epochs/"
    ):
        return (
            "historical_paper_epoch",
            True,
        )

    if relative.startswith("backups/"):
        return (
            "backup_archive",
            False,
        )

    return (
        "active_or_explicit_history",
        True,
    )


def canonical_json(
    value: Any,
) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )


def sha256_bytes(
    value: bytes,
) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(
    path: str | Path,
) -> str:
    digest = hashlib.sha256()

    with Path(path).open("rb") as handle:
        for chunk in iter(
            lambda: handle.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def describe_source(
    path: str | Path,
    *,
    root: str | Path | None = None,
) -> SourceDescriptor:
    source = Path(path)

    if not source.is_file():
        raise FileNotFoundError(source)

    if root is None:
        relative = source.name
    else:
        relative = (
            source.resolve()
            .relative_to(Path(root).resolve())
            .as_posix()
        )

    classification = classify_source(
        relative
    )

    if classification is None:
        raise ValueError(
            f"Unrecognized historical source: {relative}"
        )

    scope, default_selected = (
        classify_scope(relative)
    )

    return SourceDescriptor(
        absolute_path=str(source.resolve()),
        relative_path=relative,
        basename=source.name,
        content_sha256=sha256_file(source),
        byte_size=source.stat().st_size,
        scope=scope,
        default_selected=default_selected,
        source_kind=classification.source_kind,
        evidence_role=classification.evidence_role,
        independent_opportunity_evidence=(
            classification
            .independent_opportunity_evidence
        ),
        realized_outcome_source=(
            classification
            .realized_outcome_source
        ),
        counterfactual_source=(
            classification
            .counterfactual_source
        ),
        derived_research_source=(
            classification
            .derived_research_source
        ),
    )


def discover_sources(
    root: str | Path,
    *,
    include_noncanonical: bool = False,
) -> tuple[SourceDescriptor, ...]:
    base = Path(root)

    if not base.is_dir():
        raise NotADirectoryError(base)

    found: list[SourceDescriptor] = []

    for path in sorted(
        (
            item
            for item in base.rglob("*")
            if item.is_file()
        ),
        key=lambda item: item.as_posix(),
    ):
        relative = (
            path.resolve()
            .relative_to(base.resolve())
            .as_posix()
        )

        if classify_source(relative) is None:
            continue

        descriptor = describe_source(
            path,
            root=base,
        )

        if (
            descriptor.default_selected
            or include_noncanonical
        ):
            found.append(descriptor)

    return tuple(found)


def _canonical_source_rank(
    source: SourceDescriptor,
) -> tuple[int, int, str]:
    scope_rank = {
        "active_or_explicit_history": 0,
        "historical_paper_epoch": 1,
        "duplicate_audit_backup": 2,
        "backup_archive": 3,
        "rollover_staging": 4,
    }.get(
        source.scope,
        9,
    )

    return (
        scope_rank,
        len(Path(source.relative_path).parts),
        source.relative_path,
    )


def deduplicate_sources(
    sources: Iterable[SourceDescriptor],
) -> tuple[DeduplicatedSource, ...]:
    groups: dict[
        str,
        list[SourceDescriptor],
    ] = {}

    for source in sources:
        groups.setdefault(
            source.content_sha256,
            [],
        ).append(source)

    output: list[DeduplicatedSource] = []

    for source_hash in sorted(groups):
        copies = sorted(
            groups[source_hash],
            key=_canonical_source_rank,
        )

        output.append(
            DeduplicatedSource(
                canonical=copies[0],
                aliases=tuple(copies[1:]),
            )
        )

    return tuple(output)


def _mapping(
    value: Any,
) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)

    return {
        "value": value,
    }


def _collection_records(
    value: Any,
    *,
    prefix: str,
) -> Iterator[
    tuple[
        str,
        dict[str, Any],
        str | None,
        str,
        dict[str, Any],
    ]
]:
    if isinstance(value, Sequence) and not isinstance(
        value,
        (str, bytes, bytearray),
    ):
        for index, item in enumerate(value):
            yield (
                f"{prefix}/{index}",
                _mapping(item),
                None,
                prefix,
                {},
            )

        return

    if isinstance(value, Mapping):
        for key in sorted(
            value,
            key=lambda item: str(item),
        ):
            yield (
                f"{prefix}/{key}",
                _mapping(value[key]),
                None,
                prefix,
                {},
            )

        return

    yield (
        prefix,
        _mapping(value),
        None,
        prefix,
        {},
    )


def _iter_market_records(
    document: Any,
) -> Iterator[
    tuple[
        str,
        dict[str, Any],
        str | None,
        str,
        dict[str, Any],
    ]
]:
    if not isinstance(document, Mapping):
        yield from _collection_records(
            document,
            prefix="market",
        )
        return

    tokens = document.get("tokens")

    if tokens is None:
        yield (
            "$",
            dict(document),
            None,
            "market_document",
            {},
        )
        return

    if isinstance(tokens, Mapping):
        for token_key in sorted(
            tokens,
            key=lambda item: str(item),
        ):
            bucket = tokens[token_key]

            if isinstance(
                bucket,
                Sequence,
            ) and not isinstance(
                bucket,
                (str, bytes, bytearray),
            ):
                for index, item in enumerate(bucket):
                    yield (
                        f"tokens/{token_key}/{index}",
                        _mapping(item),
                        str(token_key),
                        "market_observation",
                        {},
                    )

                continue

            if isinstance(bucket, Mapping):
                nested_key = None

                for candidate in (
                    "observations",
                    "snapshots",
                    "history",
                    "records",
                ):
                    candidate_value = (
                        bucket.get(candidate)
                    )

                    if isinstance(
                        candidate_value,
                        Sequence,
                    ) and not isinstance(
                        candidate_value,
                        (str, bytes, bytearray),
                    ):
                        nested_key = candidate
                        break

                if nested_key is not None:
                    for index, item in enumerate(
                        bucket[nested_key]
                    ):
                        yield (
                            (
                                f"tokens/{token_key}/"
                                f"{nested_key}/{index}"
                            ),
                            _mapping(item),
                            str(token_key),
                            "market_observation",
                            {},
                        )

                    continue

            yield (
                f"tokens/{token_key}",
                _mapping(bucket),
                str(token_key),
                "market_observation",
                {},
            )

        return

    if isinstance(
        tokens,
        Sequence,
    ) and not isinstance(
        tokens,
        (str, bytes, bytearray),
    ):
        for index, item in enumerate(tokens):
            yield (
                f"tokens/{index}",
                _mapping(item),
                None,
                "market_observation",
                {},
            )

        return

    yield (
        "tokens",
        _mapping(tokens),
        None,
        "market_observation",
        {},
    )


def _iter_paper_records(
    document: Any,
) -> Iterator[
    tuple[
        str,
        dict[str, Any],
        str | None,
        str,
        dict[str, Any],
    ]
]:
    if not isinstance(document, Mapping):
        yield from _collection_records(
            document,
            prefix="paper",
        )
        return

    context = {
        key: document.get(key)
        for key in (
            "epoch_id",
            "created_at",
            "updated_at",
            "starting_balance",
        )
        if key in document
    }

    yielded = False

    for collection, kind in (
        (
            "closed_trades",
            "closed_trade",
        ),
        (
            "open_positions",
            "open_position_context",
        ),
    ):
        value = document.get(collection)

        if isinstance(
            value,
            Sequence,
        ) and not isinstance(
            value,
            (str, bytes, bytearray),
        ):
            for index, item in enumerate(value):
                yielded = True

                yield (
                    f"{collection}/{index}",
                    _mapping(item),
                    None,
                    kind,
                    context,
                )

        elif isinstance(value, Mapping):
            for key in sorted(
                value,
                key=lambda item: str(item),
            ):
                yielded = True

                yield (
                    f"{collection}/{key}",
                    _mapping(value[key]),
                    str(key),
                    kind,
                    context,
                )

    if not yielded:
        yield (
            "$",
            dict(document),
            None,
            "paper_document",
            context,
        )


def _iter_json_records(
    document: Any,
    descriptor: SourceDescriptor,
) -> Iterator[
    tuple[
        str,
        dict[str, Any],
        str | None,
        str,
        dict[str, Any],
    ]
]:
    if (
        descriptor.source_kind
        == "market_observation"
    ):
        yield from _iter_market_records(
            document
        )
        return

    if descriptor.source_kind in {
        "paper_outcome",
        "challenger_paper_outcome",
    }:
        yield from _iter_paper_records(
            document
        )
        return

    if isinstance(
        document,
        Sequence,
    ) and not isinstance(
        document,
        (str, bytes, bytearray),
    ):
        for index, item in enumerate(document):
            yield (
                f"$/{index}",
                _mapping(item),
                None,
                "record",
                {},
            )

        return

    if not isinstance(document, Mapping):
        yield (
            "$",
            _mapping(document),
            None,
            "document",
            {},
        )
        return

    preferred_collections: tuple[str, ...]

    if (
        descriptor.source_kind
        == "counterfactual_evidence"
    ):
        preferred_collections = (
            "records",
            "pending",
            "censored",
        )

    elif (
        descriptor.source_kind
        == "learning_evidence"
    ):
        preferred_collections = (
            "entries",
            "records",
            "history",
        )

    elif (
        descriptor.source_kind
        == "evolution_research"
    ):
        preferred_collections = (
            "strategies",
            "archive",
            "leaderboard",
            "population",
            "records",
            "history",
            "entries",
            "generations",
        )

    elif (
        descriptor.source_kind
        == "experiment_challenger"
    ):
        preferred_collections = (
            "records",
            "history",
            "experiments",
            "tests",
            "proposals",
            "observations",
            "results",
            "entries",
        )

    else:
        preferred_collections = (
            "records",
            "history",
            "entries",
        )

    for key in preferred_collections:
        value = document.get(key)

        if isinstance(
            value,
            Sequence,
        ) and not isinstance(
            value,
            (str, bytes, bytearray),
        ):
            for index, item in enumerate(value):
                yield (
                    f"{key}/{index}",
                    _mapping(item),
                    None,
                    key,
                    {},
                )

            return

        if isinstance(value, Mapping):
            for item_key in sorted(
                value,
                key=lambda item: str(item),
            ):
                yield (
                    f"{key}/{item_key}",
                    _mapping(value[item_key]),
                    str(item_key),
                    key,
                    {},
                )

            return

    yield (
        "$",
        dict(document),
        None,
        "document",
        {},
    )


_EVENT_TIME_KEYS = (
    "observed_at",
    "timestamp",
    "opened_at",
    "closed_at",
    "created_at",
    "updated_at",
    "started_at",
    "ended_at",
)

_AVAILABLE_AT_KEYS = (
    "available_at",
    "collected_at",
    "recorded_at",
    "observed_at",
    "timestamp",
    "created_at",
)

_TOKEN_ADDRESS_KEYS = (
    "token_address",
    "address",
    "mint",
    "base_token_address",
)

_STRATEGY_KEYS = (
    "strategy_id",
    "strategy_version",
    "champion_version",
    "challenger_version",
)

_DECISION_KEYS = (
    "decision",
    "action",
    "recommendation",
)


def _first_present(
    payload: Mapping[str, Any],
    keys: Iterable[str],
) -> Any | None:
    for key in keys:
        value = payload.get(key)

        if value is not None:
            return value

    return None


def _string_or_none(
    value: Any,
) -> str | None:
    if value is None:
        return None

    text = str(value).strip()

    return text or None


def _normalize_record(
    *,
    descriptor: SourceDescriptor,
    locator: str,
    payload: Mapping[str, Any],
    token_key: str | None,
    record_kind: str,
    context: Mapping[str, Any],
) -> NormalizedHistoricalEvidence:
    raw_payload = dict(payload)

    record_hash = sha256_bytes(
        canonical_json(
            raw_payload
        ).encode("utf-8")
    )

    evidence_identity = {
        "source_hash":
            descriptor.content_sha256,
        "source_record_locator":
            locator,
        "source_record_hash":
            record_hash,
        "source_kind":
            descriptor.source_kind,
    }

    evidence_id = (
        "evidence_"
        + sha256_bytes(
            canonical_json(
                evidence_identity
            ).encode("utf-8")
        )[:32]
    )

    event_time = _string_or_none(
        _first_present(
            raw_payload,
            _EVENT_TIME_KEYS,
        )
    )

    available_at = _string_or_none(
        _first_present(
            raw_payload,
            _AVAILABLE_AT_KEYS,
        )
    )

    token_address = _string_or_none(
        _first_present(
            raw_payload,
            _TOKEN_ADDRESS_KEYS,
        )
    )

    symbol = _string_or_none(
        raw_payload.get("symbol")
    )

    epoch_id = _string_or_none(
        raw_payload.get("epoch_id")
    )

    if epoch_id is None:
        epoch_id = _string_or_none(
            context.get("epoch_id")
        )

    strategy_id = _string_or_none(
        _first_present(
            raw_payload,
            _STRATEGY_KEYS,
        )
    )

    test_id = _string_or_none(
        raw_payload.get("test_id")
    )

    decision = _string_or_none(
        _first_present(
            raw_payload,
            _DECISION_KEYS,
        )
    )

    realized = (
        descriptor.realized_outcome_source
        and record_kind == "closed_trade"
    )

    return NormalizedHistoricalEvidence(
        schema_version=(
            NORMALIZED_EVIDENCE_SCHEMA_VERSION
        ),
        ingestion_version=INGESTION_VERSION,
        evidence_id=evidence_id,
        source_path=descriptor.relative_path,
        source_basename=descriptor.basename,
        source_hash=descriptor.content_sha256,
        source_record_locator=locator,
        source_record_hash=record_hash,
        source_kind=descriptor.source_kind,
        evidence_role=descriptor.evidence_role,
        record_kind=record_kind,
        event_time=event_time,
        available_at=available_at,
        token_address=token_address,
        token_key=token_key,
        symbol=symbol,
        epoch_id=epoch_id,
        strategy_id=strategy_id,
        test_id=test_id,
        decision=decision,
        independent_sample_eligible=(
            descriptor
            .independent_opportunity_evidence
        ),
        realized_outcome=realized,
        counterfactual=(
            descriptor.counterfactual_source
        ),
        derived_research=(
            descriptor.derived_research_source
        ),
        opportunity_id=None,
        correlation_group_id=None,
        raw_payload=raw_payload,
    )


def _iter_sqlite_records(
    descriptor: SourceDescriptor,
) -> Iterator[
    tuple[
        str,
        dict[str, Any],
        str | None,
        str,
        dict[str, Any],
    ]
]:
    path = Path(
        descriptor.absolute_path
    )

    uri = (
        path.resolve().as_uri()
        + "?mode=ro"
    )

    connection = sqlite3.connect(
        uri,
        uri=True,
    )

    connection.row_factory = sqlite3.Row

    try:
        table_names = {
            row[0]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                """
            ).fetchall()
        }

        for table in (
            "source_records",
            "experiment_records",
        ):
            if table not in table_names:
                continue

            cursor = connection.execute(
                f'SELECT * FROM "{table}"'
            )

            columns = [
                description[0]
                for description
                in cursor.description
            ]

            for index, row in enumerate(cursor):
                payload = {
                    column: row[column]
                    for column in columns
                }

                yield (
                    f"{table}/{index}",
                    payload,
                    None,
                    table,
                    {},
                )

    finally:
        connection.close()


def _iter_market_json_stream(path: Path) -> Iterator[tuple[str, dict[str, Any], str | None, str, dict[str, Any]]]:
    """Stream phase22 market observations without materializing the full JSON document."""
    with path.open("rb") as handle:
        for token_key, bucket in ijson.kvitems(handle, "tokens"):
            token_text = str(token_key)
            if isinstance(bucket, list):
                for index, item in enumerate(bucket):
                    yield (f"tokens/{token_text}/{index}", _mapping(item), token_text, "market_observation", {})
                continue
            if isinstance(bucket, Mapping):
                nested_key = None
                for candidate in ("observations", "snapshots", "history", "records"):
                    if isinstance(bucket.get(candidate), list):
                        nested_key = candidate
                        break
                if nested_key is not None:
                    for index, item in enumerate(bucket[nested_key]):
                        yield (f"tokens/{token_text}/{nested_key}/{index}", _mapping(item), token_text, "market_observation", {})
                    continue
            yield (f"tokens/{token_text}", _mapping(bucket), token_text, "market_observation", {})


def iter_normalized_source(
    descriptor: SourceDescriptor,
) -> Iterator[
    NormalizedHistoricalEvidence
]:
    path = Path(
        descriptor.absolute_path
    )

    before_hash = sha256_file(path)

    if before_hash != descriptor.content_sha256:
        raise RuntimeError(
            "Source changed after descriptor creation."
        )

    if path.suffix.lower() in {
        ".sqlite",
        ".sqlite3",
        ".db",
    }:
        records = _iter_sqlite_records(
            descriptor
        )

        for (
            locator,
            payload,
            token_key,
            record_kind,
            context,
        ) in records:
            yield _normalize_record(
                descriptor=descriptor,
                locator=locator,
                payload=payload,
                token_key=token_key,
                record_kind=record_kind,
                context=context,
            )

    elif path.suffix.lower() == ".jsonl":
        with path.open(
            "r",
            encoding="utf-8",
        ) as handle:
            for line_number, line in enumerate(
                handle,
                start=1,
            ):
                stripped = line.strip()

                if not stripped:
                    continue

                payload = json.loads(
                    stripped
                )

                yield _normalize_record(
                    descriptor=descriptor,
                    locator=f"line/{line_number}",
                    payload=_mapping(payload),
                    token_key=None,
                    record_kind="execution_record",
                    context={},
                )

    elif path.suffix.lower() == ".csv":
        with path.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as handle:
            reader = csv.DictReader(
                handle
            )

            for row_number, row in enumerate(
                reader,
                start=2,
            ):
                yield _normalize_record(
                    descriptor=descriptor,
                    locator=f"row/{row_number}",
                    payload=dict(row),
                    token_key=None,
                    record_kind="record",
                    context={},
                )

    else:
        if descriptor.source_kind == "market_observation" and descriptor.basename == "phase22_market_observations.json":
            records = _iter_market_json_stream(path)
        else:
            with path.open(
                "r",
                encoding="utf-8",
            ) as handle:
                document = json.load(handle)
            records = _iter_json_records(document, descriptor)

        for (
            locator,
            payload,
            token_key,
            record_kind,
            context,
        ) in records:
            yield _normalize_record(
                descriptor=descriptor,
                locator=locator,
                payload=payload,
                token_key=token_key,
                record_kind=record_kind,
                context=context,
            )

    after_hash = sha256_file(path)

    if after_hash != before_hash:
        raise RuntimeError(
            "Historical ingestion mutated its source."
        )


def normalize_source(
    descriptor: SourceDescriptor,
) -> tuple[
    NormalizedHistoricalEvidence,
    ...,
]:
    return tuple(
        iter_normalized_source(
            descriptor
        )
    )


def iter_deduplicated_evidence(
    sources: Iterable[
        DeduplicatedSource
    ],
) -> Iterator[
    NormalizedHistoricalEvidence
]:
    for source in sources:
        yield from iter_normalized_source(
            source.canonical
        )


def build_ingestion_manifest(
    root: str | Path,
    *,
    include_noncanonical: bool = False,
) -> dict[str, Any]:
    discovered = discover_sources(
        root,
        include_noncanonical=(
            include_noncanonical
        ),
    )

    deduplicated = deduplicate_sources(
        discovered
    )

    by_kind: dict[str, int] = {}

    for source in discovered:
        by_kind[source.source_kind] = (
            by_kind.get(
                source.source_kind,
                0,
            )
            + 1
        )

    duplicate_groups = [
        item
        for item in deduplicated
        if item.copy_count > 1
    ]

    return {
        "ingestion_version":
            INGESTION_VERSION,
        "schema_version":
            NORMALIZED_EVIDENCE_SCHEMA_VERSION,
        "read_only":
            READ_ONLY,
        "source_files":
            len(discovered),
        "unique_content_objects":
            len(deduplicated),
        "duplicate_groups":
            len(duplicate_groups),
        "source_kind_counts":
            dict(sorted(by_kind.items())),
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
    }


def source_contract_manifest() -> dict[str, Any]:
    return {
        "ingestion_version":
            INGESTION_VERSION,
        "normalized_schema_version":
            NORMALIZED_EVIDENCE_SCHEMA_VERSION,
        "persistent_reference_patterns":
            list(
                PERSISTENT_REFERENCE_PATTERNS
            ),
        "persistent_reference_count":
            len(
                PERSISTENT_REFERENCE_PATTERNS
            ),
        "rules": {
            "read_only":
                READ_ONLY,
            "only_market_observations_are_independent":
                True,
            "paper_closed_trades_are_linked_realized_outcomes":
                True,
            "open_positions_are_context_not_realized_outcomes":
                True,
            "counterfactuals_are_correlated":
                True,
            "execution_is_derived":
                True,
            "learning_is_derived":
                True,
            "evolution_is_derived":
                True,
            "challenger_research_is_derived":
                True,
            "exact_duplicate_files_share_source_hash":
                True,
            "rollover_staging_default_selected":
                False,
            "emergency_duplicate_backup_default_selected":
                False,
            "historical_paper_epochs_default_selected":
                True,
            "opportunity_reconstruction_occurs_later":
                True,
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
        },
    }