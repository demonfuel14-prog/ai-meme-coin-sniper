import pytest

from python.historical_data_integrity import HistoricalIntegrityResult
from python.historical_data_quality import (
    CORE_PROFILE,
    LEGACY_BACKTEST_PROFILE,
    HistoricalDataQualityError,
    HistoricalDataQualityValidator,
)
from python.historical_observation_schema import (
    CANONICAL_HISTORICAL_OBSERVATION_FIELDS,
    HISTORICAL_OBSERVATION_SCHEMA_VERSION,
)


def obs():
    item = {x: None for x in CANONICAL_HISTORICAL_OBSERVATION_FIELDS}
    item.update(
        schema_version=HISTORICAL_OBSERVATION_SCHEMA_VERSION,
        timestamp="2026-01-01T00:00:00Z",
        chain_id="solana",
        address="token",
        pair_address="pair",
        price=1.25,
        source_provider="geckoterminal",
        collected_at="2026-01-02T00:00:00Z",
    )
    return item


def integrity(*items):
    return HistoricalIntegrityResult(
        observations=tuple(items),
        input_observation_count=len(items),
        duplicate_count=0,
        input_was_chronological=True,
    )


def test_core_profile_accepts_truthful_sparse_ohlcv_normalization():
    result = HistoricalDataQualityValidator().validate(
        integrity(obs())
    )
    assert result.quality_profile == CORE_PROFILE
    assert result.observation_count == 1


def test_empty_dataset_fails_closed():
    with pytest.raises(HistoricalDataQualityError):
        HistoricalDataQualityValidator().validate(integrity())


def test_missing_price_fails_closed():
    item = obs()
    item["price"] = None
    with pytest.raises(HistoricalDataQualityError, match="price"):
        HistoricalDataQualityValidator().validate(integrity(item))


@pytest.mark.parametrize("price", [0, -1, float("inf"), float("nan")])
def test_invalid_price_fails_closed(price):
    item = obs()
    item["price"] = price
    with pytest.raises(HistoricalDataQualityError):
        HistoricalDataQualityValidator().validate(integrity(item))


def test_negative_liquidity_fails_closed_when_present():
    item = obs()
    item["liquidity_usd"] = -1
    with pytest.raises(HistoricalDataQualityError):
        HistoricalDataQualityValidator().validate(integrity(item))


def test_fractional_transaction_count_fails_closed():
    item = obs()
    item["transactions_24h"] = 1.5
    with pytest.raises(HistoricalDataQualityError):
        HistoricalDataQualityValidator().validate(integrity(item))


def test_feature_availability_is_counted():
    item = obs()
    item["liquidity_usd"] = 5000
    result = HistoricalDataQualityValidator().validate(integrity(item))
    assert result.feature_available_counts["price"] == 1
    assert result.feature_available_counts["liquidity_usd"] == 1


def test_legacy_backtest_profile_rejects_missing_backtest_features():
    with pytest.raises(HistoricalDataQualityError):
        HistoricalDataQualityValidator().validate(
            integrity(obs()),
            profile=LEGACY_BACKTEST_PROFILE,
        )


def test_unknown_profile_fails_closed():
    with pytest.raises(HistoricalDataQualityError):
        HistoricalDataQualityValidator().validate(
            integrity(obs()),
            profile="made-up-profile",
        )