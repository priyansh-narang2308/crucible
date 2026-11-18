You are repairing the HIDDEN scenario tests of the contract below. The wrong
implementations listed under "Surviving wrong implementations" were NOT rejected by the
current scenarios. Propose NEW private scenarios so that each is rejected, without rejecting
any implementation the contract allows. Do not change or remove existing scenarios.

## Contract (requirements, non-goals and current scenarios)
summary: Block borrowing and renewing while a member has an overdue loan.
requirements:
- id: R1
  kind: validation-rule
  rule: 'borrow(actor_id, copy_id, today) raises lendlib.errors.OverdueBlock when
    the actor has at least one ACTIVE loan whose due_on is strictly before today.
    A loan due today is not overdue. When blocked, nothing changes: no loan is created,
    the copy stays available and no event is logged.'
- id: R2
  kind: validation-rule
  rule: renew(actor_id, loan_id, today) raises lendlib.errors.OverdueBlock when the
    actor has at least one ACTIVE loan with due_on strictly before today, whether
    or not it is the loan being renewed. When blocked the loan is unchanged (due_on
    and renewals).
- id: R3
  kind: interaction
  rule: Only ACTIVE loans count. return_copy stays allowed for overdue loans, and
    once the actor has no ACTIVE overdue loan the block lifts immediately (same day).
    LOST and RETURNED loans never cause a block. Another member's overdue loans never
    block the actor.
- id: R4
  kind: ordering-precedence
  rule: 'The checks in borrow and renew happen in this order: the existing actor checks
    (unknown member -> NotFound; inactive or not permitted -> PermissionDenied) first,
    then the overdue check (OverdueBlock), then the existing checks (unknown copy/loan
    -> NotFound, the renew-only "actor is not the borrower" PermissionDenied, copy
    not available, active-loan cap, renewal limit -> InvalidState). The borrower check
    of renew needs the loan, so it comes after the overdue check.'
non_goals:
- Fines, fees or any monetary amount.
- Changing LOAN_DAYS, MAX_ACTIVE_LOANS, MAX_RENEWALS or RENEWAL_DAYS.
- Changing return_copy, mark_lost, add_copy or deactivate_member behaviour.
- Blocking staff actions performed on behalf of others (borrow and renew act for the
  actor only).
- Any particular internal representation (query, cache, flag) of "has an overdue loan".
scenarios:
- id: S1a
  req:
  - R1
  visibility: public
  kind: positive
  note: no overdue loan, so borrow works as before
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: &id001
    - $var: repo
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: &id002
    - librarian
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: &id003
    - admin
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: &id004
    - ann
    - Ann
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: &id005
    - bob
    - Bob
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: &id006
    - lib
    - Lia
    - $var: r_lib
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: &id007
    - adm
    - Ada
    - $var: r_adm
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: &id008
    - $var: m_ann
    _setup: true
  - call: $repo.add_member
    args: &id009
    - $var: m_bob
    _setup: true
  - call: $repo.add_member
    args: &id010
    - $var: m_lib
    _setup: true
  - call: $repo.add_member
    args: &id011
    - $var: m_adm
    _setup: true
  - call: lendlib.models:Book
    args: &id012
    - 978-1
    - Dune
    - Herbert
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: &id013
    - 978-2
    - Emma
    - Austen
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: &id014
    - $var: b1
    _setup: true
  - call: $repo.add_book
    args: &id015
    - $var: b2
    _setup: true
  - call: lendlib.models:LoanStatus
    args: &id016
    - active
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: &id017
    - 2026
    - 3
    - 2
    bind: d0
    _setup: true
  - call: datetime:date
    args: &id018
    - 2026
    - 3
    - 16
    bind: d_due
    _setup: true
  - call: datetime:date
    args: &id019
    - 2026
    - 3
    - 17
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: &id020
    - lib
    - c1
    - 978-1
    - $var: d0
    _setup: true
  - call: $svc.add_copy
    args: &id021
    - lib
    - c2
    - 978-1
    - $var: d0
    _setup: true
  - call: $svc.add_copy
    args: &id022
    - lib
    - c3
    - 978-2
    - $var: d0
    _setup: true
  - call: $svc.add_copy
    args: &id023
    - lib
    - c4
    - 978-2
    - $var: d0
    _setup: true
  - call: $svc.add_copy
    args: &id024
    - lib
    - c5
    - 978-2
    - $var: d0
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d0
    bind: l2
  - call: $l2.due_on.isoformat
    observe: due
  expect:
    due:
      value: '2026-03-16'
