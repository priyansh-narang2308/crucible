"""Lending policy constants and the role permission table."""
from lendlib.models import Role

LOAN_DAYS = 14
MAX_ACTIVE_LOANS = 3
MAX_RENEWALS = 2
RENEWAL_DAYS = 7

PERMISSIONS: dict[str, set[Role]] = {
    "borrow": {Role.MEMBER, Role.LIBRARIAN, Role.ADMIN},
    "return": {Role.MEMBER, Role.LIBRARIAN, Role.ADMIN},
    "renew": {Role.MEMBER, Role.LIBRARIAN, Role.ADMIN},
    "mark_lost": {Role.LIBRARIAN, Role.ADMIN},
    "recover_lost": {Role.MEMBER, Role.LIBRARIAN, Role.ADMIN},
    "add_copy": {Role.LIBRARIAN, Role.ADMIN},
    "deactivate_member": {Role.ADMIN},
}


def allowed(action: str, role: Role) -> bool:
    return role in PERMISSIONS.get(action, set())
