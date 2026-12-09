"""Customer agent: model + memory + tools from the MCP server, put together by LangChain."""
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()

model = ChatGoogleGenerativeAI(  # creates LLM to generate responses
    model=os.getenv("GEMINI_MODEL"),
    google_api_key=os.getenv("AI_API_KEY"),
)

checkpointer = InMemorySaver()  # short-term conversation memory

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

async def ask_customer_agent(agent, message: str, thread_id: str) -> str:
    result = await agent.ainvoke(  # async: MCP tools are called over HTTP
        {"messages": [{"role": "user", "content": message}]},
        config={"configurable": {"thread_id": thread_id}},  # which conversation to load/save
    )
    return result["messages"][-1].text  #'-1' means last (latest) message in the thread list