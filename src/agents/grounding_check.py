"""
Grounding check (no LLM)

Checks the investigation agent's recommendation before anyone acts on it:
every citation must be real, and the IDs and amounts must make sense.
Also decides whether the action is sensitive and needs a supervisor's approval.
"""

import re
from datetime import datetime, timezone

SENSITIVE_ACTIONS = {"reverse_fee", "adjust_balance", "escalate"}   # money or escalation

def grounding_check_node(state):
    """Workflow step: fills in check_passed, check_problems and needs_approval"""
    rec = state.get("recommendation") or {}
    action = rec.get("action")
    seen = set(state.get("policy_refs_seen") or [])
    problems = []

    # 1. Grounding: every citation must have come from search_policy in this run
    citations = rec.get("citations") or []
    if action != "no_action" and not citations:
        problems.append("no policy was cited for recommended action")
    for ref in citations:
        if ref not in seen:             #made up
            problems.append(f"{ref} was never returned by search policy")

    # 2. target ID and amount must fit the action
    target = rec.get("target_id")
    if action in ("close_complaint", "escalate", "update_complaint") and target != state["complaint_id"]:
        problems.append(f"{action} must target {state['complaint_id']}, not {target}")

    if action == "adjust_balance":
        own_accounts = [a["account_id"] for a in (state.get("evidence") or {}).get("accounts", [])]
        if target not in own_accounts:
            problems.append(f"{target} is not one of this customer's accounts")     #never move money on someone else's account
        if not rec.get("amount"):               #none or 0
            problems.append("adjust_balance needs a non-zero amount")

    if action == "reverse_fee" and not re.fullmatch(r"FEE\d{3}", target or ""):
        problems.append(f"{target} is not a valid fee ID")

    status = str((state.get("complaint") or {}).get("status", "")).upper()
    if action == "escalate" and status == "ESCALATED":
        problems.append("the complaint is already Escalated")
    if action == "close_complaint" and status in ("CLOSED", "DELETED"):
        problems.append(f"the complaint is already {status.title()}")

    # 3. Does a person need to approve it?
    compensation = action == "close_complaint" and (rec.get("amount") or 0) > 0
    high_urgency = state.get("urgency") in ("Critical", "High")
    needs_approval = action != "no_action" and (action in SENSITIVE_ACTIONS or compensation or high_urgency)

    passed = not problems
    if passed:
        outcome = "awaiting_approval" if needs_approval else "ready_to_act"
    else:
        outcome = "failed_check"        #overwritten if a retry passes

    return {
        "check_passed": passed,
        "check_problems": problems,
        "needs_approval": needs_approval,
        "outcome": outcome,
        "last_step": "check",
        "trace": [{"step": "check", "result": "passed" if passed else "failed",
                   "problems": problems, "needs_approval": needs_approval,
                   "at": datetime.now(timezone.utc).isoformat()}],
    }