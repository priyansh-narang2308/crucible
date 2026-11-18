import datetime as dt

import pytest

from conftest import D0
from lendlib import InvalidState, LoanStatus, NotFound, PermissionDenied


def test_borrow_sets_due_date_and_unavailable(svc):
    loan = svc.borrow("ann", "c1", D0)
    assert loan.due_on == D0 + dt.timedelta(days=14)
    assert svc.repo.get_copy("c1").available is False


def test_cannot_borrow_unavailable_copy(svc):
    svc.borrow("ann", "c1", D0)
    with pytest.raises(InvalidState):
        svc.borrow("bob", "c1", D0)


def test_max_active_loans(svc):
    for c in ("c1", "c2", "c3"):
        svc.borrow("ann", c, D0)
    with pytest.raises(InvalidState):
        svc.borrow("ann", "c4", D0)


def test_return_frees_copy(svc):
    loan = svc.borrow("ann", "c1", D0)
    svc.return_copy("ann", loan.loan_id, D0)
    assert svc.repo.get_copy("c1").available and svc.repo.get_loan(loan.loan_id).status is LoanStatus.RETURNED


def test_other_member_cannot_return(svc):
    loan = svc.borrow("ann", "c1", D0)
    with pytest.raises(PermissionDenied):
        svc.return_copy("bob", loan.loan_id, D0)


def test_renew_extends_and_is_bounded(svc):
    loan = svc.borrow("ann", "c1", D0)
    svc.renew("ann", loan.loan_id, D0)
    loan = svc.renew("ann", loan.loan_id, D0)
    assert loan.due_on == D0 + dt.timedelta(days=28) and loan.renewals == 2
    with pytest.raises(InvalidState):
        svc.renew("ann", loan.loan_id, D0)


def test_member_cannot_mark_lost(svc):
    loan = svc.borrow("ann", "c1", D0)
    with pytest.raises(PermissionDenied):
        svc.mark_lost("ann", loan.loan_id, D0)


def test_inactive_member_cannot_borrow(svc):
    svc.deactivate_member("adm", "bob", D0)
    with pytest.raises(PermissionDenied):
        svc.borrow("bob", "c1", D0)


def test_unknown_copy(svc):
    with pytest.raises(NotFound):
        svc.borrow("ann", "zz", D0)


def test_overdue_loans(svc):
    loan = svc.borrow("ann", "c1", D0)
    assert svc.overdue_loans("ann", D0 + dt.timedelta(days=14)) == []
    assert [l.loan_id for l in svc.overdue_loans("ann", D0 + dt.timedelta(days=15))] == [loan.loan_id]


def test_events_logged(svc):
    loan = svc.borrow("ann", "c1", D0)
    svc.return_copy("ann", loan.loan_id, D0)
    assert [e[0] for e in svc.repo.events("c1")] == ["add_copy", "borrow", "return"]
