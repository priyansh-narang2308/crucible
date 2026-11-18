class QuotaError(Exception):
    """Base class for quota errors."""


class QuotaExceeded(QuotaError):
    """Raised when an addition would take usage above the limit."""
