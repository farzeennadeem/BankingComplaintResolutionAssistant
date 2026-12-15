"""Workflow routes: start a complaint investigation."""
from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import Literal, Optional

from langgraph.types import Command

from src.domain.errors import ForbiddenRole, InvalidTransition

from fastapi import Depends
from src.api.auth import get_current_user, get_staff_user

router = APIRouter(prefix="/workflow", tags=["Workflow"])


class InvestigateRequest(BaseModel):
    complaint_id: str                      #the only input, user never sees a thread_id


@router.post("/investigate")
async def investigate(body: InvestigateRequest, request: Request, user: dict = Depends(get_staff_user)):
    workflow = request.app.state.workflow  # built once in lifespan
    config = {"configurable": {"thread_id": body.complaint_id}}   # the case is identified by its complaint ID
    case = await workflow.ainvoke({"complaint_id": body.complaint_id, "requested_by": user["user_id"]},
                                  config=config, context={"token": user["token"]})
    return {
        "complaint_id": body.complaint_id,
        "outcome": case.get("outcome", "recommendation_ready"),
        "urgency": case.get("urgency"),
        "missing_info": case.get("missing_info"),
        "recommendation": case.get("recommendation"),
        "error": case.get("error"),
        "needs_approval": case.get("needs_approval"),
        "check_problems": case.get("check_problems"),
    }

class DecisionRequest(BaseModel):
    approved: bool
    reason: str


@router.post("/{complaint_id}/decision")
async def decide(complaint_id: str, body: DecisionRequest, request: Request,
                 user: dict = Depends(get_staff_user)):
    if user["role"] != "Supervisor":                         # only a supervisor decides
        raise ForbiddenRole("Only a Supervisor can approve or reject a fix.")

    workflow = request.app.state.workflow
    config = {"configurable": {"thread_id": complaint_id}}
    paused = await workflow.aget_state(config)              # where is this case right now?
    if "approval" not in (paused.next or ()):                # not waiting at approval -> nothing to decide
        raise InvalidTransition(f"Complaint {complaint_id} is not waiting for approval.")

    decision = {"approved": body.approved, "reason": body.reason, "decided_by": user["user_id"]}
    case = await workflow.ainvoke(Command(resume=decision), config=config, context={"token": user["token"]})      # the approver's token
    return {
        "complaint_id": complaint_id,
        "outcome": case.get("outcome"),
        "approval": case.get("approval"),
        "action_result": case.get("action_result"),   # what the tool said (e.g. INVALID_TRANSITION)
        "error": case.get("error"),
    }

@router.get("/pending")
async def pending_approvals(request: Request, user: dict = Depends(get_staff_user)):
    """Complaints waiting for a supervisor's decision, each with the recommendation to decide on.
    Waiting cases live in workflow memory: after a restart 'waiting' is false and the complaint
    must be investigated again before it can be decided."""
    if user["role"] != "Supervisor":                         # analysts see the status on the complaint instead
        raise ForbiddenRole("Only a Supervisor can see the approval queue.")

    workflow = request.app.state.workflow
    pending = []
    for c in request.app.state.service.get_pending_approval():
        snapshot = await workflow.aget_state({"configurable": {"thread_id": c["complaint_id"]}})
        waiting = "approval" in (snapshot.next or ())
        pending.append({
            "complaint_id": c["complaint_id"], "customer_id": c["customer_id"],
            "category": c["category"], "priority": c.get("priority"), "status": c["status"],
            "assigned_analyst_id": c.get("assigned_analyst_id"), "received_at": c["received_at"],
            "waiting": waiting,
            "urgency": snapshot.values.get("urgency") if waiting else None,
            "recommendation": snapshot.values.get("recommendation") if waiting else None,
        })
    return {"pending": pending}


@router.get("/{complaint_id}/trace")
async def get_trace(complaint_id: str, request: Request, user: dict = Depends(get_staff_user)):
    """Every step the case went through: who did what, in order"""
    config = {"configurable": {"thread_id": complaint_id}}
    snapshot = await request.app.state.workflow.aget_state(config)   # the saved case file
    return {"complaint_id": complaint_id,
            "outcome": snapshot.values.get("outcome"),
            "trace": snapshot.values.get("trace", [])}