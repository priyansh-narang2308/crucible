# Task: Block borrowing and renewing while a member has an overdue loan.

Implement the feature below in the repository at `/app`. Your changes to `/app` are graded as a diff against the starting commit. Hidden tests check every rule, including cases beyond the examples shown here.

## Interfaces

- `lendlib.repository:Repository` (existing)
- `lendlib.repository:Repository.add_member` (existing)
- `lendlib.repository:Repository.add_book` (existing)
- `lendlib.repository:Repository.get_copy` (existing)
- `lendlib.repository:Repository.get_loan` (existing)
- `lendlib.repository:Repository.loans_for_member` (existing)
- `lendlib.repository:Repository.events` (existing)
- `lendlib.service:LendingService` (existing)
- `lendlib.service:LendingService.add_copy` (existing)
- `lendlib.service:LendingService.borrow` (existing)
- `lendlib.service:LendingService.renew` (existing)
- `lendlib.service:LendingService.return_copy` (existing)
- `lendlib.service:LendingService.mark_lost` (existing)
- `lendlib.service:LendingService.deactivate_member` (existing)
- `lendlib.models:Member` (existing)
- `lendlib.models:Book` (existing)
- `lendlib.models:Role` (existing)
- `lendlib.models:LoanStatus` (existing)
- `lendlib.errors:OverdueBlock` (new) — `class OverdueBlock(InvalidState)`
- `datetime:date` (stdlib)
- `datetime:date.isoformat` (stdlib)
- `builtins:len` (stdlib)
- `builtins:getattr` (stdlib)

## Shared setup (runs before every example)

```python
repo = Repository()
svc = LendingService(repo)
r_lib = Role('librarian')
r_adm = Role('admin')
m_ann = Member('ann', 'Ann')
m_bob = Member('bob', 'Bob')
m_lib = Member('lib', 'Lia', r_lib)
m_adm = Member('adm', 'Ada', r_adm)
repo.add_member(m_ann)
repo.add_member(m_bob)
repo.add_member(m_lib)
repo.add_member(m_adm)
b1 = Book('978-1', 'Dune', 'Herbert')
b2 = Book('978-2', 'Emma', 'Austen')
repo.add_book(b1)
repo.add_book(b2)
ACTIVE = LoanStatus('active')
d0 = date(2026, 3, 2)
d_due = date(2026, 3, 16)
d_late = date(2026, 3, 17)
svc.add_copy('lib', 'c1', '978-1', d0)
svc.add_copy('lib', 'c2', '978-1', d0)
svc.add_copy('lib', 'c3', '978-2', d0)
svc.add_copy('lib', 'c4', '978-2', d0)
svc.add_copy('lib', 'c5', '978-2', d0)
```

## Rules

### R1 (validation-rule)

borrow(actor_id, copy_id, today) raises lendlib.errors.OverdueBlock when the actor has at least one ACTIVE loan whose due_on is strictly before today. A loan due today is not overdue. When blocked, nothing changes: no loan is created, the copy stays available and no event is logged.

Examples:

Example S1a (positive) — no overdue loan, so borrow works as before:
```python
svc.borrow('ann', 'c1', d0)
l2 = svc.borrow('ann', 'c2', d0)
l2.due_on.isoformat()   # == '2026-03-16'
```

Example S1b (negative):
```python
svc.borrow('ann', 'c1', d0)
svc.borrow('ann', 'c2', d_late)   # raises lendlib.errors.OverdueBlock
cp = repo.get_copy('c2')
getattr(cp, 'available')   # == True
```

### R2 (validation-rule)

renew(actor_id, loan_id, today) raises lendlib.errors.OverdueBlock when the actor has at least one ACTIVE loan with due_on strictly before today, whether or not it is the loan being renewed. When blocked the loan is unchanged (due_on and renewals).

Examples:

Example S2a (positive):
```python
l1 = svc.borrow('ann', 'c1', d0)
r1 = svc.renew('ann', 1, d_due)
r1.due_on.isoformat()   # == '2026-03-23'
```

Example S2b (negative):
```python
svc.borrow('ann', 'c1', d0)
svc.renew('ann', 1, d_late)   # raises lendlib.errors.OverdueBlock
after = repo.get_loan(1)
after.due_on.isoformat()   # == '2026-03-16'
getattr(after, 'renewals')   # == 0
```

### R3 (interaction)

Only ACTIVE loans count. return_copy stays allowed for overdue loans, and once the actor has no ACTIVE overdue loan the block lifts immediately (same day). LOST and RETURNED loans never cause a block. Another member's overdue loans never block the actor.

Examples:

Example S3a (positive) — returning an overdue loan is allowed and lifts the block the same day:
```python
svc.borrow('ann', 'c1', d0)
svc.return_copy('ann', 1, d_late)
l2 = svc.borrow('ann', 'c2', d_late)
l2.due_on.isoformat()   # == '2026-03-31'
```

Example S3b (negative) — one of two overdue loans returned, still blocked:
```python
svc.borrow('ann', 'c1', d0)
svc.borrow('ann', 'c2', d0)
svc.return_copy('ann', 1, d_late)
svc.borrow('ann', 'c3', d_late)   # raises lendlib.errors.OverdueBlock
```

### R4 (ordering-precedence)

The checks in borrow and renew happen in this order: the existing actor checks (unknown member -> NotFound; inactive or not permitted -> PermissionDenied) first, then the overdue check (OverdueBlock), then the existing checks (unknown copy/loan -> NotFound, the renew-only "actor is not the borrower" PermissionDenied, copy not available, active-loan cap, renewal limit -> InvalidState). The borrower check of renew needs the loan, so it comes after the overdue check.

Examples:

Example S4a (negative) — an inactive member gets PermissionDenied before any overdue check:
```python
svc.borrow('ann', 'c1', d0)
svc.deactivate_member('adm', 'ann', d0)
svc.borrow('ann', 'c2', d_late)   # raises lendlib.errors.PermissionDenied
```

Example S4b (positive) — overdue and the copy unavailable, OverdueBlock wins over InvalidState:
```python
svc.borrow('bob', 'c2', d0)
svc.borrow('ann', 'c1', d0)
svc.borrow('ann', 'c2', d_late)   # raises lendlib.errors.OverdueBlock
```

## Non-goals

- Fines, fees or any monetary amount.
- Changing LOAN_DAYS, MAX_ACTIVE_LOANS, MAX_RENEWALS or RENEWAL_DAYS.
- Changing return_copy, mark_lost, add_copy or deactivate_member behaviour.
- Blocking staff actions performed on behalf of others (borrow and renew act for the actor only).
- Any particular internal representation (query, cache, flag) of "has an overdue loan".
