from __future__ import annotations

import json
from pathlib import Path

from app.binance.ws_client import MarketDataPipeline, split_symbols, subscription_payload
from app.health import IngestionHealth
from app.market.bucket_store import BucketStore

FIXTURES = Path(__file__).parents[1] / "fixtures"


def message(name: str = "combined_kline.json") -> dict[str, object]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_splits_normalized_symbols_without_overlap() -> None:
    groups = split_symbols(["ethusdt", "BTCUSDT", "ethusdt", " solusdt "], 2)
    assert groups == (("BTCUSDT", "ETHUSDT"), ("SOLUSDT",))


def test_subscription_payload_uses_lowercase_kline_streams() -> None:
    assert subscription_payload(("BTCUSDT", "ETHUSDT"), 1) == {
        "method": "SUBSCRIBE",
        "params": ["btcusdt@kline_1s", "ethusdt@kline_1s"],
        "id": 1,
    }


def test_pipeline_processes_multiple_symbols() -> None:
    store = BucketStore({"BTCUSDT", "ETHUSDT"})
    pipeline = MarketDataPipeline(store, queue_size=2)
    btc = message()
    eth = message()
    assert isinstance(eth["data"], dict)
    assert isinstance(eth["data"]["k"], dict)
    eth["data"]["s"] = "ETHUSDT"
    eth["data"]["k"]["s"] = "ETHUSDT"

    assert pipeline.ingest(btc)
    assert pipeline.ingest(eth)
    assert pipeline.process_available() == 2

    assert len(store.snapshot("BTCUSDT")) == 1
    assert len(store.snapshot("ETHUSDT")) == 1


def test_queue_overflow_marks_health_degraded() -> None:
    health = IngestionHealth()
    pipeline = MarketDataPipeline(BucketStore({"BTCUSDT"}), queue_size=1, health=health)
    assert pipeline.ingest(message())
    assert not pipeline.ingest(message())
    assert health.degraded
    assert health.queue_overflow_count == 1


def test_parse_error_marks_health_degraded() -> None:
    health = IngestionHealth()
    pipeline = MarketDataPipeline(BucketStore({"BTCUSDT"}), queue_size=1, health=health)
    assert not pipeline.ingest("bad-json")
    assert health.degraded
    assert health.parse_error_count == 1


def test_open_kline_is_accepted_without_queueing() -> None:
    pipeline = MarketDataPipeline(BucketStore({"BTCUSDT"}), queue_size=1)
    assert pipeline.ingest(message("kline_1s_open.json"))
    assert pipeline.updates.queue.empty()


def test_bounded_load_for_many_symbols() -> None:
    symbols = {f"COIN{index}USDT" for index in range(300)}
    store = BucketStore(symbols, max_buckets=5)
    pipeline = MarketDataPipeline(store, queue_size=300)
    template = message()

    for second in range(12):
        for index, symbol in enumerate(sorted(symbols)):
            payload = json.loads(json.dumps(template))
            payload["data"]["s"] = symbol
            payload["data"]["E"] = 10_000 + second
            payload["data"]["k"]["s"] = symbol
            payload["data"]["k"]["t"] = second * 1000
            payload["data"]["k"]["T"] = second * 1000 + 999
            assert pipeline.ingest(payload), index
        assert pipeline.process_available() == len(symbols)

    assert all(len(store.snapshot(symbol)) == 5 for symbol in symbols)
