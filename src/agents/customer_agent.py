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

SYSTEM_PROMPT = ("You help bank analysts look up customers. Only answer using the tools. "
                 "If a tool returns an error, say so. Never guess an ID.")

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