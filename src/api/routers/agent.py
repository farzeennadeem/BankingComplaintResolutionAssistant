import uuid
from typing import Optional

from fastapi import APIRouter, Request
from pydantic import BaseModel

from src.agents.customer_agent import ask_customer_agent
from src.agents.policy_agent import ask_policy_agent

router = APIRouter(prefix="/agent", tags=["Agent"])

class AgentRequest(BaseModel):      # what the caller sends
    message: str
    thread_id: Optional[str] = None


class AgentResponse(BaseModel):     # what we send back
    reply: str
    thread_id: str

@router.post("/customers", response_model=AgentResponse)
async def ask(body: AgentRequest, request: Request):
    thread_id = body.thread_id or str(uuid.uuid4())
    agent = request.app.state.customer_agent
    reply = await ask_customer_agent(agent, body.message, thread_id)
    return {"reply": reply, "thread_id": thread_id}

@router.post("/policy", response_model=AgentResponse)
async def ask_policy(body: AgentRequest, request: Request):
    thread_id = body.thread_id or str(uuid.uuid4())
    agent = request.app.state.policy_agent                    # built once in lifespan
    reply = await ask_policy_agent(agent, body.message, thread_id)
    return {"reply": reply, "thread_id": thread_id}