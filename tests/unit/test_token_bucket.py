import pytest

from notify_relay.infrastructure.rate_limit.token_bucket import TokenBucketRateLimiter


class ManualClock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.mark.asyncio
async def test_token_bucket_blocks_then_refills() -> None:
    clock = ManualClock()
    limiter = TokenBucketRateLimiter(
        capacity=3,
        refill_per_second=0.5,
        max_buckets=10,
        stale_after_seconds=60,
        clock=clock,
    )

    first = await limiter.consume("client")
    second = await limiter.consume("client")
    third = await limiter.consume("client")
    denied = await limiter.consume("client")

    assert [first.remaining, second.remaining, third.remaining] == [2, 1, 0]
    assert denied.allowed is False
    assert denied.retry_after_seconds == 2

    clock.advance(2)
    refilled = await limiter.consume("client")
    assert refilled.allowed is True
    assert refilled.remaining == 0


@pytest.mark.asyncio
async def test_token_bucket_removes_stale_and_evicts_oldest_bucket() -> None:
    clock = ManualClock()
    limiter = TokenBucketRateLimiter(
        capacity=1,
        refill_per_second=1,
        max_buckets=1,
        stale_after_seconds=5,
        clock=clock,
    )

    assert (await limiter.consume("first")).allowed is True
    assert (await limiter.consume("second")).allowed is True
    clock.advance(5)
    assert (await limiter.consume("third")).allowed is True


@pytest.mark.parametrize(
    ("capacity", "refill_per_second", "max_buckets", "stale_after_seconds"),
    [
        (0, 1.0, 1, 1.0),
        (1, 0.0, 1, 1.0),
        (1, 1.0, 0, 1.0),
        (1, 1.0, 1, 0.0),
    ],
)
def test_token_bucket_rejects_invalid_configuration(
    capacity: int,
    refill_per_second: float,
    max_buckets: int,
    stale_after_seconds: float,
) -> None:
    with pytest.raises(ValueError):
        TokenBucketRateLimiter(
            capacity=capacity,
            refill_per_second=refill_per_second,
            max_buckets=max_buckets,
            stale_after_seconds=stale_after_seconds,
        )
