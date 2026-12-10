"""Workflow routes: start a complaint investigation."""
from fastapi import APIRouter, Request
from pydantic import BaseModel
from typing import Literal, Optional

from fastapi import Header
from langgraph.types import Command

from src.domain.errors import ForbiddenRole, InvalidTransition

router = APIRouter(prefix="/workflow", tags=["Workflow"])


class InvestigateRequest(BaseModel):
    complaint_id: str                      # the only input: the user never sees a thread_id


@router.post("/investigate")
async def investigate(body: InvestigateRequest, request: Request):
    workflow = request.app.state.workflow  # built once in lifespan
    config = {"configurable": {"thread_id": body.complaint_id}}   # the case is identified by its complaint ID
    case = await workflow.ainvoke({"complaint_id": body.complaint_id}, config=config)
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
                 x_actor_role: Literal["Analyst", "Supervisor"] = Header(),
                 x_actor_id: Optional[str] = Header(default=None)):
    if x_actor_role != "Supervisor":                         # only a supervisor decides (JWT replaces this header later)
        raise ForbiddenRole("Only a Supervisor can approve or reject a fix.")

    workflow = request.app.state.workflow
    config = {"configurable": {"thread_id": complaint_id}}
    paused = await workflow.aget_state(config)              # where is this case right now?
    if "approval" not in (paused.next or ()):                # not waiting at approval -> nothing to decide
        raise InvalidTransition(f"Complaint {complaint_id} is not waiting for approval.")

    decision = {"approved": body.approved, "reason": body.reason, "decided_by": x_actor_id}
    case = await workflow.ainvoke(Command(resume=decision), config=config)   # wake the graph up with the decision
    return {
        "complaint_id": complaint_id,
        "outcome": case.get("outcome"),
        "approval": case.get("approval"),
        "action_result": case.get("action_result"),   # what the tool said (e.g. INVALID_TRANSITION)
        "error": case.get("error"),
    }