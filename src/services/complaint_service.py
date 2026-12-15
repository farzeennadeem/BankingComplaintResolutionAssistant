"""Complaint service: the business rules the API exposes (Exercises 3.1.2 and 3.3.1). 

The service never writes SQL; repositories do. Every method opens ONE 
transaction, so a status change and its history row commit or roll back together. 

    service = ComplaintService(DatabaseManager()) 
    service.change_status("CP00001", "In Review", "Picked up for review", role="Analyst") 
""" 

from dataclasses import dataclass 
from datetime import date, datetime, timezone 
from decimal import Decimal 

from src.data.account_repository import AccountRepository 
from src.data.audit_repository import AuditRepository
from src.data.employee_repository import EmployeeRepository
from src.data.fee_repository import FeeRepository
from src.data.transaction_repository import TransactionRepository
from src.data.complaint_repository import ComplaintRepository 
from src.data.customer_repository import CustomerRepository 
from src.data.history_repository import HistoryRepository 
from src.data.note_repository import NoteRepository
from src.data.service_request_repository import ServiceRequestRepository 
from src.domain.errors import ApprovalRequired, ForbiddenRole, InvalidTransition, NotFound, ValidationError
from src.domain.models import CLOSABLE, ComplaintStatus, Role, needs_approval, normalise_status, transition_problem 

@dataclass 
class Repositories: 

    customers: object 
    accounts: object 
    complaints: object 
    history: object 
    requests: object
    transactions: object = None   # Sprint 3 repositories (defaults keep older test fakes working)
    fees: object = None
    audit: object = None
    employees: object = None
    notes: object = None

def make_repositories(conn): 
    """The real repositories, all on one connection (so one transaction).""" 
    return Repositories(CustomerRepository(conn), AccountRepository(conn), ComplaintRepository(conn), 
                        HistoryRepository(conn), ServiceRequestRepository(conn),
                        TransactionRepository(conn), FeeRepository(conn), AuditRepository(conn),
                        EmployeeRepository(conn), NoteRepository(conn)) 

  

def audit_event_id_for(history_id): 
    """Week 3 has no audit table: every write adds one history row, that row is the 
    write's audit record, and audit_event_id names it (H00281 -> AUD-000281). 
    Sprint 3's audit log replaces this.""" 
    return f"AUD-{int(history_id):06d}" 


