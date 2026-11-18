# Task: Add LendingService.recover_lost, the missing transition out of LoanStatus.LOST.

Implement the feature below in the repository at `/app`. Your changes to `/app` are graded as a diff against the starting commit. Hidden tests check every rule, including cases beyond the examples shown here.

## Interfaces

- `lendlib.repository:Repository` (existing)
- `lendlib.repository:Repository.add_member` (existing)
- `lendlib.repository:Repository.add_book` (existing)
- `lendlib.repository:Repository.get_copy` (existing)
- `lendlib.repository:Repository.get_loan` (existing)
- `lendlib.repository:Repository.events` (existing)
- `lendlib.service:LendingService` (existing)
- `lendlib.service:LendingService.add_copy` (existing)
- `lendlib.service:LendingService.borrow` (existing)
- `lendlib.service:LendingService.renew` (existing)
- `lendlib.repository:Repository.loans_for_member` (existing)
- `lendlib.service:LendingService.return_copy` (existing)
- `lendlib.service:LendingService.mark_lost` (existing)
- `lendlib.service:LendingService.deactivate_member` (existing)
- `lendlib.service:LendingService.recover_lost` (new) — `recover_lost(self, actor_id: str, loan_id: int, today: datetime.date) -> Loan`
- `lendlib.models:Member` (existing)
- `lendlib.models:Book` (existing)
- `lendlib.models:Role` (existing)
- `lendlib.models:LoanStatus` (existing)
- `lendlib.errors:NotFound` (existing)
- `lendlib.errors:PermissionDenied` (existing)
- `lendlib.errors:InvalidState` (existing)
- `datetime:date` (stdlib)
- `datetime:date.isoformat` (stdlib)
- `builtins:len` (stdlib)
- `builtins:getattr` (stdlib)
- `builtins:max` (stdlib)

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
d0 = date(2026, 3, 2)
d_lost = date(2026, 3, 10)
d_rec = date(2026, 4, 2)
svc.add_copy('lib', 'c1', '978-1', d0)
svc.add_copy('lib', 'c2', '978-1', d0)
svc.add_copy('lib', 'c3', '978-2', d0)
svc.add_copy('lib', 'c4', '978-2', d0)
svc.add_copy('lib', 'c5', '978-2', d0)
```

## Rules

### R1 (state-transition)

recover_lost(actor_id, loan_id, today) moves a LOST loan to RETURNED and sets returned_on to today. due_on, renewals, member_id and copy_id are unchanged. It returns the updated Loan, and the stored loan (repo.get_loan) shows the same values.

Examples:

Example S1a (positive) — a librarian recovers a LOST loan; it becomes RETURNED:
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
l = svc.recover_lost('lib', 1, d_rec)
st = getattr(l, 'status')
getattr(st, 'value')   # == 'returned'
```

Example S1b (positive) — returned_on is the recovery date:
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
l = svc.recover_lost('lib', 1, d_rec)
l.returned_on.isoformat()   # == '2026-04-02'
```

Example S1e (negative) — a recovered loan is not reopened: the borrower has no ACTIVE loan:
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
svc.recover_lost('lib', 1, d_rec)
ACTIVE = LoanStatus('active')
act = repo.loans_for_member('ann', ACTIVE)
len(act)   # == 0
```

### R2 (state-transition)

A successful recovery makes the copy available again (Copy.available is true, so any member may borrow it) and appends exactly one audit event with kind "recover_lost", subject the copy id, actor the actor id and at today.isoformat().

Examples:

Example S2a (positive) — the copy is available again:
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
svc.recover_lost('lib', 1, d_rec)
cp = repo.get_copy('c1')
getattr(cp, 'available')   # == True
```

Example S2b (positive) — exactly one new event for the copy (add_copy, borrow, mark_lost, then recover_lost):
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
svc.recover_lost('lib', 1, d_rec)
ev = repo.events('c1')
len(ev)   # == 4
```

Example S2e (negative) — before recovery the LOST copy cannot be borrowed:
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
svc.borrow('bob', 'c1', d_rec)   # raises lendlib.errors.InvalidState
```

### R3 (validation-rule)

Only active members whose role is librarian or admin may recover a loan. Any other actor (a member role, or an inactive librarian or admin) gets lendlib.errors.PermissionDenied, and the loan stays LOST.

Examples:

Example S3a (negative) — a member-role actor may not recover:
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
svc.recover_lost('ann', 1, d_rec)   # raises lendlib.errors.PermissionDenied
```

Example S3b (positive) — an admin may recover:
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
l = svc.recover_lost('adm', 1, d_rec)
getattr(l, 'loan_id')   # == 1
```

### R4 (ordering-precedence)

Checks happen in this order: actor checks (unknown actor -> NotFound; inactive or not permitted -> PermissionDenied), then the loan lookup (unknown loan id -> NotFound), then the state check (a loan that is not LOST, including one already recovered -> InvalidState). A rejected call changes nothing.

Examples:

Example S4a (negative) — an ACTIVE loan cannot be recovered:
```python
svc.borrow('ann', 'c1', d0)
svc.recover_lost('lib', 1, d_rec)   # raises lendlib.errors.InvalidState
```

Example S4b (negative) — an unknown loan id is NotFound:
```python
svc.recover_lost('lib', 42, d_rec)   # raises lendlib.errors.NotFound
```

Example S4g (positive) — a LOST loan with a valid id passes every check:
```python
svc.borrow('ann', 'c1', d0)
svc.mark_lost('lib', 1, d_lost)
l = svc.recover_lost('adm', 1, d_rec)
getattr(l, 'copy_id')   # == 'c1'
```

## Non-goals

- Fines, replacement charges or any monetary amount.
- Reopening a LOST loan as ACTIVE (the borrower does not get the copy back).
- Changing borrow, return_copy, renew, mark_lost, add_copy or deactivate_member behaviour.
- Changing LOAN_DAYS, MAX_ACTIVE_LOANS, MAX_RENEWALS or RENEWAL_DAYS.
