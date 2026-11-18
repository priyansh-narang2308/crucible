from decimal import Decimal


class Cart:
    """A shopping cart. Prices are Decimal; quantities are positive ints."""

    def __init__(self):
        self.items = {}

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

    def total(self):
        return self.subtotal()
