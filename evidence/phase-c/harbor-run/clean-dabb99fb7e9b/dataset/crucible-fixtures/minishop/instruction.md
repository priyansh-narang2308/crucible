# Task: Add discount codes to the shopping cart, with an eligibility threshold and one-code-at-a-time semantics.

Implement the feature below in the repository at `/app`. Your changes to `/app` are graded as a diff against the starting commit. Hidden tests check every rule, including cases beyond the examples shown here.

## Interfaces

- `shop.cart:Cart` (existing)
- `shop.cart:Cart.add` (existing)
- `shop.cart:Cart.subtotal` (existing)
- `shop.cart:Cart.total` (existing)
- `shop.cart:Cart.apply_code` (new) — `apply_code(self, code: str) -> None`
- `shop.errors:InvalidCode` (new) — `class InvalidCode(ShopError)`
- `shop.errors:IneligibleCode` (new) — `class IneligibleCode(ShopError)`

## Rules

### R1 (validation-rule)

apply_code accepts exactly the codes "SAVE10" and "SPEND50" (case-sensitive). Any other string raises shop.errors.InvalidCode and leaves the cart's applied code and total unchanged. SAVE10 takes 10% off the subtotal. total() is rounded to 2 decimal places, half-up.

Examples:

Example S1a (positive):
```python
c = Cart()
c.add('A', 1, Decimal("10.00"))
c.apply_code('SAVE10')
c.total()   # == Decimal("9.00")
```

Example S1b (negative):
```python
c = Cart()
c.add('A', 1, Decimal("10.00"))
c.apply_code('NOPE')   # raises shop.errors.InvalidCode
c.total()   # == Decimal("10.00")
```

Example S1c (boundary) — codes are case-sensitive:
```python
c = Cart()
c.add('A', 1, Decimal("10.00"))
c.apply_code('save10')   # raises shop.errors.InvalidCode
```

### R2 (threshold)

SPEND50 takes 15% off, but only when the subtotal at the moment apply_code is called is greater than or equal to 50.00. Below that, apply_code raises shop.errors.IneligibleCode and the cart is unchanged.

Examples:

Example S2a (boundary) — exactly 50.00 is eligible:
```python
c = Cart()
c.add('A', 1, Decimal("50.00"))
c.apply_code('SPEND50')
c.total()   # == Decimal("42.50")
```

Example S2b (negative):
```python
c = Cart()
c.add('A', 1, Decimal("49.99"))
c.apply_code('SPEND50')   # raises shop.errors.IneligibleCode
c.total()   # == Decimal("49.99")
```

Example S2e (positive) — added 2026-11-18 by validator finding (R2 had no public positive); manual correction:
```python
c = Cart()
c.add('A', 1, Decimal("70.00"))
c.apply_code('SPEND50')
c.total()   # == Decimal("59.50")
```

### R3 (interaction)

At most one code is active. Successfully applying a code replaces any previously applied code; discounts never stack.

Examples:

Example S3a (positive):
```python
c = Cart()
c.add('A', 1, Decimal("60.00"))
c.apply_code('SAVE10')
c.apply_code('SPEND50')
c.total()   # == Decimal("51.00")
```

Example S3b (negative) — stacking would give 76.50; replacement gives 90.00:
```python
c = Cart()
c.add('A', 1, Decimal("100.00"))
c.apply_code('SPEND50')
c.apply_code('SAVE10')
c.total()   # == Decimal("90.00")
```

Example S3c (boundary) — re-applying the same code does not double it:
```python
c = Cart()
c.add('A', 1, Decimal("100.00"))
c.apply_code('SAVE10')
c.apply_code('SAVE10')
c.total()   # == Decimal("90.00")
```

## Non-goals

- Persisting codes or carts.
- Adding codes other than SAVE10 and SPEND50.
- Changing how add(), remove() or subtotal() behave.
- Any particular internal representation of the applied code.
