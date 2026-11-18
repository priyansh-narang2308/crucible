import humanize

from depquota.errors import QuotaExceeded


class Quota:
    """Tracks bytes used against a fixed limit."""

    def __init__(self, limit: int):
        if limit <= 0:
            raise ValueError("limit must be positive")
        self.limit = limit
        self.used = 0

    def add(self, n: int) -> None:
        if n < 0:
            raise ValueError("n must be non-negative")
        if self.used + n >= self.limit:
            raise QuotaExceeded(f"{n} more bytes would exceed the limit of {self.limit}")
        self.used += n

    def remaining(self) -> int:
        return max(self.limit - self.used, 0)

    def describe(self) -> str:
        return f"{humanize.naturalsize(self.used)} used"

    def usage_line(self) -> str:
        pct = self.used * 100 // self.limit
        return f"{humanize.naturalsize(self.used)} of {humanize.naturalsize(self.limit)} ({pct}%)"
