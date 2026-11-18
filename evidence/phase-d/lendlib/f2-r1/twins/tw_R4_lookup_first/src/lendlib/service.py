"""LendingService: the business rules. Every mutating call takes the acting member id and the
current date (no hidden clock), checks permissions, changes state and writes an audit event."""
from __future__ import annotations

import datetime as dt

from lendlib import policy
from lendlib.errors import InvalidState, PermissionDenied, ValidationError
from lendlib.models import Copy, Loan, LoanStatus, Member
from lendlib.repository import Repository


class LendingService:
    def __init__(self, repo: Repository):
        self.repo = repo

    def _actor(self, actor_id: str, action: str) -> Member:
        m = self.repo.get_member(actor_id)
        if not m.active:
            raise PermissionDenied(f"{actor_id} is inactive")
        if not policy.allowed(action, m.role):
            raise PermissionDenied(f"{actor_id} ({m.role.value}) may not {action}")
        return m

    def add_copy(self, actor_id: str, copy_id: str, isbn: str, today: dt.date) -> Copy:
        self._actor(actor_id, "add_copy")
        self.repo.get_book(isbn)
        if not copy_id.strip():
            raise ValidationError("copy_id must be non-empty")
        c = Copy(copy_id, isbn)
        self.repo.add_copy(c)
        self.repo.log("add_copy", copy_id, actor_id, today)
        return c

    def borrow(self, actor_id: str, copy_id: str, today: dt.date) -> Loan:
        """The actor borrows a copy for themself."""
        m = self._actor(actor_id, "borrow")
        copy = self.repo.get_copy(copy_id)
        if not copy.available:
            raise InvalidState(f"copy {copy_id} is not available")
        active = self.repo.loans_for_member(m.member_id, LoanStatus.ACTIVE)
        if len(active) >= policy.MAX_ACTIVE_LOANS:
            raise InvalidState(f"{m.member_id} already has {len(active)} active loans")
        loan = Loan(0, copy_id, m.member_id, today, today + dt.timedelta(days=policy.LOAN_DAYS))
        loan.loan_id = self.repo.insert_loan(loan)
        self.repo.set_copy_available(copy_id, False)
        self.repo.log("borrow", copy_id, actor_id, today)
        return loan

    def return_copy(self, actor_id: str, loan_id: int, today: dt.date) -> Loan:
        actor = self._actor(actor_id, "return")
        loan = self.repo.get_loan(loan_id)
        if loan.member_id != actor.member_id and not policy.allowed("mark_lost", actor.role):
            raise PermissionDenied("only the borrower or staff may return a loan")
        if loan.status is not LoanStatus.ACTIVE:
            raise InvalidState(f"loan {loan_id} is {loan.status.value}")
        loan.status, loan.returned_on = LoanStatus.RETURNED, today
        self.repo.update_loan(loan)
        self.repo.set_copy_available(loan.copy_id, True)
        self.repo.log("return", loan.copy_id, actor_id, today)
        return loan

    def renew(self, actor_id: str, loan_id: int, today: dt.date) -> Loan:
        actor = self._actor(actor_id, "renew")
        loan = self.repo.get_loan(loan_id)
        if loan.member_id != actor.member_id:
            raise PermissionDenied("only the borrower may renew")
        if loan.status is not LoanStatus.ACTIVE:
            raise InvalidState(f"loan {loan_id} is {loan.status.value}")
        if loan.renewals >= policy.MAX_RENEWALS:
            raise InvalidState(f"loan {loan_id} has reached {policy.MAX_RENEWALS} renewals")
        loan.renewals += 1
        loan.due_on = loan.due_on + dt.timedelta(days=policy.RENEWAL_DAYS)
        self.repo.update_loan(loan)
        self.repo.log("renew", loan.copy_id, actor_id, today)
        return loan

    def mark_lost(self, actor_id: str, loan_id: int, today: dt.date) -> Loan:
        self._actor(actor_id, "mark_lost")
        loan = self.repo.get_loan(loan_id)
        if loan.status is not LoanStatus.ACTIVE:
            raise InvalidState(f"loan {loan_id} is {loan.status.value}")
        loan.status = LoanStatus.LOST
        self.repo.update_loan(loan)
        self.repo.log("mark_lost", loan.copy_id, actor_id, today)
        return loan

    def recover_lost(self, actor_id: str, loan_id: int, today: dt.date) -> Loan:
        """Staff close a LOST loan as returned on the day the copy turns up again."""
        loan = self.repo.get_loan(loan_id)
        if loan.status is not LoanStatus.LOST:
            raise InvalidState(f"loan {loan_id} is {loan.status.value}")
        self._actor(actor_id, "recover_lost")
        if loan.status is not LoanStatus.LOST:
            raise InvalidState(f"loan {loan_id} is {loan.status.value}")
        loan.status, loan.returned_on = LoanStatus.RETURNED, today
        self.repo.update_loan(loan)
        self.repo.set_copy_available(loan.copy_id, True)
        self.repo.log("recover_lost", loan.copy_id, actor_id, today)
        return loan

    def deactivate_member(self, actor_id: str, member_id: str, today: dt.date) -> None:
        self._actor(actor_id, "deactivate_member")
        self.repo.get_member(member_id)
        self.repo.set_member_active(member_id, False)
        self.repo.log("deactivate_member", member_id, actor_id, today)

    def overdue_loans(self, member_id: str, today: dt.date) -> list[Loan]:
        return [l for l in self.repo.loans_for_member(member_id, LoanStatus.ACTIVE) if l.due_on < today]
