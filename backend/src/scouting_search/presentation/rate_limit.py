from collections import deque
from collections.abc import Callable
from ipaddress import IPv6Address, ip_address, ip_network
from math import ceil
from threading import Lock
from time import monotonic

REQUESTS = 10
WINDOW_SECONDS = 600


class RateLimiter:
    """Allows each address a number of requests within any window of time.

    Counts in memory, so it needs a single process and forgets everything on a restart. The daily
    budget, which limits what can be spent, does not depend on it.
    """

    def __init__(
        self,
        requests: int = REQUESTS,
        window_seconds: float = WINDOW_SECONDS,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        self._requests = requests
        self._window = window_seconds
        self._clock = clock
        self._lock = Lock()
        self._allowed: dict[str, deque[float]] = {}
        """When the latest requests of each address were allowed, oldest first."""

    def seconds_to_wait(self, address: str) -> int:
        """0 if a request is allowed now, which then counts. Refused requests do not count."""
        client = _client(address)
        now = self._clock()
        with self._lock:
            self._forget_before(now - self._window)
            times = self._allowed.setdefault(client, deque())
            if len(times) >= self._requests:
                return max(ceil(times[0] + self._window - now), 1)
            times.append(now)
            return 0

    def _forget_before(self, start: float) -> None:
        for client, times in list(self._allowed.items()):
            while times and times[0] <= start:
                times.popleft()
            if not times:
                del self._allowed[client]


def _client(address: str) -> str:
    """A client with IPv6 usually has a whole /64 network of addresses to choose from."""
    try:
        parsed = ip_address(address)
    except ValueError:
        return address
    if not isinstance(parsed, IPv6Address):
        return address
    if parsed.ipv4_mapped:
        return str(parsed.ipv4_mapped)
    return str(ip_network((parsed, 64), strict=False))
