"""Workflow routes: start a complaint investigation."""
from fastapi import APIRouter, Request
from pydantic import BaseModel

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
    }