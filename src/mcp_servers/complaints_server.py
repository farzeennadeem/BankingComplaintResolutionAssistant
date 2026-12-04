from mcp.server.fastmcp import FastMCP
from src.data.database_manager import DatabaseManager
from src.services.complaint_service import ComplaintService
from src.domain.errors import DomainError

mcp = FastMCP("complaints", port=8001)

service = ComplaintService(DatabaseManager())

@mcp.tool()
def get_customer(customer_id: str) -> dict:
    """Get a customer's name and segment. customer_id looks like CUS001."""
    try:
        c = service.get_customer(customer_id)
        return {"customer_id": c["customer_id"], "first_name": c["first_name"],
                "last_name": c["last_name"], "segment": c["segment"]}
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def get_customer_accounts(customer_id: str) -> dict:
    """List a customer's accounts (ID, type, status). customer_id looks like CUS001."""
    try:
        result = service.get_accounts(customer_id)
        accounts = [{"account_id": a["account_id"], "account_type": a["account_type"],
                     "status": a["status"]} for a in result["accounts"]]
        return {"customer_id": customer_id, "accounts": accounts}
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def get_customer_complaints(customer_id: str) -> dict:
    """List all complaints for a customer. customer_id looks like CUS001."""
    try:
        return service.get_customer_complaints(customer_id)
    except DomainError as e:
        return {"error": e.code, "message": e.message}

if __name__ == "__main__":
    mcp.run(transport="streamable-http")  # start server over HTTP