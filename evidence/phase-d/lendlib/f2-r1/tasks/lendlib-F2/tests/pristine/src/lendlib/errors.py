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
