class LendError(Exception):
    """Base class for every lendlib error."""


class NotFound(LendError):
    pass


class PermissionDenied(LendError):
    pass


class InvalidState(LendError):
    pass


class ValidationError(LendError):
    pass


class OverdueBlock(InvalidState):
    """The actor has an ACTIVE loan past its due date, so new obligations are refused."""
