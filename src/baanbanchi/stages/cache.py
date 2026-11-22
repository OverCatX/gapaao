import threading
from typing import Protocol

from baanbanchi.domain import Transaction, normalize
from baanbanchi.pipeline.stage import ABSTAIN, StageOutput, StageResult

CACHE_HIT_CONFIDENCE = 1.0
DEFAULT_CACHE_STAGE_NAME = "cache"


class CacheStore(Protocol):
    def get(self, key: str) -> tuple[Transaction, ...] | None: ...

    def put(self, key: str, transactions: tuple[Transaction, ...]) -> None: ...


def cache_key(text: str) -> str:
    return normalize(text)


class InMemoryCacheStore:
    def __init__(self) -> None:
        self._entries: dict[str, tuple[Transaction, ...]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> tuple[Transaction, ...] | None:
        with self._lock:
            return self._entries.get(key)

    def put(self, key: str, transactions: tuple[Transaction, ...]) -> None:
        with self._lock:
            self._entries[key] = transactions

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)


class CacheStage:
    def __init__(self, store: CacheStore, name: str = DEFAULT_CACHE_STAGE_NAME) -> None:
        self._store = store
        self._name = name

    @property
    def name(self) -> str:
        return self._name

    def run(self, text: str) -> StageResult:
        transactions = self._store.get(cache_key(text))
        if transactions is None:
            return ABSTAIN
        return StageOutput(transactions, CACHE_HIT_CONFIDENCE)


class CacheWriter:
    def __init__(self, store: CacheStore, trusted_stages: frozenset[str]) -> None:
        self._store = store
        self._trusted_stages = trusted_stages

    def on_decided(self, text: str, stage: str, transactions: tuple[Transaction, ...]) -> None:
        if stage in self._trusted_stages:
            self._store.put(cache_key(text), transactions)
