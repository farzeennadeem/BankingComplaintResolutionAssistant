"""
Supervisor agent (LLM): coordinates the investigation.
It has no database or policy tools of its own. It delegates to two specialist agents
(customer agent = facts, policy agent = policy) and combines their answers into one Recommendation.
"""
import json
import os
import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.runtime import get_runtime
from pydantic import BaseModel, Field

from src.agents.policy_agent import policy_refs
from src.agents.case_updates import add_note, describe

load_dotenv()


class Recommendation(BaseModel):
    """The output structure the supervisor must answer in"""
    action: Literal["reverse_fee", "adjust_balance", "close_complaint", "escalate",
                    "update_complaint", "no_action"]
    target_id: Optional[str] = Field(None, description="ID the action applies to, e.g. FEE001, ACC001 or CMP001")
    amount: Optional[float] = Field(None, description="CAD; for refunds, balance adjustments or compensation")
    reason: str = Field(description="Why, in two or three sentences, referring to the evidence")
    citations: list[str] = Field(default_factory=list,
                                 description="evidence_refs returned by ask_policy_agent that support this")


model = ChatGoogleGenerativeAI(
    model=os.getenv("GEMINI_MODEL"),
    google_api_key=os.getenv("AI_API_KEY"),
)

SYSTEM_PROMPT = (
    "You supervise a complaint investigation team. You never look anything up yourself: "
    "you delegate to two specialist agents and combine their answers. "
    "ask_customer_agent: facts about customers, accounts, transactions, fees and complaints. "
    "ask_policy_agent: what bank policy says. "
    "The complaint and its evidence are already in the message, so only ask the customer agent for facts that are missing. "
    "Always ask the policy agent at least once, in plain words about the problem. "
    "Ask each agent at most 3 questions, then answer. "
    "Recommend exactly ONE action. Cite only evidence_refs that ask_policy_agent returned. "
    "Never invent IDs, amounts or policy references. If the evidence is not enough, recommend no_action and say what is missing. "
    "Actions: reverse_fee (target_id = fee ID), adjust_balance (target_id = account ID, amount: + credit / - debit), "
    "close_complaint (target_id = complaint ID, amount = compensation if any), escalate (target_id = complaint ID), "
    "update_complaint (target_id = complaint ID), no_action."
)


async def _ask(agent, question):
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": question}]},
        config={"configurable": {"thread_id": f"sub-{uuid.uuid4()}"}, "recursion_limit": 12},
        context=get_runtime().context,                  # hand the caller's token on to the specialist
    )
    return result["messages"]


def make_specialist_tools(customer_agent, policy_agent):
    """Wrap the two specialist agents as tools the supervisor can call (agents as tools)."""

    @tool("ask_customer_agent")
    async def ask_customer(question: str) -> str:
        """Ask the customer specialist for facts about customers, accounts, transactions, fees or complaints.
        Include the IDs, e.g. 'List the recent transactions on ACC009'."""
        try:
            messages = await _ask(customer_agent, question)
            return messages[-1].text
        except Exception as e:                 # a specialist failing doesn't crash the supervisor
            return f"error: the customer agent failed ({type(e).__name__})"

    @tool("ask_policy_agent")
    async def ask_policy(question: str) -> str:
        """Ask the policy specialist what bank policy says about a problem.
        Returns its answer and the evidence_refs it found."""
        try:
            messages = await _ask(policy_agent, question)
            return json.dumps({"answer": messages[-1].text, "evidence_refs": policy_refs(messages)})
        except Exception as e:
            return json.dumps({"error": f"the policy agent failed ({type(e).__name__})", "evidence_refs": []})

    return [ask_customer, ask_policy]


def build_supervisor_agent(customer_agent, policy_agent):
    """The supervisor's only tools are the two specialist agents."""
    return create_agent(
        model=model,
        tools=make_specialist_tools(customer_agent, policy_agent),
        system_prompt=SYSTEM_PROMPT,
        response_format=Recommendation,
    )


def make_investigation_node(agent):
    """Wrap the supervisor agent as the workflow's investigation step."""
    async def investigation_node(state):
        attempts = state.get("attempts", 0) + 1
        try:
            result = await agent.ainvoke(
                {"messages": [{"role": "user", "content": _brief(state)}]},
                config={"recursion_limit": 20},
                context=get_runtime().context,
            )
        except Exception as e:
            error = f"INVESTIGATION_FAILED: {type(e).__name__}"
            return {"error": error, "outcome": "failed_safe", "attempts": attempts,
                    "last_step": "investigation", "trace": [_trace("failed", error=error)]}

        recommendation = result["structured_response"].model_dump()
        agents_asked = [m.name for m in result["messages"] if m.type == "tool"]   # who it delegated to
        add_note(state["complaint_id"], f"Recommendation (attempt {attempts}): {describe(recommendation)}",
                 state.get("requested_by"))
        return {
            "recommendation": recommendation,
            "policy_refs_seen": _refs_from_policy_agent(result["messages"]),
            "attempts": attempts,
            "last_step": "investigation",
            "trace": [_trace("ok", attempt=attempts, agents_asked=agents_asked,
                             action=recommendation["action"], citations=recommendation["citations"])],
        }
    return investigation_node


def _brief(state):
    """The message the supervisor receives: the case so far, plus the check's problems on a retry."""
    brief = (f"Investigate complaint {state['complaint_id']}.\n"
             f"Urgency: {state.get('urgency')}\n"
             f"Complaint: {json.dumps(state.get('complaint'), default=str)}\n"
             f"Evidence: {json.dumps(state.get('evidence'), default=str)}")
    if state.get("check_problems"):
        brief += ("\nYour previous recommendation failed the check: "
                  f"{'; '.join(state['check_problems'])}. Fix this.")
    return brief


def _refs_from_policy_agent(messages):
    """evidence_refs the policy agent really returned (grounding check compares citations to these)"""
    refs = []
    for m in messages:
        if m.type == "tool" and m.name == "ask_policy_agent":
            try:
                refs += json.loads(str(m.content)).get("evidence_refs", [])
            except ValueError:
                pass
    return sorted(set(refs))


def _trace(result, **details):
    return {"step": "investigation", "result": result,
            "at": datetime.now(timezone.utc).isoformat(), **details}