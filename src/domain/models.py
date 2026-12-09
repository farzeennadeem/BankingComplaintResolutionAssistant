from decimal import Decimal
from enum import Enum  # enum is a fixed list of allowed values

class Category(str, Enum):
    FEES = "Fees"
    CARD_OR_TRANSACTION_DISPUTE = "Card or Transaction Dispute"
    DIGITAL_BANKING = "Digital Banking"
    SERVICE_QUALITY = "Service Quality"
    MORTGAGE_SERVICING = "Mortgage Servicing"
    ACCOUNT_ACCESS = "Account Access"

class ComplaintStatus(str, Enum):
    OPEN = "Open"
    IN_REVIEW = "In Review"
    PENDING_APPROVAL = "Pending Approval"
    ESCALATED = "Escalated"
    CLOSED = "Closed"
    DELETED = "Deleted"          # soft delete: the row stays for the audit trail, hidden from lists

class Priority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"

class Channel(str, Enum):
    EMAIL = "Email"
    PHONE = "Phone"
    WEB = "Web"
    BRANCH = "Branch"

class Role(str, Enum):
    ANALYST = "Analyst"
    SUPERVISOR = "Supervisor"


ALLOWED_TRANSITIONS = {
    (ComplaintStatus.OPEN, ComplaintStatus.IN_REVIEW): {Role.ANALYST, Role.SUPERVISOR},
    (ComplaintStatus.IN_REVIEW, ComplaintStatus.ESCALATED): {Role.ANALYST, Role.SUPERVISOR},
    (ComplaintStatus.ESCALATED, ComplaintStatus.IN_REVIEW): {Role.SUPERVISOR},
}

CLOSABLE = {                    # statuses /close accepts (not Pending Approval OR Closed)
    ComplaintStatus.OPEN,
    ComplaintStatus.IN_REVIEW,
    ComplaintStatus.ESCALATED,
}

APPROVAL_THRESHOLD_CAD = Decimal("1000.00")  # complaints over this amount require supervisor approval



# Older rows in bank.db use upper-case spellings. Translate them before any rule checks a status,
# so the database never has to change. Statuses already spelled correctly pass through unchanged.
LEGACY_STATUS = {
    "OPEN": ComplaintStatus.OPEN.value,
    "IN_PROGRESS": ComplaintStatus.IN_REVIEW.value,
    "UNDER_REVIEW": ComplaintStatus.IN_REVIEW.value,
    "CLOSED": ComplaintStatus.CLOSED.value,
}


def normalise_status(status):
    """'OPEN' -> 'Open', 'IN_PROGRESS' -> 'In Review'; anything else is returned as it is."""
    return LEGACY_STATUS.get(status, status)


def transition_problem(current, target, role):  #returns None if transition is allowed
    key = (ComplaintStatus(normalise_status(current)), ComplaintStatus(normalise_status(target)))
    if key not in ALLOWED_TRANSITIONS:
        return "INVALID_TRANSITION"
    if Role(role) not in ALLOWED_TRANSITIONS[key]:
        return "FORBIDDEN_ROLE"
    return None

def can_transition(current, target, role):      #True if `role` may move a complaint from `current` to `target`
    return transition_problem(current, target, role) is None

def needs_approval(compensation_amount):
    return Decimal(str(compensation_amount)) > APPROVAL_THRESHOLD_CAD   # str() first so floats don't sneak in rounding errors