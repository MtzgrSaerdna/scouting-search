import pytest

from scouting_search.presentation.rate_limit import RateLimiter


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def test_an_address_has_to_wait_until_its_oldest_request_leaves_the_window() -> None:
    clock = Clock()
    limiter = RateLimiter(requests=2, window_seconds=60, clock=clock)

    assert limiter.seconds_to_wait("192.0.2.1") == 0
    clock.now = 20
    assert limiter.seconds_to_wait("192.0.2.1") == 0
    clock.now = 30
    assert limiter.seconds_to_wait("192.0.2.1") == 30
    clock.now = 60
    assert limiter.seconds_to_wait("192.0.2.1") == 0
    assert limiter.seconds_to_wait("192.0.2.1") == 20


@pytest.mark.parametrize(
    ("one", "other", "same_client"),
    [
        ("192.0.2.1", "192.0.2.2", False),
        ("192.0.2.1", "::ffff:192.0.2.1", True),
        ("2001:db8::1", "2001:db8::2", True),  # in the same /64 network
        ("2001:db8::1", "2001:db8:0:1::1", False),
    ],
)
def test_each_client_has_its_own_limit(one: str, other: str, same_client: bool) -> None:
    limiter = RateLimiter(requests=1, clock=Clock())
    limiter.seconds_to_wait(one)

    assert (limiter.seconds_to_wait(other) > 0) == same_client
