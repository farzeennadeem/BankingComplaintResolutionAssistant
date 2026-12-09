"""
Investigation agent (LLM): gathers evidence and policy, then recommends ONE action with citations.
Read-only: it can look things up but cannot change anything
"""
import json
import os
import re
from datetime import datetime, timezone
from typing import Literal, Optional

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

load_dotenv()

#only lookups + policy search, never a tool that changes data
READ_ONLY_TOOLS = {"get_customer", "get_customer_accounts", "get_customer_complaints", "get_complaint",
                   "get_account_balance", "get_account_transactions", "search_policy"}

class Recommendation(BaseModel):
    """The output structure agent must answer in"""
    action: Literal["reverse_fee", "adjust_balance", "close_complaint", "escalate",
                    "update_complaint", "no_action"]
    target_id: Optional[str] = Field(None, description="ID the action applies to, e.g. FEE001, ACC001 or CMP001")
    amount: Optional[float] = Field(None, description="CAD; for refunds, balance adjustments or compensation")
    reason: str = Field(description="Why, in two or three sentences, referring to the evidence")
    citations: list[str] = Field(default_factory=list, description="evidence_ref values from search_policy that support this")

model = ChatGoogleGenerativeAI(
    model=os.getenv("GEMINI_MODEL"),
    google_api_key=os.getenv("AI_API_KEY"),
)

SYSTEM_PROMPT = (
    "You investigate bank complaints for analysts. You can only read data. "
    "The complaint and its evidence are already in the message: do not look them up again unless something you need is missing. "
    "Search policy at most 3 times, using plain words about the problem (e.g. 'overdraft fee refund'), never document IDs. Then stop searching and answer. "
    "Recommend exactly ONE action. Cite the evidence_ref values exactly as search_policy returned them. "
    "Never invent IDs, amounts or policy references. If the evidence is not enough, recommend no_action and say what is missing. "
    "Actions: reverse_fee (target_id = fee ID), adjust_balance (target_id = account ID, amount: + credit / - debit), "
    "close_complaint (target_id = complaint ID, amount = compensation if any), escalate (target_id = complaint ID), "
    "update_complaint (target_id = complaint ID), no_action."
)

def build_investigation_agent(tools):
    """Build the agent with only the read-only tools"""
    allowed = [t for t in tools if t.name in READ_ONLY_TOOLS]
    return create_agent(
        model=model,
        tools=allowed,
        system_prompt=SYSTEM_PROMPT,
        response_format=Recommendation,  # forces the answer into the Recommendation shape
    )

def make_investigation_node(agent):
    """Wrap the agent as a workflow step (the agent is built once in lifespan and passed in)"""
    async def investigation_node(state): #can wait for agent's model and tool calls without blocking other async steps
        attempts = state.get("attempts", 0) + 1
        try:        #runs investigation agent
            result = await agent.ainvoke(       #await means this step can pause while the agent calls tools over HTTP
                {"messages": [{"role": "user", "content": _brief(state)}]},
                config={"recursion_limit": 20},  # caps the agent's own tool loop
            )
        except Exception as e:  # Gemini or a tool failed, or the loop ran too long
            error = f"INVESTIGATION_FAILED: {type(e).__name__}"
            return {"error": error, "outcome": "failed_safe", "attempts": attempts,
                    "last_step": "investigation", "trace": [_trace("failed", error=error)]}

        recommendation = result["structured_response"].model_dump()
        refs_seen = _policy_refs(result["messages"])
        tools_used = [m.name for m in result["messages"] if m.type == "tool"]
        return {
            "recommendation": recommendation,
            "policy_refs_seen": refs_seen,
            "attempts": attempts,
            "last_step": "investigation",
            "trace": [_trace("ok", attempt=attempts, tools_used=tools_used,
                             action=recommendation["action"], citations=recommendation["citations"])],
        }
    return investigation_node

def _brief(state):
    """The message the agent receives: the case so far, plus the check's problems on a retry."""
    brief = (f"Investigate complaint {state['complaint_id']}.\n"
             f"Urgency: {state.get('urgency')}\n"
             f"Complaint: {json.dumps(state.get('complaint'), default=str)}\n"
             f"Evidence: {json.dumps(state.get('evidence'), default=str)}")
    if state.get("check_problems"):
        brief += ("\nYour previous recommendation failed the check: "
                  f"{'; '.join(state['check_problems'])}. Fix this.")
    return brief


def _policy_refs(messages):
    """Every evidence_ref that search_policy actually returned in this run (the check compares against these)"""
    refs = []
    for m in messages:
        if m.type == "tool" and m.name == "search_policy":
            content = m.content
            if isinstance(content, list):  # MCP results can come back as a list of text blocks
                content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
            refs += re.findall(r'"evidence_ref":\s*"([^"]+)"', str(content))
    return sorted(set(refs))


def _trace(result, **details):
    return {"step": "investigation", "result": result,
            "at": datetime.now(timezone.utc).isoformat(), **details}