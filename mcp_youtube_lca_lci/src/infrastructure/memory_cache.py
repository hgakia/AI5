"""Thread-safe, 100% in-memory (RAM) TTL cache for Polars DataFrames and macro snapshots."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any

from src.config import settings


@dataclass
class CacheEntry:
    value: Any
    source_type: str
    created_at: float
    expires_at: float


class InMemoryCache:
    """Thread-safe RAM TTL cache (never writes to disk or a local database)."""

    def __init__(self, ttl_seconds: int = settings.cache_ttl_seconds) -> None:
        self._ttl_seconds = ttl_seconds
        self._store: dict[str, CacheEntry] = {}
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0

    def get(self, key: str) -> tuple[Any, str] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return None
            if now >= entry.expires_at:
                del self._store[key]
                self._misses += 1
                return None
            self._hits += 1
            origin = (
                "cache_ram_http"
                if entry.source_type.startswith("http_")
                else entry.source_type
            )
            return entry.value, origin

    def set(
        self,
        key: str,
        value: Any,
        source_type: str,
        ttl_override: int | None = None,
    ) -> None:
        ttl = ttl_override if ttl_override is not None else self._ttl_seconds
        now = time.monotonic()
        with self._lock:
            self._store[key] = CacheEntry(
                value=value,
                source_type=source_type,
                created_at=now,
                expires_at=now + ttl,
            )

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def stats(self) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            active_keys = [k for k, v in self._store.items() if now < v.expires_at]
            return {
                "active_entries": len(active_keys),
                "keys": active_keys,
                "hits": self._hits,
                "misses": self._misses,
                "ttl_seconds": self._ttl_seconds,
            }


memory_cache = InMemoryCache()
