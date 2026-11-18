import datetime as dt

import pytest

from lendlib import Book, LendingService, Member, Repository, Role

D0 = dt.date(2026, 3, 2)


@pytest.fixture
def svc():
    repo = Repository()
    repo.add_member(Member("ann", "Ann", Role.MEMBER))
    repo.add_member(Member("bob", "Bob", Role.MEMBER))
    repo.add_member(Member("lib", "Lia", Role.LIBRARIAN))
    repo.add_member(Member("adm", "Ada", Role.ADMIN))
    repo.add_book(Book("978-1", "Dune", "Herbert"))
    repo.add_book(Book("978-2", "Emma", "Austen"))
    s = LendingService(repo)
    for cid, isbn in (("c1", "978-1"), ("c2", "978-1"), ("c3", "978-2"), ("c4", "978-2"), ("c5", "978-2")):
        s.add_copy("lib", cid, isbn, D0)
    return s
