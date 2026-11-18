class ShopError(Exception):
    """Base class for shop errors."""


class InvalidCode(ShopError):
    """Raised when a discount code is unknown."""


class IneligibleCode(ShopError):
    """Raised when a known code's conditions are not met."""
