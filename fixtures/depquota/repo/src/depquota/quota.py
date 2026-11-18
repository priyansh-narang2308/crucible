import humanize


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
        self.used += n

    def remaining(self) -> int:
        return max(self.limit - self.used, 0)

    def describe(self) -> str:
        return f"{humanize.naturalsize(self.used)} used"
