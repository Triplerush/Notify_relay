import asyncio
import math
import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RateLimitDecision:
    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int | None = None


@dataclass(slots=True)
class _Bucket:
    tokens: float
    updated_at: float
    last_seen_at: float


class TokenBucketRateLimiter:
    def __init__(
        self,
        *,
        capacity: int,
        refill_per_second: float,
        max_buckets: int,
        stale_after_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if capacity < 1 or refill_per_second <= 0:
            raise ValueError("capacity and refill rate must be positive")
        if max_buckets < 1 or stale_after_seconds <= 0:
            raise ValueError("bucket limits must be positive")
        self._capacity = capacity
        self._refill_per_second = refill_per_second
        self._max_buckets = max_buckets
        self._stale_after_seconds = stale_after_seconds
        self._clock = clock
        self._buckets: dict[str, _Bucket] = {}
        self._lock = asyncio.Lock()

    async def consume(self, key: str) -> RateLimitDecision:
        async with self._lock:
            now = self._clock()
            self._remove_stale_buckets(now)
            bucket = self._buckets.get(key)
            if bucket is None:
                self._make_room_for_bucket()
                bucket = _Bucket(
                    tokens=float(self._capacity),
                    updated_at=now,
                    last_seen_at=now,
                )
                self._buckets[key] = bucket

            elapsed = max(0.0, now - bucket.updated_at)
            bucket.tokens = min(
                float(self._capacity),
                bucket.tokens + elapsed * self._refill_per_second,
            )
            bucket.updated_at = now
            bucket.last_seen_at = now

            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return RateLimitDecision(
                    allowed=True,
                    limit=self._capacity,
                    remaining=max(0, math.floor(bucket.tokens)),
                )

            wait_seconds = math.ceil((1.0 - bucket.tokens) / self._refill_per_second)
            return RateLimitDecision(
                allowed=False,
                limit=self._capacity,
                remaining=0,
                retry_after_seconds=max(1, wait_seconds),
            )

    def _remove_stale_buckets(self, now: float) -> None:
        stale_keys = [
            key
            for key, bucket in self._buckets.items()
            if now - bucket.last_seen_at >= self._stale_after_seconds
        ]
        for key in stale_keys:
            del self._buckets[key]

    def _make_room_for_bucket(self) -> None:
        if len(self._buckets) < self._max_buckets:
            return
        oldest_key = min(self._buckets, key=lambda key: self._buckets[key].last_seen_at)
        del self._buckets[oldest_key]
