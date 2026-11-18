from __future__ import annotations

import datetime as dt
import enum
from dataclasses import dataclass, field


class Role(str, enum.Enum):
    MEMBER = "member"
    LIBRARIAN = "librarian"
    ADMIN = "admin"


class LoanStatus(str, enum.Enum):
    ACTIVE = "active"
    RETURNED = "returned"
    LOST = "lost"


@dataclass
class Member:
    member_id: str
    name: str
    role: Role = Role.MEMBER
    active: bool = True


@dataclass
class Book:
    isbn: str
    title: str
    author: str


@dataclass
class Copy:
    copy_id: str
    isbn: str
    available: bool = True


@dataclass
class Loan:
    loan_id: int
    copy_id: str
    member_id: str
    borrowed_on: dt.date
    due_on: dt.date
    status: LoanStatus = LoanStatus.ACTIVE
    returned_on: dt.date | None = None
    renewals: int = 0
    events: list[str] = field(default_factory=list)
