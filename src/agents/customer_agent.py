"""Customer agent: model + memory + tools from the MCP server, put together by LangChain."""
import os
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.runtime import get_runtime

from src.agents.case_updates import add_note

load_dotenv()

model = ChatGoogleGenerativeAI(  # creates LLM to generate responses
    model=os.getenv("GEMINI_MODEL"),
    google_api_key=os.getenv("AI_API_KEY"),
)

checkpointer = InMemorySaver()  # short-term conversation memory

# tools the customer agent may use when the supervisor asks it for facts
CUSTOMER_READ_TOOLS = {"get_customer", "get_customer_accounts", "get_customer_complaints",
                       "get_complaint", "get_account_balance", "get_account_transactions"}

SYSTEM_PROMPT = (
    "You help bank complaint analysts and supervisors investigate and manage complaints, "
    "customers, accounts and fees. "
    "Use the tools for every fact and every change; never answer from memory or guess an ID "
    "(customers look like CUS001, accounts ACC001, complaints CMP001, fees FEE001, employees EMP001). "
    "Before any change (create, update, assign, status change, close, balance adjustment, "
    "fee reversal, delete), make sure you have a clear reason from the user; if not, ask for one. "
    "After a change, confirm exactly what changed. "
    "If a tool returns an error such as NOT_FOUND, FORBIDDEN_ROLE or APPROVAL_REQUIRED, "
    "tell the user plainly and do not try to work around it.")

def build_agent(tools):         #agent can't be built when the file is imported anymore as tools have to be fetched from the server first
    """Build the agent from tools fetched from the MCP server."""
    return create_agent(  # LangChain builds the agent loop
        model=model,
        tools=tools,  # MCP tools, not hard-coded
        checkpointer=checkpointer,
        system_prompt=SYSTEM_PROMPT,
    )

# a logged-in customer's chatbot: only their own read tools + raising a complaint (least privilege)
SELF_SERVICE_TOOLS = CUSTOMER_READ_TOOLS | {"create_complaint"}

SELF_SERVICE_PROMPT = (
    "You help a bank customer with their own accounts and complaints. "
    "Their customer ID is given at the start of each message: only ever use that ID, never another customer's. "
    "You can look up their details, accounts, balances, transactions and complaints, and raise a new complaint. "
    "To raise a complaint, make sure you know which account it is about and what happened; ask if unsure. "
    "Use the tools for every fact; never guess. You cannot change balances, reverse fees or close complaints: "
    "if asked, explain that a member of staff will review their complaint.")


def build_self_service_agent(tools):
    """The customer-facing chatbot: same model and memory, but only the self-service tools."""
    return create_agent(
        model=model,
        tools=[t for t in tools if t.name in SELF_SERVICE_TOOLS],
        checkpointer=checkpointer,
        system_prompt=SELF_SERVICE_PROMPT,
    )


async def ask_customer_agent(agent, message: str, thread_id: str, token: str) -> str:
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": message}]},
        config={"configurable": {"thread_id": thread_id}},
        context={"token": token},                       # travels with the call; the model never sees it
    )
    return result["messages"][-1].text

# which complaints-server tool carries out each recommended action
TOOL_FOR_ACTION = {
    "reverse_fee": "reverse_fee",
    "adjust_balance": "update_account_balance",
    "close_complaint": "close_complaint",
    "escalate": "change_status",
    "update_complaint": "update_complaint",
}

def make_action_node(agent):
    """Wrap the complaint agent as the workflow's action step."""

    async def action_node(state):
        update = await _act(state)
        author = state.get("decided_by") or state.get("requested_by")      # approver, or who started it
        detail = update.get("error") or update.get("action_result")
        add_note(state["complaint_id"], f"Action {update['outcome']}: {detail}", author)
        return update

    async def _act(state):
        rec = state.get("recommendation") or {}
        action = rec.get("action")

        if action in (None, "no_action"):                      # nothing to carry out
            return _action_result("done", {"note": "no action recommended"})

        expected_tool = TOOL_FOR_ACTION[action]
        instruction = (
            f"Carry out exactly this approved action for complaint {state['complaint_id']} "
            f"using the {expected_tool} tool. "
            f"Action: {action}. Target: {rec.get('target_id')}. Amount: {rec.get('amount')}. "
            f"Reason: {rec.get('reason')} "
            "Do not change any value and do not take any other action. "
            "If action is escalate, set target_status to Escalated. Report the tool's result."
        )
        try:
            result = await agent.ainvoke(
                {"messages": [{"role": "user", "content": instruction}]},
                config={"configurable": {"thread_id": f"action-{uuid.uuid4()}"},
                        "recursion_limit": 10},
                context=get_runtime().context,          # the approving supervisor's token
            )
        except Exception as e:
            return _action_result("failed_safe", error=f"ACTION_FAILED: {type(e).__name__}")

        # code checks the agent did what it was told
        calls = [m for m in result["messages"] if m.type == "tool" and m.name == expected_tool]
        if not calls:
            return _action_result("failed_safe", error=f"ACTION_NOT_TAKEN: {expected_tool} was never called")
        output = _text(calls[-1].content)
        if '"error"' in output:
            return _action_result("action_failed", {"tool": expected_tool, "result": output})
        return _action_result("done", {"tool": expected_tool, "result": output})

    return action_node


def _text(content):
    """MCP tool results can be a list of text blocks; join them into one string"""
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict))
    return str(content)


def _action_result(outcome, action_result=None, error=None):
    update = {"outcome": outcome, "action_result": action_result or {}, "last_step": "action",
              "trace": [{"step": "action", "result": outcome, "detail": action_result, "error": error,
                         "at": datetime.now(timezone.utc).isoformat()}]}
    if error:
        update["error"] = error
    return update