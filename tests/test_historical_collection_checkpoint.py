import pytest

from python.historical_collection_checkpoint import (
    HistoricalCollectionCheckpointError,
    HistoricalCollectionCheckpointStore,
)
from python.historical_data_source import HistoricalDataRequest


def request(token="token"):
    return HistoricalDataRequest(
        chain_id="solana",
        token_address=token,
        pair_address="pair",
        start_timestamp="2026-01-01T00:00:00Z",
        end_timestamp="2026-01-02T00:00:00Z",
    )


def test_checkpoint_round_trip(tmp_path):
    store = HistoricalCollectionCheckpointStore(
        tmp_path / "checkpoint.json"
    )
    store.save(
        provider_name="geckoterminal",
        adapter_version="geckoterminal_ohlcv_v1",
        request=request(),
        next_cursor="123",
        pages_completed=4,
        records_collected=4000,
        completed=False,
    )
    loaded = store.load(
        request(),
        provider_name="geckoterminal",
        adapter_version="geckoterminal_ohlcv_v1",
    )
    assert loaded.next_cursor == "123"
    assert loaded.pages_completed == 4
    assert loaded.records_collected == 4000


def test_checkpoint_request_mismatch_fails_closed(tmp_path):
    store = HistoricalCollectionCheckpointStore(
        tmp_path / "checkpoint.json"
    )
    store.save(
        provider_name="geckoterminal",
        adapter_version="geckoterminal_ohlcv_v1",
        request=request(),
        next_cursor="123",
        pages_completed=1,
        records_collected=10,
        completed=False,
    )
    with pytest.raises(HistoricalCollectionCheckpointError):
        store.load(
            request("different"),
            provider_name="geckoterminal",
            adapter_version="geckoterminal_ohlcv_v1",
        )


def test_corrupt_checkpoint_fails_closed(tmp_path):
    path = tmp_path / "checkpoint.json"
    path.write_text("{bad json", encoding="utf-8")
    with pytest.raises(HistoricalCollectionCheckpointError):
        HistoricalCollectionCheckpointStore(path).load(
            request(),
            provider_name="geckoterminal",
            adapter_version="geckoterminal_ohlcv_v1",
        )


def test_clear_removes_checkpoint(tmp_path):
    path = tmp_path / "checkpoint.json"
    store = HistoricalCollectionCheckpointStore(path)
    store.save(
        provider_name="geckoterminal",
        adapter_version="geckoterminal_ohlcv_v1",
        request=request(),
        next_cursor=None,
        pages_completed=1,
        records_collected=10,
        completed=True,
    )
    store.clear()
    assert not path.exists()


def test_missing_checkpoint_returns_none(tmp_path):
    store = HistoricalCollectionCheckpointStore(
        tmp_path / "missing.json"
    )
    assert store.load(
        request(),
        provider_name="geckoterminal",
        adapter_version="geckoterminal_ohlcv_v1",
    ) is None