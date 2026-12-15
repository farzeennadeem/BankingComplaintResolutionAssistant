"""
Keeps the complaint record up to date while the workflow runs (no LLM):
  - its status, which is what the screens show (Open -> In Review -> Pending Approval -> ...)
  - automatic notes, which appear in the timeline (recommendation, decision, action result)
A failure here is logged but never stops the workflow: the trace still records what happened.
"""
from src.data.database_manager import DatabaseManager
from src.logging_config import get_logger
from src.services.complaint_service import ComplaintService

service = ComplaintService(DatabaseManager())


def set_status(complaint_id, target, actor_id, reason):
    """Move the complaint to target (does nothing if it's already there)."""
    try:
        service.set_workflow_status(complaint_id, target, actor_id, reason)
    except Exception as e:
        get_logger().warning(f"workflow status update failed for {complaint_id}: {type(e).__name__}")


def add_note(complaint_id, text, author_id):
    """Add an automatic note, written under the person who triggered that step."""
    try:
        service.add_note(complaint_id, text[:2000], author_id)
    except Exception as e:
        get_logger().warning(f"workflow note failed for {complaint_id}: {type(e).__name__}")


def describe(rec):
    """A recommendation in one readable line, for notes."""
    rec = rec or {}
    parts = [rec.get("action") or "no_action"]
    if rec.get("target_id"):
        parts.append(str(rec["target_id"]))
    if rec.get("amount") is not None:
        parts.append(f"CAD {rec['amount']}")
    cites = f" (cites {', '.join(rec['citations'])})" if rec.get("citations") else ""
    return f"{' '.join(parts)}: {rec.get('reason', '')}{cites}"
