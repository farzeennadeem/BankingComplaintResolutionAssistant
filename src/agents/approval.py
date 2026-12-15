"""
Human approval step (no LLM, a person decides)

"""
from datetime import datetime, timezone

from langgraph.types import interrupt

from src.agents.case_updates import add_note, set_status

def approval_node(state):
    """Workflow step: pauses for a supervisor, then records approved / rejected."""
    complaint_id = state["complaint_id"]
    status_before = (state.get("complaint") or {}).get("status") or "In Review"
    if status_before == "Pending Approval":     # re-investigated after a restart: return it to In Review
        status_before = "In Review"

    # Runs again when the graph resumes, so it must be safe to repeat: set_status does nothing
    # if the complaint is already Pending Approval.
    set_status(complaint_id, "Pending Approval", state.get("requested_by"), "Waiting for supervisor approval")

    decision = interrupt({
        "complaint_id": state["complaint_id"],
        "urgency": state.get("urgency"),
        "recommendation": state.get("recommendation"),
    })

    approved = bool(decision.get("approved"))
    word = "Approved" if approved else "Rejected"
    # back to where it was, so the action runs from a normal status (Pending Approval can't be closed)
    set_status(complaint_id, status_before, decision.get("decided_by"), f"{word} by supervisor")
    add_note(complaint_id, f"{word} by {decision.get('decided_by')}: {decision.get('reason')}",
             decision.get("decided_by"))
    return {
        "decided_by": decision.get("decided_by"),
        "approval": "approved" if approved else "rejected",
        "outcome": "approved" if approved else "rejected",
        "last_step": "approval",
        "trace": [{"step": "approval", "result": "approved" if approved else "rejected",
                   "decided_by": decision.get("decided_by"), "reason": decision.get("reason"),
                   "at": datetime.now(timezone.utc).isoformat()}],
    }