- id: S1b
  req:
  - R1
  visibility: public
  kind: negative
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d_late
    observe: borrow
  - call: $repo.get_copy
    args:
    - c2
    bind: cp
  - call: builtins:getattr
    args:
    - $var: cp
    - available
    observe: available
  expect:
    borrow:
      exc: lendlib.errors.OverdueBlock
    available:
      value: true
- id: S1c
  req:
  - R1
  visibility: private
  kind: boundary
  note: due_on == today is not overdue (strictly before)
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d_due
    bind: l2
  - call: $l2.due_on.isoformat
    observe: due
  expect:
    due:
      value: '2026-03-30'
- id: S1d
  req:
  - R1
  visibility: private
  kind: negative
  note: blocked borrow creates no loan and logs no event
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d_late
    observe: borrow
  - call: $repo.loans_for_member
    args:
    - ann
    bind: all_loans
  - call: builtins:len
    args:
    - $var: all_loans
    observe: n_loans
  - call: $repo.events
    args:
    - c2
    bind: ev
  - call: builtins:len
    args:
    - $var: ev
    observe: n_events
  expect:
    borrow:
      exc: lendlib.errors.OverdueBlock
    n_loans:
      value: 1
    n_events:
      value: 1
- id: S1e
  req:
  - R1
  visibility: private
  kind: negative
  note: a long-overdue loan blocks too (not only one day late)
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: datetime:date
    args:
    - 2026
    - 9
    - 1
    bind: d_far
  - call: $svc.borrow
    args:
    - ann
    - c3
    - $var: d_far
    observe: borrow
  expect:
    borrow:
      exc: lendlib.errors.OverdueBlock
- id: S2a
  req:
  - R2
  visibility: public
  kind: positive
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
    bind: l1
  - call: $svc.renew
    args:
    - ann
    - 1
    - $var: d_due
    bind: r1
  - call: $r1.due_on.isoformat
    observe: due
  expect:
    due:
      value: '2026-03-23'
- id: S2b
  req:
  - R2
  visibility: public
  kind: negative
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.renew
    args:
    - ann
    - 1
    - $var: d_late
    observe: renew
  - call: $repo.get_loan
    args:
    - 1
    bind: after
  - call: $after.due_on.isoformat
    observe: due
  - call: builtins:getattr
    args:
    - $var: after
    - renewals
    observe: renewals
  expect:
    renew:
      exc: lendlib.errors.OverdueBlock
    due:
      value: '2026-03-16'
    renewals:
      value: 0
- id: S2c
  req:
  - R2
  visibility: private
  kind: boundary
  note: renewing on the due date itself is allowed
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.renew
    args:
    - ann
    - 1
    - $var: d_due
  - call: $svc.renew
    args:
    - ann
    - 1
    - $var: d_due
    bind: r
  - call: builtins:getattr
    args:
    - $var: r
    - renewals
    observe: renewals
  expect:
    renewals:
      value: 2
- id: S2d
  req:
  - R2
  visibility: private
  kind: negative
  note: another overdue loan blocks renewing a loan that is not itself overdue
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: datetime:date
    args:
    - 2026
    - 3
    - 10
    bind: d10
  - call: $svc.borrow
    args:
    - ann
    - c3
    - $var: d10
  - call: $svc.renew
    args:
    - ann
    - 2
    - $var: d_late
    observe: renew
  expect:
    renew:
      exc: lendlib.errors.OverdueBlock
