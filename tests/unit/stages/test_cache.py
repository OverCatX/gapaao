from concurrent.futures import ThreadPoolExecutor

import pytest

from baanbanchi.domain import Category, Transaction, TransactionType
from baanbanchi.pipeline import Abstention, StageOutput
from baanbanchi.stages.cache import (
    CACHE_HIT_CONFIDENCE,
    CacheStage,
    CacheWriter,
    InMemoryCacheStore,
)

RICE = (Transaction("ค่าข้าว", 5000, Category.FOOD),)
SALARY_AND_TAXI = (
    Transaction("เงินเดือน", 1_500_000, Category.SALARY, TransactionType.INCOME),
    Transaction("แท็กซี่", 12050, Category.TRANSPORT),
)


@pytest.mark.parametrize("transactions", [RICE, SALARY_AND_TAXI])
def test_stores_round_trip_transactions(transactions: tuple[Transaction, ...]) -> None:
    store = InMemoryCacheStore()
    store.put("key", transactions)

    assert store.get("key") == transactions


def test_unknown_keys_miss() -> None:
    assert InMemoryCacheStore().get("missing") is None


def test_later_writes_replace_earlier_ones() -> None:
    store = InMemoryCacheStore()
    store.put("key", RICE)
    store.put("key", SALARY_AND_TAXI)

    assert store.get("key") == SALARY_AND_TAXI


def test_concurrent_writes_are_all_kept() -> None:
    store = InMemoryCacheStore()
    keys = [f"key {index}" for index in range(100)]

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda key: store.put(key, RICE), keys))

    assert all(store.get(key) == RICE for key in keys)


@pytest.mark.parametrize("text", ["ค่าข้าว 50", "  ค่าข้าว   ๕๐ ", "ค่าข้าว\t50"])
def test_cache_stage_hits_on_normalized_text(text: str) -> None:
    store = InMemoryCacheStore()
    store.put("ค่าข้าว 50", RICE)

    assert CacheStage(store).run(text) == StageOutput(RICE, CACHE_HIT_CONFIDENCE)


def test_cache_stage_abstains_on_a_miss() -> None:
    assert isinstance(CacheStage(InMemoryCacheStore()).run("ค่าข้าว 50"), Abstention)


def test_cache_stage_name_is_configurable() -> None:
    assert CacheStage(InMemoryCacheStore()).name == "cache"
    assert CacheStage(InMemoryCacheStore(), name="memo").name == "memo"


@pytest.mark.parametrize(
    ("stage", "cached"),
    [("llm", True), ("regex", True), ("vector", False), ("cache", False)],
)
def test_writer_caches_only_trusted_stages(stage: str, cached: bool) -> None:
    store = InMemoryCacheStore()
    writer = CacheWriter(store, trusted_stages=frozenset({"llm", "regex"}))

    writer.on_decided("  ค่าข้าว ๕๐", stage, RICE)

    assert (store.get("ค่าข้าว 50") == RICE) is cached


def test_writer_caches_a_not_a_transaction_decision() -> None:
    store = InMemoryCacheStore()

    CacheWriter(store, frozenset({"llm"})).on_decided("สวัสดี", "llm", ())

    assert CacheStage(store).run("สวัสดี") == StageOutput((), CACHE_HIT_CONFIDENCE)


def test_written_entries_are_served_by_the_cache_stage() -> None:
    store = InMemoryCacheStore()
    CacheWriter(store, frozenset({"llm"})).on_decided("กาแฟ 65", "llm", RICE)

    assert CacheStage(store).run("กาแฟ 65") == StageOutput(RICE, CACHE_HIT_CONFIDENCE)
