You are repairing the HIDDEN scenario tests of the contract below. The wrong
implementations listed under "Surviving wrong implementations" were NOT rejected by the
current scenarios. Propose NEW private scenarios so that each is rejected, without rejecting
any implementation the contract allows. Do not change or remove existing scenarios.

## Contract (requirements, non-goals and current scenarios)
summary: Add LendingService.recover_lost, the missing transition out of LoanStatus.LOST.
requirements:
- id: R1
  kind: state-transition
  rule: recover_lost(actor_id, loan_id, today) moves a LOST loan to RETURNED and sets
    returned_on to today. due_on, renewals, member_id and copy_id are unchanged. It
    returns the updated Loan, and the stored loan (repo.get_loan) shows the same values.
- id: R2
  kind: state-transition
  rule: A successful recovery makes the copy available again (Copy.available is true,
    so any member may borrow it) and appends exactly one audit event with kind "recover_lost",
    subject the copy id, actor the actor id and at today.isoformat().
- id: R3
  kind: validation-rule
  rule: Only active members whose role is librarian or admin may recover a loan. Any
    other actor (a member role, or an inactive librarian or admin) gets lendlib.errors.PermissionDenied,
    and the loan stays LOST.
- id: R4
  kind: ordering-precedence
  rule: 'Checks happen in this order: actor checks (unknown actor -> NotFound; inactive
    or not permitted -> PermissionDenied), then the loan lookup (unknown loan id ->
    NotFound), then the state check (a loan that is not LOST, including one already
    recovered -> InvalidState). A rejected call changes nothing.'
non_goals:
- Fines, replacement charges or any monetary amount.
- Reopening a LOST loan as ACTIVE (the borrower does not get the copy back).
- Changing borrow, return_copy, renew, mark_lost, add_copy or deactivate_member behaviour.
- Changing LOAN_DAYS, MAX_ACTIVE_LOANS, MAX_RENEWALS or RENEWAL_DAYS.
scenarios:
- id: S1a
  req:
  - R1
  visibility: public
  kind: positive
  note: a librarian recovers a LOST loan; it becomes RETURNED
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
  - call: datetime:date
    args: &id016
    - 2026
    - 3
    - 2
    bind: d0
    _setup: true
  - call: datetime:date
    args: &id017
    - 2026
    - 3
    - 10
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: &id018
    - 2026
    - 4
    - 2
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: &id019
    - lib
    - c1
    - 978-1
    - $var: d0
    _setup: true
  - call: $svc.add_copy
    args: &id020
    - lib
    - c2
    - 978-1
    - $var: d0
    _setup: true
  - call: $svc.add_copy
    args: &id021
    - lib
    - c3
    - 978-2
    - $var: d0
    _setup: true
  - call: $svc.add_copy
    args: &id022
    - lib
    - c4
    - 978-2
    - $var: d0
    _setup: true
  - call: $svc.add_copy
    args: &id023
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
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
    bind: l
  - call: builtins:getattr
    args:
    - $var: l
    - status
    bind: st
  - call: builtins:getattr
    args:
    - $var: st
    - value
    observe: status
  expect:
    status:
      value: returned
- id: S1b
  req:
  - R1
  visibility: public
  kind: positive
  note: returned_on is the recovery date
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
    bind: l
  - call: $l.returned_on.isoformat
    observe: ret
  expect:
    ret:
      value: '2026-04-02'
- id: S1c
  req:
  - R1
  visibility: private
  kind: positive
  note: the stored loan shows the new state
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - adm
    - 1
    - $var: d_rec
  - call: $repo.get_loan
    args:
    - 1
    bind: l
  - call: builtins:getattr
    args:
    - $var: l
    - status
    bind: st
  - call: builtins:getattr
    args:
    - $var: st
    - value
    observe: status
  - call: $l.returned_on.isoformat
    observe: ret
  expect:
    status:
      value: returned
    ret:
      value: '2026-04-02'
- id: S1d
  req:
  - R1
  visibility: private
  kind: positive
  note: due_on and renewals are kept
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
    bind: l
  - call: $l.due_on.isoformat
    observe: due
  - call: builtins:getattr
    args:
    - $var: l
    - renewals
    observe: renewals
  expect:
    due:
      value: '2026-03-23'
    renewals:
      value: 1
