from fastapi import APIRouter
from pydantic import BaseModel
import uuid
from typing import Optional

from src.agents.customer_agent import ask_customer_agent

router = APIRouter(prefix="/agent", tags=["Agent"])

class AgentRequest(BaseModel):      # what the caller sends
    message: str
    thread_id: Optional[str] = None


class AgentResponse(BaseModel):     # what we send back
    reply: str
    thread_id: str

@router.post("/customers", response_model=AgentResponse)
def ask(body: AgentRequest):
    thread_id = body.thread_id or str(uuid.uuid4())
    reply = ask_customer_agent(body.message, thread_id)
    return {"reply": reply, "thread_id": thread_id}