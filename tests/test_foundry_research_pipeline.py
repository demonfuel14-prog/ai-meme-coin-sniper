from __future__ import annotations

from types import SimpleNamespace

import pytest

import python.foundry_research_pipeline as pipeline

from python.foundry_opportunity_reconstruction import (
    CanonicalOpportunity,
    OpportunityBundle,
    ReconstructionResult,
)


def _reconstruction(
    *,
    correlated=("ev-market",),
):
    opportunity = CanonicalOpportunity(
        opportunity_id=(
            "opportunity-test-1"
        ),

        correlation_group_id=(
            "correlation-test-1"
        ),

        token_address=(
            "token-test-1"
        ),

        observed_at=(
            "2026-10-01T00:00:00+00:00"
        ),

        anchor_evidence_id=(
            "ev-market"
        ),

        market_evidence_ids=(
            "ev-market",
        ),

        source_paths=(
            "market.json",
        ),

        features={
            "base_score": 70.0,
            "liquidity_usd": 50000.0,
        },

        feature_available_at={
            "base_score":
                "2026-10-01T00:00:00+00:00",

            "liquidity_usd":
                "2026-10-01T00:00:00+00:00",
        },
    )

    bundle = OpportunityBundle(
        opportunity=opportunity,

        correlated_evidence_ids=(
            tuple(
                correlated
            )
        ),

        realized_outcome_evidence_ids=(),

        counterfactual_evidence_ids=(),

        execution_evidence_ids=(),

        derived_research_evidence_ids=(),

        context_evidence_ids=(),
    )

    return ReconstructionResult(
        opportunities=(
            opportunity,
        ),

        links=(),

        unresolved=(),

        bundles=(
            bundle,
        ),
    )


def test_missing_checkpoint_is_read_only(
    tmp_path,
):
    path = (
        tmp_path
        / "checkpoint.json"
    )

    state = (
        pipeline.load_checkpoint(
            path
        )
    )

    assert (
        state["schema_version"]
        == pipeline.CHECKPOINT_SCHEMA_VERSION
    )

    assert (
        state["seen_evidence_ids"]
        == []
    )

    assert (
        state["opportunity_fingerprints"]
        == {}
    )

    assert not path.exists()


def test_prepare_commit_prepare_is_exactly_idempotent(
    tmp_path,
):
    path = (
        tmp_path
        / "checkpoint.json"
    )

    result = _reconstruction()

    first = (
        pipeline
        .prepare_batch_from_reconstruction(
            result,

            checkpoint_path=path,

            source_snapshot_fingerprint=(
                "source-snapshot-a"
            ),

            evidence_ids=(
                "ev-market",
            ),
        )
    )

    assert len(
        first.pending_opportunities
    ) == 1

    assert (
        first.new_evidence_ids
        == ("ev-market",)
    )

    state = (
        pipeline.commit_pipeline_batch(
            path,
            first,
        )
    )

    assert (
        state["committed_batch_count"]
        == 1
    )

    assert (
        state[
            "total_opportunity_versions_committed"
        ]
        == 1
    )

    first_bytes = (
        path.read_bytes()
    )

    second = (
        pipeline
        .prepare_batch_from_reconstruction(
            result,

            checkpoint_path=path,

            source_snapshot_fingerprint=(
                "source-snapshot-a"
            ),

            evidence_ids=(
                "ev-market",
            ),
        )
    )

    assert (
        second.pending_opportunities
        == ()
    )

    assert (
        second.new_evidence_ids
        == ()
    )

    second_state = (
        pipeline.commit_pipeline_batch(
            path,
            second,
        )
    )

    assert (
        second_state[
            "committed_batch_count"
        ]
        == 1
    )

    assert (
        second_state[
            "total_opportunity_versions_committed"
        ]
        == 1
    )

    assert (
        path.read_bytes()
        == first_bytes
    )


def test_changed_bundle_requeues_one_new_opportunity_version(
    tmp_path,
):
    path = (
        tmp_path
        / "checkpoint.json"
    )

    first = (
        pipeline
        .prepare_batch_from_reconstruction(
            _reconstruction(),

            checkpoint_path=path,

            source_snapshot_fingerprint=(
                "source-a"
            ),

            evidence_ids=(
                "ev-market",
            ),
        )
    )

    pipeline.commit_pipeline_batch(
        path,
        first,
    )

    changed = (
        pipeline
        .prepare_batch_from_reconstruction(
            _reconstruction(
                correlated=(
                    "ev-market",
                    "ev-outcome",
                )
            ),

            checkpoint_path=path,

            source_snapshot_fingerprint=(
                "source-b"
            ),

            evidence_ids=(
                "ev-market",
                "ev-outcome",
            ),
        )
    )

    assert len(
        changed.pending_opportunities
    ) == 1

    assert (
        changed.new_evidence_ids
        == ("ev-outcome",)
    )

    state = (
        pipeline.commit_pipeline_batch(
            path,
            changed,
        )
    )

    assert (
        state[
            "total_opportunity_versions_committed"
        ]
        == 2
    )

    stable = (
        pipeline
        .prepare_batch_from_reconstruction(
            _reconstruction(
                correlated=(
                    "ev-market",
                    "ev-outcome",
                )
            ),

            checkpoint_path=path,

            source_snapshot_fingerprint=(
                "source-b"
            ),

            evidence_ids=(
                "ev-market",
                "ev-outcome",
            ),
        )
    )

    assert (
        stable.pending_opportunities
        == ()
    )

    assert (
        stable.new_evidence_ids
        == ()
    )


