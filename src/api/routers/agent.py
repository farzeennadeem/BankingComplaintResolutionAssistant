"""Chat routes: one conversation per logged-in user, so no thread_id is ever shown."""
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from src.agents.customer_agent import ask_customer_agent
from src.agents.policy_agent import ask_policy_agent
from src.api.auth import get_current_user, get_staff_user

router = APIRouter(prefix="/agent", tags=["Agent"])


class AgentRequest(BaseModel):      # what the caller sends: just the message
    message: str


class AgentResponse(BaseModel):     # what we send back: just the reply
    reply: str


@router.post("/customers", response_model=AgentResponse)
async def ask(body: AgentRequest, request: Request, user: dict = Depends(get_current_user)):
    thread_id = f"customers-{user['user_id']}"          # memory belongs to the logged-in user
    if user["role"] == "Customer":                       # tools by role: customers get the self-service agent
        agent = request.app.state.self_service_agent
        message = f"(Logged-in customer: {user['user_id']}) {body.message}"
    else:
        agent = request.app.state.customer_agent
        message = body.message
    reply = await ask_customer_agent(agent, message, thread_id, user["token"])
    return {"reply": reply}


@router.post("/policy", response_model=AgentResponse)
async def ask_policy(body: AgentRequest, request: Request, user: dict = Depends(get_staff_user)):
    thread_id = f"policy-{user['user_id']}"             # staff only: policy is internal
    reply = await ask_policy_agent(request.app.state.policy_agent, body.message, thread_id, user["token"])
    return {"reply": reply}