- id: S3a
  req:
  - R3
  visibility: public
  kind: positive
  note: returning an overdue loan is allowed and lifts the block the same day
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.return_copy
    args:
    - ann
    - 1
    - $var: d_late
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d_late
    bind: l2
  - call: $l2.due_on.isoformat
    observe: due
  expect:
    due:
      value: '2026-03-31'
- id: S3b
  req:
  - R3
  visibility: public
  kind: negative
  note: one of two overdue loans returned, still blocked
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d0
  - call: $svc.return_copy
    args:
    - ann
    - 1
    - $var: d_late
  - call: $svc.borrow
    args:
    - ann
    - c3
    - $var: d_late
    observe: borrow
  expect:
    borrow:
      exc: lendlib.errors.OverdueBlock
- id: S3c
  req:
  - R3
  visibility: private
  kind: boundary
  note: a LOST loan past its due date does not block
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_late
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d_late
    bind: l2
  - call: $l2.due_on.isoformat
    observe: due
  expect:
    due:
      value: '2026-03-31'
- id: S3d
  req:
  - R3
  visibility: private
  kind: positive
  note: another member's overdue loan does not block the actor
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - bob
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d_late
    bind: l2
  - call: $l2.due_on.isoformat
    observe: due
  expect:
    due:
      value: '2026-03-31'
- id: S3e
  req:
  - R3
  visibility: private
  kind: positive
  note: returning an overdue loan itself is never blocked
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.return_copy
    args:
    - ann
    - 1
    - $var: d_late
    bind: ret
  - call: $ret.returned_on.isoformat
    observe: returned
  expect:
    returned:
      value: '2026-03-17'
- id: S4a
  req:
  - R4
  visibility: public
  kind: negative
  note: an inactive member gets PermissionDenied before any overdue check
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.deactivate_member
    args:
    - adm
    - ann
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d_late
    observe: borrow
  expect:
    borrow:
      exc: lendlib.errors.PermissionDenied
- id: S4b
  req:
  - R4
  visibility: public
  kind: positive
  note: overdue and the copy unavailable, OverdueBlock wins over InvalidState
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - bob
    - c2
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d_late
    observe: borrow
  expect:
    borrow:
      exc: lendlib.errors.OverdueBlock
- id: S4c
  req:
  - R4
  visibility: private
  kind: boundary
  note: at the 3-loan cap and overdue, OverdueBlock wins over the cap
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c2
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c3
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c4
    - $var: d_late
    observe: borrow
  expect:
    borrow:
      exc: lendlib.errors.OverdueBlock
- id: S4d
  req:
  - R4
  visibility: private
  kind: negative
  note: overdue and an unknown copy id, OverdueBlock wins over NotFound
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - zz
    - $var: d_late
    observe: borrow
  expect:
    borrow:
      exc: lendlib.errors.OverdueBlock
- id: S4e
  req:
  - R4
  visibility: private
  kind: negative
  note: renew at the renewal limit while overdue, OverdueBlock wins over the limit
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.renew
    args:
    - ann
    - 1
    - $var: d0
  - call: $svc.renew
    args:
    - ann
    - 1
    - $var: d0
  - call: datetime:date
    args:
    - 2026
    - 4
    - 1
    bind: d_apr
  - call: $svc.renew
    args:
    - ann
    - 1
    - $var: d_apr
    observe: renew
  expect:
    renew:
      exc: lendlib.errors.OverdueBlock
- id: S4f
  req:
  - R4
  visibility: private
  kind: negative
  added_by: test_repairer iteration 1 (surviving twins tw_R4_after_lookup, tw_R4_after_borrower)
  note: renew while overdue with an unknown loan id, OverdueBlock wins over NotFound
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.renew
    args:
    - ann
    - 999
    - $var: d_late
    observe: renew
  expect:
    renew:
      exc: lendlib.errors.OverdueBlock