class ComplaintService:
    def __init__(self, db, repositories=make_repositories, today=date.today): 
        self.db = db                      # anything with a transaction() context manager 
        self.repositories = repositories  # conn -> Repositories (tests pass fakes) 
        self.today = today 

    def check_access(self, user, customer_id=None, complaint_id=None, account_id=None):
        """Customers may only reach their own records (NFR-002); staff may reach any.
        Give the record being asked for; its owner is looked up and compared with the user."""
        if user["role"] != "Customer":
            return
        if complaint_id or account_id:
            with self.db.transaction() as conn:
                repos = self.repositories(conn)
                record = (repos.complaints.get_by_id(complaint_id) if complaint_id
                          else repos.accounts.get_by_id(account_id))
            customer_id = record["customer_id"] if record else None
        if customer_id != user["user_id"]:          # someone else's record (or one that doesn't exist)
            raise ForbiddenRole("Customers can only access their own records.")

    def get_customer(self, customer_id): 
        with self.db.transaction() as conn: 
            customer = self.repositories(conn).customers.get_by_id(customer_id) 
        if customer is None: 
            raise NotFound(f"Customer {customer_id} not found.") 
        return customer 
  
    # TODO get_accounts, get_complaint (+ _complaint_with_children), change_status, 
    #      close
    def get_accounts(self, customer_id):
        with self.db.transaction() as conn:
            accounts = self.repositories(conn).accounts.get_for_customer(customer_id)
            if accounts is None:
                raise NotFound(f"Customer {customer_id} not found.")
        return {"customer_id": customer_id, "accounts": accounts}

    def get_complaint(self, complaint_id):
            with self.db.transaction() as conn:
                complaint = self.repositories(conn).complaints.get_by_id(complaint_id)
                if complaint is None:
                    raise NotFound(f"Complaint {complaint_id} not found.")
                complaint["history"] = [_clean_history(h) for h in
                                        self.repositories(conn).history.get_for_complaint(complaint_id)]
                complaint["linked_service_requests"] = self.repositories(conn).requests.get_for_complaint(complaint_id)
            return _clean(complaint)            # old spellings (OPEN, IN_PROGRESS) shown as Open, In Review

    def change_status(self, complaint_id, target_status, reason, role, actor_id=None):
        target = _v(target_status)                           # accept "In Review" or ComplaintStatus.IN_REVIEW
        with self.db.transaction() as conn:             # TRANSACTION STARTS
            repos = self.repositories(conn)

            complaint = repos.complaints.get_by_id(complaint_id)
            if complaint is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            current = complaint["status"]

            problem = transition_problem(current, target, role) # check using models.py rules (3.1.1)

            if problem == "FORBIDDEN_ROLE":
                raise ForbiddenRole(f"Role {_v(role)} cannot move complaint {complaint_id} from {current} to {target}")
            if problem is not None:
                message = f"{complaint_id} cannot move from {current} to {target}: {problem}"
                raise InvalidTransition(message) # in errors.py

            changed_at = datetime.now(timezone.utc)
            repos.complaints.update_status(complaint_id, target)            # write 1: UPDATE complaint
            history_id = repos.history.add(complaint_id, current, target, changed_at.strftime("%Y-%m-%d %H:%M:%S"), actor_id)       # write 2: INSERT history
            # TRANSACTION ENDS: both commit, or both roll back

        # built from the new history_id
        return {"complaint_id": complaint_id, "previous_status": current, "status": target, "changed_by": actor_id, "changed_at": changed_at.isoformat(), "audit_event_id": audit_event_id_for(history_id)}

    def close(self, complaint_id, compensation_cad=Decimal("0"), role="Supervisor", actor_id=None):
        if _v(role) != Role.SUPERVISOR.value:
            raise ForbiddenRole(f"Role {_v(role)} cannot close complaint.")

        with self.db.transaction() as conn:
            repos = self.repositories(conn)

            complaint = repos.complaints.get_by_id(complaint_id)
            if complaint is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            current = complaint["status"]

            if ComplaintStatus(normalise_status(current)) not in CLOSABLE:
                 raise InvalidTransition(f"A complaint in status {current} cannot be closed.")
            if needs_approval(compensation_cad):
                raise ApprovalRequired(f"Compensation above CAD 1000 needs an approved request.")

            date_closed = self.today()
            repos.complaints.update_status(complaint_id, ComplaintStatus.CLOSED.value)
            history_id = repos.history.add(complaint_id, current, ComplaintStatus.CLOSED.value, datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), actor_id)

        return {"complaint_id": complaint_id, "previous_status": current, "status": ComplaintStatus.CLOSED.value, "date_closed": date_closed.isoformat(), "closed_by": actor_id, "approval_id": None, "audit_event_id": audit_event_id_for(history_id)}

    def get_customer_complaints(self, customer_id):
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            if repos.customers.get_by_id(customer_id) is None:
                raise NotFound(f"Customer {customer_id} not found.")
            complaints = repos.complaints.get_for_customer(customer_id)
        return {"customer_id": customer_id, "complaints": [_clean(c) for c in complaints]}

    def create_complaint(self, customer_id, account_id, channel, category, complaint_text, priority, actor_id=None):
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            if repos.customers.get_by_id(customer_id) is None:
                raise NotFound(f"Customer {customer_id} not found.")
            complaint_id = repos.complaints.next_id()
            complaint = repos.complaints.create(complaint_id, customer_id, account_id, channel,
                                                category, complaint_text, priority)
            repos.history.add(complaint_id, None, complaint["status"],
                              datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), actor_id)
        return {"complaint_id": complaint_id, "status": complaint["status"]}

    def get_account_balance(self, account_id):
        with self.db.transaction() as conn:
            account = self.repositories(conn).accounts.get_by_id(account_id)
        if account is None:
            raise NotFound(f"Account {account_id} not found.")
        return {"account_id": account["account_id"], "account_type": account["account_type"],
                "status": account["status"], "current_balance": float(account["current_balance"])}

    # Sprint 3: new operations

    def get_transactions(self, account_id, limit=20):
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            if repos.accounts.get_by_id(account_id) is None:
                raise NotFound(f"Account {account_id} not found.")
            transactions = repos.transactions.get_for_account(account_id, limit)
        return {"account_id": account_id, "transactions": transactions}

    def update_complaint(self, complaint_id, category, priority, complaint_text, role, actor_id=None):
        """PUT: replace a complaint's editable details (category, priority, text)."""
        _require_role(role, {Role.ANALYST.value, Role.SUPERVISOR.value}, "update a complaint")
        if len(complaint_text.strip()) < 10:
            raise ValidationError("complaint_text must be at least 10 characters.")
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            complaint = repos.complaints.get_by_id(complaint_id)
            if complaint is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            if _is_finished(complaint["status"]):
                raise InvalidTransition(f"A complaint in status {complaint['status']} cannot be edited.")
            repos.complaints.update_details(complaint_id, category, priority, complaint_text)
            audit_id = repos.audit.add("COMPLAINT", complaint_id, "UPDATE", actor_id, _now(),
                                       f"Details replaced (category={category}, priority={priority})")
            updated = repos.complaints.get_by_id(complaint_id)
        return {"complaint_id": complaint_id, "category": updated["category"],
                "priority": updated["priority"], "complaint_text": updated["complaint_text"],
                "status": updated["status"], "audit_id": audit_id}

    def assign_complaint(self, complaint_id, analyst_id, role, actor_id=None):
        """PATCH: give a complaint to an analyst. Supervisor only."""
        _require_role(role, {Role.SUPERVISOR.value}, "assign a complaint")
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            complaint = repos.complaints.get_by_id(complaint_id)
            if complaint is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            if _is_finished(complaint["status"]):
                raise InvalidTransition(f"A complaint in status {complaint['status']} cannot be assigned.")
            employee = repos.employees.get_by_id(analyst_id)
            if employee is None:
                raise NotFound(f"Employee {analyst_id} not found.")
            if employee["role"] != Role.ANALYST.value:
                raise ValidationError(f"{analyst_id} is a {employee['role']}, not an Analyst.")
            previous = complaint["assigned_analyst_id"]
            repos.complaints.assign(complaint_id, analyst_id)
            audit_id = repos.audit.add("COMPLAINT", complaint_id, "ASSIGN", actor_id, _now(),
                                       f"Assigned from {previous} to {analyst_id}")
        return {"complaint_id": complaint_id, "previous_analyst_id": previous,
                "assigned_analyst_id": analyst_id, "audit_id": audit_id}

    def update_balance(self, account_id, amount, reason, role, actor_id=None):
        """PATCH: adjust a balance by an amount (positive = credit, negative = debit).
        Supervisor only. Records a transaction and an audit row, all in one transaction."""
        _require_role(role, {Role.SUPERVISOR.value}, "adjust a balance")
        amount = Decimal(str(amount))
        if amount == 0:
            raise ValidationError("amount must not be zero.")
        if len(reason.strip()) < 5:
            raise ValidationError("reason must be at least 5 characters.")
        if needs_approval(abs(amount)):                       # same CAD 1,000 rule as compensation
            raise ApprovalRequired("Balance adjustments above CAD 1000 need an approved request.")
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            account = repos.accounts.get_by_id(account_id)
            if account is None:
                raise NotFound(f"Account {account_id} not found.")
            before = Decimal(str(account["current_balance"]))
            after = before + amount
            transaction_id = repos.transactions.next_id()
            repos.transactions.add(transaction_id, account_id, "CREDIT" if amount > 0 else "DEBIT",
                                   float(abs(amount)), _now(), float(before), float(after),
                                   f"Manual adjustment: {reason}")
            repos.accounts.update_balance(account_id, float(after))
            audit_id = repos.audit.add("ACCOUNT", account_id, "BALANCE_ADJUST", actor_id, _now(),
                                       f"{amount:+} CAD ({transaction_id}): {reason}")
        return {"account_id": account_id, "previous_balance": float(before), "current_balance": float(after),
                "transaction_id": transaction_id, "audit_id": audit_id}

    def reverse_fee(self, fee_id, reason, role, actor_id=None):
        """PATCH: refund a fee to its account. Supervisor only; a fee can be reversed once."""
        _require_role(role, {Role.SUPERVISOR.value}, "reverse a fee")
        if len(reason.strip()) < 5:
            raise ValidationError("reason must be at least 5 characters.")
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            fee = repos.fees.get_by_id(fee_id)
            if fee is None:
                raise NotFound(f"Fee {fee_id} not found.")
            if fee["reversed_flag"]:
                raise InvalidTransition(f"Fee {fee_id} has already been reversed.")
            account = repos.accounts.get_by_id(fee["account_id"])
            amount = Decimal(str(fee["amount"]))
            before = Decimal(str(account["current_balance"]))
            after = before + amount
            transaction_id = repos.transactions.next_id()
            repos.transactions.add(transaction_id, fee["account_id"], "CREDIT", float(amount), _now(),
                                   float(before), float(after), f"Fee reversal {fee_id}: {reason}")
            repos.accounts.update_balance(fee["account_id"], float(after))
            repos.fees.mark_reversed(fee_id)
            audit_id = repos.audit.add("FEE", fee_id, "REVERSE", actor_id, _now(),
                                       f"Refunded {amount} CAD to {fee['account_id']} ({transaction_id}): {reason}")
        return {"fee_id": fee_id, "account_id": fee["account_id"], "amount_refunded": float(amount),
                "current_balance": float(after), "transaction_id": transaction_id, "audit_id": audit_id}

    # ---------- Front-end support: work queue, workflow statuses, notes, timeline ----------

    def get_queue(self, user):
        """Work queue: an Analyst sees the complaints assigned to them; a Supervisor sees every
        complaint still being worked on (not Closed or Deleted). Newest first."""
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            if _v(user["role"]) == Role.SUPERVISOR.value:
                complaints = repos.complaints.get_active()
            else:
                complaints = repos.complaints.get_active(assigned_to=user["user_id"])
        return {"complaints": [_clean(c) for c in complaints]}

    def get_pending_approval(self):
        """Complaints the workflow has paused for a supervisor's decision."""
        with self.db.transaction() as conn:
            complaints = self.repositories(conn).complaints.get_by_status(ComplaintStatus.PENDING_APPROVAL.value)
        return [_clean(c) for c in complaints]

    def set_workflow_status(self, complaint_id, target, actor_id, reason):
        """Status moves made by the investigation workflow itself, e.g. Open -> In Review when an
        investigation starts, In Review -> Pending Approval while it waits for a supervisor, and back
        after the decision. Not a route or an MCP tool: only the workflow calls it, after its own checks.
        Records history and audit like every other change. Returns False if the status was already target."""
        target = _v(target)
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            complaint = repos.complaints.get_by_id(complaint_id)
            if complaint is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            current = normalise_status(complaint["status"])
            if current == target:
                return False                    # nothing to change (safe to call twice)
            repos.complaints.update_status(complaint_id, target)
            repos.history.add(complaint_id, current, target, _now(), actor_id)
            repos.audit.add("COMPLAINT", complaint_id, "STATUS_CHANGE", actor_id, _now(),
                            f"{current} -> {target}: {reason}")
        return True

    def add_note(self, complaint_id, note_text, author_id):
        """Add a note to a complaint. Notes can't be edited or deleted (audit trail)."""
        note_text = (note_text or "").strip()
        if not 1 <= len(note_text) <= 2000:
            raise ValidationError("note_text must be 1 to 2000 characters.")
        created_at = _now()
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            if repos.complaints.get_by_id(complaint_id) is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            note_id = repos.notes.add(complaint_id, author_id, note_text, created_at)
        return {"note_id": note_id, "complaint_id": complaint_id, "author_id": author_id,
                "note_text": note_text, "created_at": created_at}

    def get_notes(self, complaint_id):
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            if repos.complaints.get_by_id(complaint_id) is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            notes = repos.notes.get_for_complaint(complaint_id)
        return {"complaint_id": complaint_id, "notes": notes}

    def get_timeline(self, complaint_id):
        """Status changes and notes in one list, oldest first, ready for the timeline screen."""
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            if repos.complaints.get_by_id(complaint_id) is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            history = [_clean_history(h) for h in repos.history.get_for_complaint(complaint_id)]
            notes = repos.notes.get_for_complaint(complaint_id)
        entries = [{"type": "status", "at": str(h["changed_at"]), "by": h.get("changed_by"),
                    "text": f"{h['old_status'] or 'New'} -> {h['new_status']}",
                    "old_status": h["old_status"], "new_status": h["new_status"]} for h in history]
        entries += [{"type": "note", "at": str(n["created_at"]), "by": n["author_id"],
                     "text": n["note_text"]} for n in notes]
        entries.sort(key=lambda e: e["at"])     # mixed together by time
        return {"complaint_id": complaint_id, "entries": entries}

    def delete_complaint(self, complaint_id, reason, role, actor_id=None):
        """DELETE (soft): mark the complaint Deleted. The row, its history and audit trail stay.
        Supervisor only."""
        _require_role(role, {Role.SUPERVISOR.value}, "delete a complaint")
        if len(reason.strip()) < 5:
            raise ValidationError("reason must be at least 5 characters.")
        with self.db.transaction() as conn:
            repos = self.repositories(conn)
            complaint = repos.complaints.get_by_id(complaint_id)
            if complaint is None:
                raise NotFound(f"Complaint {complaint_id} not found.")
            current = complaint["status"]
            if current == ComplaintStatus.DELETED.value:
                raise InvalidTransition(f"Complaint {complaint_id} is already deleted.")
            repos.complaints.update_status(complaint_id, ComplaintStatus.DELETED.value)
            history_id = repos.history.add(complaint_id, current, ComplaintStatus.DELETED.value, _now(), actor_id)
            audit_id = repos.audit.add("COMPLAINT", complaint_id, "DELETE", actor_id, _now(),
                                       f"Soft deleted: {reason}")
        return {"complaint_id": complaint_id, "previous_status": current,
                "status": ComplaintStatus.DELETED.value,
                "audit_event_id": audit_event_id_for(history_id), "audit_id": audit_id}


def _v(value):
    """Enum member or plain string -> plain string.""" 
    return getattr(value, "value", value)


def _clean(complaint):
    """A complaint row with its status in today's spelling (the database itself isn't changed)."""
    return {**complaint, "status": normalise_status(complaint.get("status"))}


def _clean_history(row):
    return {**row, "old_status": normalise_status(row.get("old_status")) if row.get("old_status") else None,
            "new_status": normalise_status(row.get("new_status"))}


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _require_role(role, allowed, action):
    """Raise FORBIDDEN_ROLE unless role is one of allowed."""
    if _v(role) not in allowed:
        raise ForbiddenRole(f"Role {_v(role)} cannot {action}.")


def _is_finished(status):
    """Closed or deleted complaints can't be edited or assigned (any spelling of closed)."""
    return str(status).strip().upper() in {"CLOSED", "DELETED"}
