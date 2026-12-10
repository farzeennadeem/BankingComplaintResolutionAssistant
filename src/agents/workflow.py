"""Complaint investigation workflow (LangGraph)

Supervisor architecture: the steps never call each other. After every step,
the supervisor reads the case file and decides which step runs next.
"""

import operator
from typing import Annotated, Optional, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from src.agents.intake import intake_node
from src.agents.investigation_agent import make_investigation_node
from src.agents.grounding_check import grounding_check_node
from src.agents.approval import approval_node
from src.agents.customer_agent import make_action_node

MAX_ATTEMPTS = 2 #infinite loop prevention

class CaseFile(TypedDict, total=False):    #shared states
    #filled in when workflow starts
    complaint_id: str
    requested_by: str   #employee_id

    #filled in by intake.py
    complaint: dict     #complaint record
    evidence: dict      #customer, accounts, transactions
    missing_info: list
    urgency: str

    #filled by LLM
    recommendation: dict #proposed actions, reasoning and citations 
    policy_refs_seen: list #every evidence ref the policy search actually returned
    attempts: int           #how many times investigation has ran

    #filled by grounding_check.py
    check_passed: bool
    check_problems: list
    needs_approval: bool

    #filled by human approval step
    approval: Optional[str]

    #filled by complaint agent (action step)
    action_result: dict

    # traceability
    last_step: str
    outcome: str                       #final result: done / needs_info / rejected / failed_safe
    error: Optional[str]
    trace: Annotated[list, operator.add]   #every step adds an entry, never replaced


def supervisor(state: CaseFile) -> str:
    """Read the case file and return the name of the next step (or END)."""
    if state.get("error"):
        return END

    last = state.get("last_step")

    if last == "intake":
        return END if state.get("missing_info") else "investigation"

    if last == "investigation":
        return "check"

    if last == "check":
        if not state.get("check_passed"):
            if state.get("attempts", 0) < MAX_ATTEMPTS:
                return "investigation"           
            return END                           
        return "approval" if state.get("needs_approval") else "action"

    if last == "approval":
        return "action" if state.get("approval") == "approved" else END

    return END


def build_workflow(investigation_agent, action_agent):
    """Put the steps into a LangGraph graph. Called once at startup (lifespan)."""
    graph = StateGraph(CaseFile)

    # nodes
    graph.add_node("intake", intake_node)
    graph.add_node("investigation", make_investigation_node(investigation_agent))
    graph.add_node("check", grounding_check_node)
    graph.add_node("approval", approval_node)
    graph.add_node("action", make_action_node(action_agent))

    # edges
    graph.add_edge(START, "intake")
    graph.add_conditional_edges("intake", supervisor, ["investigation", END])
    graph.add_conditional_edges("investigation", supervisor, ["check", END])
    graph.add_conditional_edges("check", supervisor, {
        "investigation": "investigation", 
        "approval": "approval",             
        "action": "action",
        END: END,
    })
    graph.add_conditional_edges("approval", supervisor, {
    "action": "action",
    END: END,                           
    })
    graph.add_edge("action", END)

    return graph.compile(checkpointer=InMemorySaver())