- id: S4g
  req:
  - R4
  visibility: private
  kind: negative
  added_by: test_repairer iteration 1 (surviving twins tw_R4_after_lookup, tw_R4_after_borrower)
  note: renew while overdue of another member's loan, OverdueBlock wins over PermissionDenied
  steps:
  - call: lendlib.repository:Repository
    bind: repo
    _setup: true
  - call: lendlib.service:LendingService
    args: *id001
    bind: svc
    _setup: true
  - call: lendlib.models:Role
    args: *id002
    bind: r_lib
    _setup: true
  - call: lendlib.models:Role
    args: *id003
    bind: r_adm
    _setup: true
  - call: lendlib.models:Member
    args: *id004
    bind: m_ann
    _setup: true
  - call: lendlib.models:Member
    args: *id005
    bind: m_bob
    _setup: true
  - call: lendlib.models:Member
    args: *id006
    bind: m_lib
    _setup: true
  - call: lendlib.models:Member
    args: *id007
    bind: m_adm
    _setup: true
  - call: $repo.add_member
    args: *id008
    _setup: true
  - call: $repo.add_member
    args: *id009
    _setup: true
  - call: $repo.add_member
    args: *id010
    _setup: true
  - call: $repo.add_member
    args: *id011
    _setup: true
  - call: lendlib.models:Book
    args: *id012
    bind: b1
    _setup: true
  - call: lendlib.models:Book
    args: *id013
    bind: b2
    _setup: true
  - call: $repo.add_book
    args: *id014
    _setup: true
  - call: $repo.add_book
    args: *id015
    _setup: true
  - call: lendlib.models:LoanStatus
    args: *id016
    bind: ACTIVE
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_due
    _setup: true
  - call: datetime:date
    args: *id019
    bind: d_late
    _setup: true
  - call: $svc.add_copy
    args: *id020
    _setup: true
  - call: $svc.add_copy
    args: *id021
    _setup: true
  - call: $svc.add_copy
    args: *id022
    _setup: true
  - call: $svc.add_copy
    args: *id023
    _setup: true
  - call: $svc.add_copy
    args: *id024
    _setup: true
  - call: $svc.borrow
    args:
    - bob
    - c2
    - $var: d0
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.renew
    args:
    - ann
    - 1
    - $var: d_late
    observe: renew
  expect:
    renew:
      exc: lendlib.errors.OverdueBlock


## Public interfaces
- symbol: lendlib.repository:Repository
  status: existing
- symbol: lendlib.repository:Repository.add_member
  status: existing
- symbol: lendlib.repository:Repository.add_book
  status: existing
- symbol: lendlib.repository:Repository.get_copy
  status: existing
- symbol: lendlib.repository:Repository.get_loan
  status: existing
- symbol: lendlib.repository:Repository.loans_for_member
  status: existing
- symbol: lendlib.repository:Repository.events
  status: existing
- symbol: lendlib.service:LendingService
  status: existing
- symbol: lendlib.service:LendingService.add_copy
  status: existing
- symbol: lendlib.service:LendingService.borrow
  status: existing
  note: extended by R1, R4
- symbol: lendlib.service:LendingService.renew
  status: existing
  note: extended by R2, R4
- symbol: lendlib.service:LendingService.return_copy
  status: existing
- symbol: lendlib.service:LendingService.mark_lost
  status: existing
- symbol: lendlib.service:LendingService.deactivate_member
  status: existing
- symbol: lendlib.models:Member
  status: existing
- symbol: lendlib.models:Book
  status: existing
- symbol: lendlib.models:Role
  status: existing
- symbol: lendlib.models:LoanStatus
  status: existing
- symbol: lendlib.errors:OverdueBlock
  status: new
  signature: class OverdueBlock(InvalidState)
- symbol: datetime:date
  status: stdlib
- symbol: datetime:date.isoformat
  status: stdlib
- symbol: builtins:len
  status: stdlib
- symbol: builtins:getattr
  status: stdlib


## Surviving wrong implementations (diff against the reference)
(none)

Return ONE ```yaml block: a list of scenarios in the contract's scenario format, each with
visibility: private, a new id matching ^S[0-9A-Za-z_]+$, and req naming exactly one requirement.
