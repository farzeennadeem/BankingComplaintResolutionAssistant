"""Intake step (no LLM)

Loads the complaint and its evidence, checks nothing essential is missing,
and works out urgency with the spec's fixed rules (BR-001 to BR-005).
"""

import re
from datetime import datetime, timezone

from src.data.database_manager import DatabaseManager
from src.domain.errors import DomainError
from src.services.complaint_service import ComplaintService

service = ComplaintService(DatabaseManager())       #calls service directly, no MCP needed

CRITICAL_WORDS = ["safety", "takeover", "taken over", "hacked", "locked out",
                  "can't access", "cannot access", "unable to access", "repeated unauthorised",
                  "repeated unauthorized"]
FRAUD_WORDS = ["fraud", "unauthorised", "unauthorized", "did not make",
               "don't recognise", "don't recognize"]

def find_amount(text):
    """First money amount in text"""
    match = re.search(r"[$£]\s?([\d,]+(?:\.\d{1,2})?)", text)
    return float(match.group(1).replace(",", "")) if match else None    #e.g. '$2,750' -> 2750.0

def work_out_urgency(text, amount):
    """The spec's urgency rules, BR-001 to BR-004"""
    text = text.lower()
    if any(word in text for word in CRITICAL_WORDS):
        return "Critical"
    fraud = any(word in text for word in FRAUD_WORDS)
    if amount is None:
        return "High" if fraud else "Standard"     # no amount: fraud goes to a human check
    if amount >= 2500 or (amount >= 1000 and fraud):
        return "High"
    if amount >= 500:
        return "Medium"
    return "Needs review" if fraud else "Standard"

def intake_node(state):
    """Workflow step: fills in complaint, evidence, missing_info and urgency"""
    complaint_id = state["complaint_id"]
    try:
        complaint = service.get_complaint(complaint_id)
        customer = service.get_customer(complaint["customer_id"])
        accounts = service.get_accounts(complaint["customer_id"])["accounts"]
        transactions = []
        if complaint.get("account_id"):
            transactions = service.get_transactions(complaint["account_id"])["transactions"]
    except DomainError as e:                                 #e.g. NOT_FOUND
        return _failed(f"{e.code}: {e.message}")
    except Exception as e:                                   #e.g. database down
        return _failed(f"DEPENDENCY_UNAVAILABLE: {type(e).__name__}")

    text = complaint.get("complaint_text") or ""
    missing = []                                 #BR-005: never guess what is missing
    if not complaint.get("account_id"):
        missing.append("which account is affected")
    if not text.strip():
        missing.append("a description of the problem")

    amount = find_amount(text)
    urgency = work_out_urgency(text, amount)

    result = {
        "complaint": {k: complaint.get(k) for k in
                      ("complaint_id", "customer_id", "account_id", "category",
                       "status", "priority", "complaint_text")},    # safe fields only, no email, phone, balance etc since LLM does not need to see this
        "evidence": {
            "customer": {k: customer[k] for k in ("customer_id", "first_name", "last_name", "segment")},
            "accounts": [{k: a[k] for k in ("account_id", "account_type", "status")} for a in accounts],
            "transactions": transactions,
            "amount_stated": amount,
        },
        "missing_info": missing,
        "urgency": urgency,
        "attempts": 0,        # a fresh investigation starts at attempt 0, case is saved under complaint_id so LG can resume it later if needed and attempts would carry over
        "last_step": "intake",
        "trace": [_trace("ok" if not missing else "needs_info",
                         urgency=urgency, missing=missing)],
    }
    if missing: #if NOT empty
        result["outcome"] = "needs_info"
    return result


def _failed(error):
    """Recovery path: the supervisor sees 'error' and ends the case safely"""
    return {"error": error, "outcome": "failed_safe", "last_step": "intake",
            "trace": [_trace("failed", error=error)]}


def _trace(result, **details):
    """One entry for the case file's trace (never replaced)"""
    return {"step": "intake", "result": result,
            "at": datetime.now(timezone.utc).isoformat(), **details}