"""SQLite persistence. One connection per Repository; the schema is created on open."""
from __future__ import annotations

import datetime as dt
import sqlite3

from lendlib.errors import NotFound
from lendlib.models import Book, Copy, Loan, LoanStatus, Member, Role

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (member_id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL,
                                    active INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS books (isbn TEXT PRIMARY KEY, title TEXT NOT NULL, author TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS copies (copy_id TEXT PRIMARY KEY, isbn TEXT NOT NULL REFERENCES books(isbn),
                                   available INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS loans (loan_id INTEGER PRIMARY KEY AUTOINCREMENT, copy_id TEXT NOT NULL,
                                  member_id TEXT NOT NULL, borrowed_on TEXT NOT NULL, due_on TEXT NOT NULL,
                                  status TEXT NOT NULL, returned_on TEXT, renewals INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
                                   subject TEXT NOT NULL, actor TEXT NOT NULL, at TEXT NOT NULL);
"""


def _d(s: str | None) -> dt.date | None:
    return dt.date.fromisoformat(s) if s else None


class Repository:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    # members
    def add_member(self, m: Member) -> None:
        self.db.execute("INSERT INTO members VALUES (?,?,?,?)", (m.member_id, m.name, m.role.value, int(m.active)))

    def get_member(self, member_id: str) -> Member:
        r = self.db.execute("SELECT * FROM members WHERE member_id=?", (member_id,)).fetchone()
        if r is None:
            raise NotFound(f"member {member_id}")
        return Member(r[0], r[1], Role(r[2]), bool(r[3]))

    def set_member_active(self, member_id: str, active: bool) -> None:
        self.db.execute("UPDATE members SET active=? WHERE member_id=?", (int(active), member_id))

    # books and copies
    def add_book(self, b: Book) -> None:
        self.db.execute("INSERT INTO books VALUES (?,?,?)", (b.isbn, b.title, b.author))

    def get_book(self, isbn: str) -> Book:
        r = self.db.execute("SELECT * FROM books WHERE isbn=?", (isbn,)).fetchone()
        if r is None:
            raise NotFound(f"book {isbn}")
        return Book(*r)

    def add_copy(self, c: Copy) -> None:
        self.db.execute("INSERT INTO copies VALUES (?,?,?)", (c.copy_id, c.isbn, int(c.available)))

    def get_copy(self, copy_id: str) -> Copy:
        r = self.db.execute("SELECT * FROM copies WHERE copy_id=?", (copy_id,)).fetchone()
        if r is None:
            raise NotFound(f"copy {copy_id}")
        return Copy(r[0], r[1], bool(r[2]))

    def set_copy_available(self, copy_id: str, available: bool) -> None:
        self.db.execute("UPDATE copies SET available=? WHERE copy_id=?", (int(available), copy_id))

    def copies_of(self, isbn: str) -> list[Copy]:
        return [Copy(r[0], r[1], bool(r[2])) for r in
                self.db.execute("SELECT * FROM copies WHERE isbn=? ORDER BY copy_id", (isbn,))]

    # loans
    def insert_loan(self, loan: Loan) -> int:
        cur = self.db.execute(
            "INSERT INTO loans (copy_id, member_id, borrowed_on, due_on, status, returned_on, renewals) "
            "VALUES (?,?,?,?,?,?,?)",
            (loan.copy_id, loan.member_id, loan.borrowed_on.isoformat(), loan.due_on.isoformat(),
             loan.status.value, None, loan.renewals))
        return int(cur.lastrowid)

    def update_loan(self, loan: Loan) -> None:
        self.db.execute("UPDATE loans SET due_on=?, status=?, returned_on=?, renewals=? WHERE loan_id=?",
                        (loan.due_on.isoformat(), loan.status.value,
                         loan.returned_on.isoformat() if loan.returned_on else None, loan.renewals, loan.loan_id))

    def get_loan(self, loan_id: int) -> Loan:
        r = self.db.execute("SELECT * FROM loans WHERE loan_id=?", (loan_id,)).fetchone()
        if r is None:
            raise NotFound(f"loan {loan_id}")
        return self._loan(r)

    def loans_for_member(self, member_id: str, status: LoanStatus | None = None) -> list[Loan]:
        q, args = "SELECT * FROM loans WHERE member_id=?", [member_id]
        if status is not None:
            q, args = q + " AND status=?", args + [status.value]
        return [self._loan(r) for r in self.db.execute(q + " ORDER BY loan_id", args)]

    def active_loan_for_copy(self, copy_id: str) -> Loan | None:
        r = self.db.execute("SELECT * FROM loans WHERE copy_id=? AND status=?",
                            (copy_id, LoanStatus.ACTIVE.value)).fetchone()
        return self._loan(r) if r else None

    @staticmethod
    def _loan(r) -> Loan:
        return Loan(r[0], r[1], r[2], _d(r[3]), _d(r[4]), LoanStatus(r[5]), _d(r[6]), r[7])

    # events
    def log(self, kind: str, subject: str, actor: str, at: dt.date) -> None:
        self.db.execute("INSERT INTO events (kind, subject, actor, at) VALUES (?,?,?,?)",
                        (kind, subject, actor, at.isoformat()))

    def events(self, subject: str | None = None) -> list[tuple[str, str, str, str]]:
        q, args = "SELECT kind, subject, actor, at FROM events", []
        if subject is not None:
            q, args = q + " WHERE subject=?", [subject]
        return list(self.db.execute(q + " ORDER BY seq", args))
