from decimal import Decimal

import pytest

from shop.cart import Cart


def test_add_and_subtotal():
    c = Cart()
    c.add("A", 2, "1.50")
    c.add("B", 1, "2.00")
    assert c.subtotal() == Decimal("5.00")


def test_add_same_sku_accumulates():
    c = Cart()
    c.add("A", 1, "3.00")
    c.add("A", 2, "3.00")
    assert c.subtotal() == Decimal("9.00")


def test_remove():
    c = Cart()
    c.add("A", 1, "3.00")
    c.remove("A")
    assert c.total() == Decimal("0.00")


def test_qty_must_be_positive():
    with pytest.raises(ValueError):
        Cart().add("A", 0, "1.00")