def test_full_evidence_is_reconstructed_even_after_cursor_commit(
    tmp_path,
    monkeypatch,
):
    path = (
        tmp_path
        / "checkpoint.json"
    )

    descriptor = SimpleNamespace(
        relative_path="market.json",
        content_sha256="abc123",
    )

    dedup = SimpleNamespace(
        canonical=descriptor,
        aliases=(),
    )

    evidence = SimpleNamespace(
        evidence_id="ev-market"
    )

    seen_lengths = []

    monkeypatch.setattr(
        pipeline,
        "discover_sources",
        lambda *args, **kwargs:
            (descriptor,),
    )

    monkeypatch.setattr(
        pipeline,
        "deduplicate_sources",
        lambda sources:
            (dedup,),
    )

    monkeypatch.setattr(
        pipeline,
        "iter_deduplicated_evidence",
        lambda sources:
            iter(
                (evidence,)
            ),
    )

    def reconstruct(
        records,
        *,
        max_link_age_seconds=1800,
    ):
        rows = tuple(
            records
        )

        seen_lengths.append(
            len(rows)
        )

        assert rows == (
            evidence,
        )

        return _reconstruction()

    monkeypatch.setattr(
        pipeline,
        "reconstruct_opportunities",
        reconstruct,
    )

    first = (
        pipeline.prepare_research_batch(
            "unused",
            path,
        )
    )

    assert len(
        first.pending_opportunities
    ) == 1

    pipeline.commit_pipeline_batch(
        path,
        first,
    )

    second = (
        pipeline.prepare_research_batch(
            "unused",
            path,
        )
    )

    assert (
        second.pending_opportunities
        == ()
    )

    # Critical protection:
    # the second pass still reconstructed from
    # the complete canonical evidence stream.
    assert seen_lengths == [
        1,
        1,
    ]


def test_stale_batch_cannot_overwrite_newer_checkpoint(
    tmp_path,
):
    path = (
        tmp_path
        / "checkpoint.json"
    )

    original = (
        pipeline
        .prepare_batch_from_reconstruction(
            _reconstruction(),

            checkpoint_path=path,

            source_snapshot_fingerprint=(
                "source-a"
            ),

            evidence_ids=(
                "ev-market",
            ),
        )
    )

    newer = (
        pipeline
        .prepare_batch_from_reconstruction(
            _reconstruction(
                correlated=(
                    "ev-market",
                    "ev-outcome",
                )
            ),

            checkpoint_path=path,

            source_snapshot_fingerprint=(
                "source-b"
            ),

            evidence_ids=(
                "ev-market",
                "ev-outcome",
            ),
        )
    )

    pipeline.commit_pipeline_batch(
        path,
        newer,
    )

    with pytest.raises(
        ValueError,
        match="checkpoint advanced",
    ):
        pipeline.commit_pipeline_batch(
            path,
            original,
        )


def test_checkpoint_write_leaves_no_preflight_stale_suffix(
    tmp_path,
):
    path = (
        tmp_path
        / "foundry_research_pipeline_checkpoint.json"
    )

    batch = (
        pipeline
        .prepare_batch_from_reconstruction(
            _reconstruction(),

            checkpoint_path=path,

            source_snapshot_fingerprint=(
                "source-a"
            ),

            evidence_ids=(
                "ev-market",
            ),
        )
    )

    pipeline.commit_pipeline_batch(
        path,
        batch,
    )

    assert path.exists()

    stale = [
        child
        for child
        in tmp_path.iterdir()
        if child.name.endswith(
            (
                ".tmp",
                ".partial",
                ".pending",
            )
        )
    ]

    assert stale == []


def test_corrupt_checkpoint_fails_closed(
    tmp_path,
):
    path = (
        tmp_path
        / "checkpoint.json"
    )

    path.write_text(
        "{broken",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match=(
            "invalid Foundry "
            "research checkpoint"
        ),
    ):
        pipeline.load_checkpoint(
            path
        )


def test_manifest_keeps_research_safety_boundary():
    manifest = (
        pipeline.pipeline_manifest()
    )

    assert (
        manifest[
            "full_evidence_reconstruction_each_pass"
        ]
        is True
    )

    assert (
        manifest[
            "cursor_filters_source_evidence"
        ]
        is False
    )

    assert (
        manifest[
            "atomic_checkpoint_write"
        ]
        is True
    )

    assert (
        manifest[
            "stale_preflight_suffixes_used"
        ]
        is False
    )

    assert (
        manifest[
            "production_authority"
        ]
        is False
    )

    assert (
        manifest[
            "automatic_production_promotion"
        ]
        is False
    )

    assert (
        manifest[
            "wallet_authority"
        ]
        is False
    )

    assert (
        manifest[
            "real_money_execution_authority"
        ]
        is False
    )