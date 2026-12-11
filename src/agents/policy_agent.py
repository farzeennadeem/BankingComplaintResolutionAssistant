"""Policy agent: answers policy questions using only the policy MCP server's tool."""
import os
import re

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver

load_dotenv()

model = ChatGoogleGenerativeAI(
    model=os.getenv("GEMINI_MODEL"),
    google_api_key=os.getenv("AI_API_KEY"),
)

checkpointer = InMemorySaver()  # own memory, separate from the customer agent so the two agents' memories never mix

SYSTEM_PROMPT = ("You answer questions about bank policy for complaint analysts. "
                 "Only answer from passages returned by the search_policy tool. "
                 "Always cite the evidence_ref of each passage you use. "
                 "If no relevant passage is found, say so. Never invent policy.")

def build_policy_agent(tools):
    """Build the policy agent from the policy server's tools."""
    return create_agent(
        model=model,
        tools=tools,
        checkpointer=checkpointer,
        system_prompt=SYSTEM_PROMPT,
    )

async def ask_policy_agent(agent, message: str, token: str,thread_id: str) -> str:
    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": message}]},
        config={"configurable": {"thread_id": thread_id}},
        context={"token": token},                       
    )
    return result["messages"][-1].text

def policy_refs(messages):
    """Every evidence_ref that search_policy actually returned in this run."""
    refs = []
    for m in messages:
        if m.type == "tool" and m.name == "search_policy":
            content = m.content
            if isinstance(content, list):          # MCP results can be a list of text blocks
                content = " ".join(b.get("text", "") for b in content if isinstance(b, dict))
            refs += re.findall(r'"evidence_ref":\s*"([^"]+)"', str(content))
    return sorted(set(refs))