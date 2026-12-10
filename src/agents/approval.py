"""
Human approval step (no LLM, a person decides)

"""
from datetime import datetime, timezone

from langgraph.types import interrupt

def approval_node(state):
    """Workflow step: pauses for a supervisor, then records approved / rejected."""

    decision = interrupt({
        "complaint_id": state["complaint_id"],
        "urgency": state.get("urgency"),
        "recommendation": state.get("recommendation"),
    })

    approved = bool(decision.get("approved"))
    return {
        "approval": "approved" if approved else "rejected",
        "outcome": "approved" if approved else "rejected",
        "last_step": "approval",
        "trace": [{"step": "approval", "result": "approved" if approved else "rejected",
                   "decided_by": decision.get("decided_by"), "reason": decision.get("reason"),
                   "at": datetime.now(timezone.utc).isoformat()}],
    }