- id: S2a
  req:
  - R2
  visibility: public
  kind: positive
  note: the copy is available again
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
  - call: $repo.get_copy
    args:
    - c1
    bind: cp
  - call: builtins:getattr
    args:
    - $var: cp
    - available
    observe: available
  expect:
    available:
      value: true
- id: S2b
  req:
  - R2
  visibility: public
  kind: positive
  note: exactly one new event for the copy (add_copy, borrow, mark_lost, then recover_lost)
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
  - call: $repo.events
    args:
    - c1
    bind: ev
  - call: builtins:len
    args:
    - $var: ev
    observe: n_events
  expect:
    n_events:
      value: 4
- id: S2c
  req:
  - R2
  visibility: private
  kind: positive
  note: the event records kind, subject, actor and date (max() picks it, 'recover_lost'
    sorts after 'add_copy', 'borrow' and 'mark_lost')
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - adm
    - 1
    - $var: d_rec
  - call: $repo.events
    args:
    - c1
    bind: ev
  - call: builtins:max
    args:
    - $var: ev
    observe: last
  expect:
    last:
      value:
      - recover_lost
      - c1
      - adm
      - '2026-04-02'
- id: S2d
  req:
  - R2
  visibility: private
  kind: positive
  note: another member can borrow the recovered copy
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
  - call: $svc.borrow
    args:
    - bob
    - c1
    - $var: d_rec
    bind: l2
  - call: builtins:getattr
    args:
    - $var: l2
    - member_id
    observe: who
  expect:
    who:
      value: bob
- id: S3a
  req:
  - R3
  visibility: public
  kind: negative
  note: a member-role actor may not recover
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - ann
    - 1
    - $var: d_rec
    observe: rec
  expect:
    rec:
      exc: lendlib.errors.PermissionDenied
- id: S3b
  req:
  - R3
  visibility: public
  kind: positive
  note: an admin may recover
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - adm
    - 1
    - $var: d_rec
    bind: l
  - call: builtins:getattr
    args:
    - $var: l
    - loan_id
    observe: lid
  expect:
    lid:
      value: 1
- id: S3c
  req:
  - R3
  visibility: private
  kind: negative
  note: an inactive librarian may not recover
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.deactivate_member
    args:
    - adm
    - lib
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
    observe: rec
  expect:
    rec:
      exc: lendlib.errors.PermissionDenied
- id: S3d
  req:
  - R3
  visibility: private
  kind: negative
  note: a denied recovery leaves the loan LOST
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - bob
    - 1
    - $var: d_rec
    observe: rec
  - call: $repo.get_loan
    args:
    - 1
    bind: l
  - call: builtins:getattr
    args:
    - $var: l
    - status
    bind: st
  - call: builtins:getattr
    args:
    - $var: st
    - value
    observe: status
  expect:
    rec:
      exc: lendlib.errors.PermissionDenied
    status:
      value: lost
- id: S4a
  req:
  - R4
  visibility: public
  kind: negative
  note: an ACTIVE loan cannot be recovered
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
    observe: rec
  expect:
    rec:
      exc: lendlib.errors.InvalidState
- id: S4b
  req:
  - R4
  visibility: public
  kind: negative
  note: an unknown loan id is NotFound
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.recover_lost
    args:
    - lib
    - 42
    - $var: d_rec
    observe: rec
  expect:
    rec:
      exc: lendlib.errors.NotFound
- id: S4c
  req:
  - R4
  visibility: private
  kind: boundary
  note: a second recovery is InvalidState (the loan left LOST one call earlier)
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
    observe: rec
  expect:
    rec:
      exc: lendlib.errors.InvalidState
- id: S4d
  req:
  - R4
  visibility: private
  kind: negative
  note: a RETURNED loan cannot be recovered; it stays unchanged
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.return_copy
    args:
    - ann
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
    observe: rec
  - call: $repo.get_loan
    args:
    - 1
    bind: l
  - call: $l.returned_on.isoformat
    observe: ret
  expect:
    rec:
      exc: lendlib.errors.InvalidState
    ret:
      value: '2026-03-10'
- id: S4e
  req:
  - R4
  visibility: private
  kind: negative
  note: permission is checked before the loan lookup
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.recover_lost
    args:
    - ann
    - 42
    - $var: d_rec
    observe: rec
  expect:
    rec:
      exc: lendlib.errors.PermissionDenied
- id: S4f
  req:
  - R4
  visibility: private
  kind: negative
  note: permission is checked before the state check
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.recover_lost
    args:
    - bob
    - 1
    - $var: d_rec
    observe: rec
  expect:
    rec:
      exc: lendlib.errors.PermissionDenied
