"""Request and response models (Exercise 3.2.2).

Request models check what callers send (wrong or extra fields -> 422).
Response models list only the fields we want to return, so nothing extra
(email, phone, balances) can leak even if a repository returns it.
Values match what is in our bank.db."""
from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")    # requests: unknown fields -> 422


class Out(BaseModel):
    model_config = ConfigDict(extra="ignore")    # responses: any field not listed is dropped


# Responses

class Customer(Out):
    customer_id: str
    first_name: str
    last_name: str
    segment: str


class ComplaintSummary(Out):                  # one complaint in a customer's list
    complaint_id: str
    customer_id: str
    account_id: Optional[str] = None
    category: str
    status: str
    priority: Optional[str] = None
    channel: str
    received_at: str
    assigned_analyst_id: Optional[str] = None


class CustomerComplaints(Out):
    customer_id: str
    complaints: List[ComplaintSummary]


class HistoryRow(Out):
    history_id: int
    complaint_id: str
    old_status: Optional[str] = None             # None for the first row
    new_status: str
    changed_at: str
    changed_by: Optional[str] = None
    changed_by_role: Optional[str] = None


class ServiceRequest(Out):
    request_id: str
    request_type: Optional[str] = None
    status: Optional[str] = None
    created_date: Optional[str] = None


class Complaint(ComplaintSummary):               # the full complaint = the summary fields plus these
    complaint_text: str
    history: List[HistoryRow]
    linked_service_requests: List[ServiceRequest]


class StatusUpdateResult(Out):
    complaint_id: str
    previous_status: str
    status: str
    changed_by: Optional[str] = None
    changed_at: str
    audit_event_id: str


class CreateComplaintResult(Out):
    complaint_id: str
    status: str


# Requests

class StatusUpdateRequest(Strict):
    target_status: str
    reason: str = Field(min_length=5, max_length=500)


class CreateComplaintRequest(Strict):
    customer_id: str
    account_id: Optional[str] = None
    channel: Literal["Phone", "Email", "Branch", "Web"]
    category: Literal["Fee Dispute", "Service Delay", "Transaction Error", "Online Banking",
                      "Card Issue", "Customer Service", "Fraud Claim"]
    complaint_text: str = Field(min_length=10, max_length=2000)
    priority: Literal["Low", "Medium", "High", "Critical"]

class AccountBalance(Out):
    account_id: str
    account_type: str
    status: str
    current_balance: float

class Transaction(Out):
    transaction_id: str
    transaction_type: str
    amount: float
    processed_at: str
    balance_before: Optional[float] = None
    balance_after: Optional[float] = None
    description: Optional[str] = None


class AccountTransactions(Out):
    account_id: str
    transactions: List[Transaction]


class Account(Out):                              # one account in a customer's list (no balance, no number)
    account_id: str
    account_type: str
    status: str


class CustomerAccounts(Out):
    customer_id: str
    accounts: List[Account]


class ComplaintUpdateResult(Out):
    complaint_id: str
    category: str
    priority: Optional[str] = None
    complaint_text: str
    status: str
    audit_id: int


class AssignResult(Out):
    complaint_id: str
    previous_analyst_id: Optional[str] = None
    assigned_analyst_id: str
    audit_id: int


class BalanceUpdateResult(Out):
    account_id: str
    previous_balance: float
    current_balance: float
    transaction_id: str
    audit_id: int


class FeeReversalResult(Out):
    fee_id: str
    account_id: str
    amount_refunded: float
    current_balance: float
    transaction_id: str
    audit_id: int


class DeleteResult(Out):
    complaint_id: str
    previous_status: str
    status: str
    audit_event_id: str
    audit_id: int


class CloseResult(Out):
    complaint_id: str
    previous_status: str
    status: str
    date_closed: str
    closed_by: Optional[str] = None
    audit_event_id: str


class ComplaintQueue(Out):                       # GET /complaints/queue
    complaints: List[ComplaintSummary]


class Note(Out):
    note_id: int
    complaint_id: str
    author_id: str
    note_text: str
    created_at: str


class ComplaintNotes(Out):
    complaint_id: str
    notes: List[Note]


class TimelineEntry(Out):                       # one status change or one note
    type: Literal["status", "note"]
    at: str
    by: Optional[str] = None
    text: str
    old_status: Optional[str] = None
    new_status: Optional[str] = None


class Timeline(Out):
    complaint_id: str
    entries: List[TimelineEntry]


# Sprint 3 requests

class NoteRequest(Strict):
    note_text: str = Field(min_length=1, max_length=2000)

Categories = Literal["Fee Dispute", "Service Delay", "Transaction Error", "Online Banking",
                     "Card Issue", "Customer Service", "Fraud Claim"]
Priorities = Literal["Low", "Medium", "High", "Critical"]


class ComplaintUpdateRequest(Strict):            # PUT replaces all editable fields at once
    category: Categories
    priority: Priorities
    complaint_text: str = Field(min_length=10, max_length=2000)


class AssignRequest(Strict):
    analyst_id: str = Field(pattern=r"^EMP[0-9]{3}$")


class BalanceUpdateRequest(Strict):
    amount: float = Field(description="Positive = credit, negative = debit (CAD)")
    reason: str = Field(min_length=5, max_length=500)


class FeeReversalRequest(Strict):
    reason: str = Field(min_length=5, max_length=500)


class CloseRequest(Strict):
    compensation_cad: float = Field(default=0, ge=0)


# Policy search (Sprint 2: POST /policy/query, contract PolicyQueryRequest / PolicyQueryResponse)

class PolicyQueryFilters(Strict):
    document_type: Optional[List[Literal["Policy", "Playbook", "Guide", "FAQ", "Casebook", "Bulletin"]]] = None
    source_ids: Optional[List[str]] = None
    effective_on: Optional[date] = None          # only versions in force on this date (default today)


class PolicyQueryRequest(Strict):
    query: str = Field(min_length=3, max_length=500)
    top_k: int = Field(default=5, ge=1, le=10)
    filters: PolicyQueryFilters = Field(default_factory=PolicyQueryFilters)
    complaint_id: Optional[str] = Field(default=None, pattern=r"^CP[0-9]{5}$")


class PolicyEvidence(Out):                      # one search result, flat, as in the contract
    evidence_ref: str
    source_id: str
    title: str
    document_type: str
    version: str
    effective_date: str
    access_label: str
    chunk_id: str
    text: str
    score: float


class PolicyQueryResponse(Out):
    query: str
    evidence_status: Literal["sufficient", "insufficient_evidence", "conflicting_evidence"]
    results: List[PolicyEvidence]
    conflicts: List[dict] = []
