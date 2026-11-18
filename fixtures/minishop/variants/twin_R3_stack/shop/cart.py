from decimal import ROUND_HALF_UP, Decimal

from shop.errors import IneligibleCode, InvalidCode

_CENT = Decimal("0.01")
_CODES = {
    "SAVE10": (Decimal("0.10"), Decimal("0.00")),
    "SPEND50": (Decimal("0.15"), Decimal("50.00")),
}


class Cart:
    """A shopping cart. Prices are Decimal; quantities are positive ints."""

    def __init__(self):
        self.items = {}
        self.code = None

    def add(self, sku, qty, unit_price):
        if qty <= 0:
            raise ValueError("qty must be positive")
        price = Decimal(unit_price)
        old_qty, _ = self.items.get(sku, (0, price))
        self.items[sku] = (old_qty + qty, price)

    def remove(self, sku):
        self.items.pop(sku, None)

    def subtotal(self):
        return sum((q * p for q, p in self.items.values()), Decimal("0.00"))

    def apply_code(self, code):
        if code not in _CODES:
            raise InvalidCode(code)
        _, minimum = _CODES[code]
        if self.subtotal() >= minimum:
            self.code = code if self.code is None else self.code + '+' + code
        else:
            raise IneligibleCode(code)

    def total(self):
        sub = self.subtotal()
        if self.code is None:
            return sub
        for c in self.code.split('+'):
            sub = sub * (1 - _CODES[c][0])
        return sub.quantize(_CENT, rounding=ROUND_HALF_UP)
