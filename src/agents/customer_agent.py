import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver

from src.data.database_manager import DatabaseManager
from src.domain.errors import DomainError 
from src.services.complaint_service import ComplaintService

load_dotenv()

service = ComplaintService(DatabaseManager())

@tool   # turns function into agent tool
def get_customer_tool(customer_id: str) -> dict:
    """ Get customer info by ID """ #NEEDS DOCSTRING TO DESCRIBE OR ELSE GIVES ERROR
    try:
        c = service.get_customer(customer_id)
        return {"customer_id": c["customer_id"], "first_name": c["first_name"], "last_name": c["last_name"], "segment": c["segment"]}
    except DomainError as e:
        return {"error": e.code, "message": e.message}

@tool
def get_customer_accounts(customer_id: str) -> dict:
    """List a customer's accounts (ID, type, status). customer_id looks like CUS001."""
    try:
        result = service.get_accounts(customer_id)
        accounts = [{"account_id": a["account_id"], "account_type": a["account_type"],
                     "status": a["status"]} for a in result["accounts"]]
        return {"customer_id": customer_id, "accounts": accounts}
    except DomainError as e:
            return {"error": e.code, "message": e.message}

@tool
def get_customer_complaints(customer_id: str) -> dict:
     """List all complaints for a customer. customer_id looks like CUS001"""
     try:
          return service.get_customer_complaints(customer_id)
     except DomainError as e:
          return {"error": e.code, "message": e.message}

model = ChatGoogleGenerativeAI(     #creates LLM model to generate responses
     model=os.getenv("GEMINI_MODEL"),
     google_api_key=os.getenv("AI_API_KEY"),
)

checkpointer = InMemorySaver() #short-term conversation memory

agent = create_agent(   #LangChain builds the agent loop
     model=model,
     tools=[get_customer_tool, get_customer_accounts, get_customer_complaints], #what it can call/do
     checkpointer=checkpointer,
     system_prompt=("You help bank analysts look up customers. Only answer using the tools. If a tool returns an error, say so. Never guess an ID."), #agent rules
)

def ask_customer_agent(message: str, thread_id: str) -> str:
     result = agent.invoke( # starts call to LC agent where model picks a tool -> LC runs it -> result back to model -> repeat until final answer
          {"messages": [{"role": "user", "content": message}]},
          config={"configurable": {"thread_id": thread_id}}, #which conversation to load/save in memory
     )
     return result["messages"][-1].text #'-1' means last (latest) message in the thread list

# to run from cli without calling APIs, 'python -m src.agents.customer_agent'
if __name__ == "__main__":
    print("Customer agent. Type 'exit' to quit.")
    while True:
        question = input("\nYou: ")
        if question.lower() == "exit":
            break
        print("Agent:", ask_customer_agent(question, "cli"))