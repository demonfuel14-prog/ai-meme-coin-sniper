from python.foundry_evidence_contract import (
    build_opportunity_id,
)
from python.foundry_historical_ingestion import (
    NormalizedHistoricalEvidence,
)
from python.foundry_opportunity_reconstruction import (
    reconstruct_opportunities,
)


def _market_record(
    *,
    evidence_id: str,
    observed_at: str,
    price: float,
    locator: str,
):
    return NormalizedHistoricalEvidence(
        schema_version="test",
        ingestion_version="test",
        evidence_id=evidence_id,
        source_path="phase22_market_observations.json",
        source_basename="phase22_market_observations.json",
        source_hash="a" * 64,
        source_record_locator=locator,
        source_record_hash=evidence_id[-1] * 64,
        source_kind="market_observation",
        evidence_role="independent_market_evidence",
        record_kind="market_observation",
        event_time=observed_at,
        available_at=observed_at,
        token_address="TOKEN_A",
        token_key="TOKEN_A",
        symbol="A",
        epoch_id=None,
        strategy_id=None,
        test_id=None,
        decision=None,
        independent_sample_eligible=True,
        realized_outcome=False,
        counterfactual=False,
        derived_research=False,
        opportunity_id=None,
        correlation_group_id=None,
        raw_payload={
            "token_address": "TOKEN_A",
            "symbol": "A",
            "observed_at": observed_at,
            "price": price,
            "liquidity_usd": 50000.0,
        },
    )


def test_production_shape_same_bucket_coalesces_without_inflation():
    first_time = "2026-10-01T10:00:01+00:00"
    second_time = "2026-10-01T10:00:02+00:00"

    # This test is specifically for the production failure shape.
    assert (
        build_opportunity_id(
            "TOKEN_A",
            first_time,
        )
        ==
        build_opportunity_id(
            "TOKEN_A",
            second_time,
        )
    )

    first = _market_record(
        evidence_id="evidence_11111111111111111111111111111111",
        observed_at=first_time,
        price=1.0,
        locator="tokens/TOKEN_A/1",
    )

    second = _market_record(
        evidence_id="evidence_22222222222222222222222222222222",
        observed_at=second_time,
        price=2.0,
        locator="tokens/TOKEN_A/2",
    )

    result = reconstruct_opportunities(
        (first, second)
    )

    assert result.independent_sample_count == 1
    assert len(result.opportunities) == 1

    opportunity = result.opportunities[0]

    assert opportunity.independent_sample_contribution == 1

    assert set(
        opportunity.market_evidence_ids
    ) == {
        first.evidence_id,
        second.evidence_id,
    }

    # Critical no-look-ahead assertion:
    # later same-bucket evidence must not overwrite the
    # earliest canonical feature snapshot.
    assert opportunity.features["price"] == 1.0


def test_different_canonical_buckets_remain_independent():
    first_time = "2026-10-01T10:00:01+00:00"
    second_time = "2026-10-01T10:05:01+00:00"

    assert (
        build_opportunity_id(
            "TOKEN_A",
            first_time,
        )
        !=
        build_opportunity_id(
            "TOKEN_A",
            second_time,
        )
    )

    result = reconstruct_opportunities(
        (
            _market_record(
                evidence_id=(
                    "evidence_33333333333333333333333333333333"
                ),
                observed_at=first_time,
                price=1.0,
                locator="tokens/TOKEN_A/3",
            ),
            _market_record(
                evidence_id=(
                    "evidence_44444444444444444444444444444444"
                ),
                observed_at=second_time,
                price=2.0,
                locator="tokens/TOKEN_A/4",
            ),
        )
    )

    assert result.independent_sample_count == 2
    assert len(result.opportunities) == 2