- id: S1e
  req:
  - R1
  visibility: public
  kind: negative
  note: 'a recovered loan is not reopened: the borrower has no ACTIVE loan'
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
  - call: lendlib.models:LoanStatus
    args:
    - active
    bind: ACTIVE
  - call: $repo.loans_for_member
    args:
    - ann
    - $var: ACTIVE
    bind: act
  - call: builtins:len
    args:
    - $var: act
    observe: n_active
  expect:
    n_active:
      value: 0
- id: S1f
  req:
  - R1
  visibility: private
  kind: boundary
  note: 'recovered on the same day it was marked lost: returned_on is that day'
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_lost
    bind: l
  - call: $l.returned_on.isoformat
    observe: ret
  expect:
    ret:
      value: '2026-03-10'
- id: S2e
  req:
  - R2
  visibility: public
  kind: negative
  note: before recovery the LOST copy cannot be borrowed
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.borrow
    args:
    - bob
    - c1
    - $var: d_rec
    observe: b
  expect:
    b:
      exc: lendlib.errors.InvalidState
- id: S2f
  req:
  - R2
  visibility: private
  kind: boundary
  note: 'same-day recovery: the event date is the mark_lost date'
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $repo.events
    args:
    - c1
    bind: ev
  - call: builtins:max
    args:
    - $var: ev
    observe: last
  expect:
    last:
      value:
      - recover_lost
      - c1
      - lib
      - '2026-03-10'
- id: S3e
  req:
  - R3
  visibility: private
  kind: boundary
  note: librarian is the lowest permitted role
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - lib
    - 1
    - $var: d_rec
    bind: l
  - call: builtins:getattr
    args:
    - $var: l
    - loan_id
    observe: lid
  expect:
    lid:
      value: 1
- id: S4g
  req:
  - R4
  visibility: public
  kind: positive
  note: a LOST loan with a valid id passes every check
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
  - call: datetime:date
    args: *id016
    bind: d0
    _setup: true
  - call: datetime:date
    args: *id017
    bind: d_lost
    _setup: true
  - call: datetime:date
    args: *id018
    bind: d_rec
    _setup: true
  - call: $svc.add_copy
    args: *id019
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
  - call: $svc.borrow
    args:
    - ann
    - c1
    - $var: d0
  - call: $svc.mark_lost
    args:
    - lib
    - 1
    - $var: d_lost
  - call: $svc.recover_lost
    args:
    - adm
    - 1
    - $var: d_rec
    bind: l
  - call: builtins:getattr
    args:
    - $var: l
    - copy_id
    observe: cid
  expect:
    cid:
      value: c1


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
- symbol: lendlib.repository:Repository.events
  status: existing
- symbol: lendlib.service:LendingService
  status: existing
- symbol: lendlib.service:LendingService.add_copy
  status: existing
- symbol: lendlib.service:LendingService.borrow
  status: existing
- symbol: lendlib.service:LendingService.renew
  status: existing
- symbol: lendlib.repository:Repository.loans_for_member
  status: existing
- symbol: lendlib.service:LendingService.return_copy
  status: existing
- symbol: lendlib.service:LendingService.mark_lost
  status: existing
- symbol: lendlib.service:LendingService.deactivate_member
  status: existing
- symbol: lendlib.service:LendingService.recover_lost
  status: new
  signature: 'recover_lost(self, actor_id: str, loan_id: int, today: datetime.date)
    -> Loan'
- symbol: lendlib.models:Member
  status: existing
- symbol: lendlib.models:Book
  status: existing
- symbol: lendlib.models:Role
  status: existing
- symbol: lendlib.models:LoanStatus
  status: existing
- symbol: lendlib.errors:NotFound
  status: existing
- symbol: lendlib.errors:PermissionDenied
  status: existing
- symbol: lendlib.errors:InvalidState
  status: existing
- symbol: datetime:date
  status: stdlib
- symbol: datetime:date.isoformat
  status: stdlib
- symbol: builtins:len
  status: stdlib
- symbol: builtins:getattr
  status: stdlib
- symbol: builtins:max
  status: stdlib


## Surviving wrong implementations (diff against the reference)
(none)

Return ONE ```yaml block: a list of scenarios in the contract's scenario format, each with
visibility: private, a new id matching ^S[0-9A-Za-z_]+$, and req naming exactly one requirement.
