"""
Complaints MCP Server.

# Terminal 1: complaints server (port 8001)
python -m src.mcp_servers.complaints_server

# Terminal 2: policy server (port 8002)
python -m src.mcp_servers.policy_server

# Terminal 3: the FastAPI app (port 8000), start this last
uvicorn src.api.main:app --reload
"""

from mcp.server.fastmcp import Context, FastMCP
from src.mcp_servers.identity import current_user, staff_user
from src.data.database_manager import DatabaseManager
from src.services.complaint_service import ComplaintService
from src.domain.errors import DomainError

from decimal import Decimal
from typing import Literal, Optional

mcp = FastMCP("complaints", port=8001)

service = ComplaintService(DatabaseManager())

@mcp.tool()
def get_customer(customer_id: str, ctx: Context) -> dict:
    """Get a customer's name and segment. customer_id looks like CUS001."""
    try:
        service.check_access(current_user(ctx), customer_id=customer_id)   # customers: own data only
        c = service.get_customer(customer_id)
        return {"customer_id": c["customer_id"], "first_name": c["first_name"],
                "last_name": c["last_name"], "segment": c["segment"]}
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def get_customer_accounts(customer_id: str, ctx: Context) -> dict:
    """List a customer's accounts (ID, type, status). customer_id looks like CUS001."""
    try:
        service.check_access(current_user(ctx), customer_id=customer_id)
        result = service.get_accounts(customer_id)
        accounts = [{"account_id": a["account_id"], "account_type": a["account_type"],
                     "status": a["status"]} for a in result["accounts"]]
        return {"customer_id": customer_id, "accounts": accounts}
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def get_customer_complaints(customer_id: str, ctx: Context) -> dict:
    """List all complaints for a customer. customer_id looks like CUS001."""
    try:
        service.check_access(current_user(ctx), customer_id=customer_id)
        return service.get_customer_complaints(customer_id)
    except DomainError as e:
        return {"error": e.code, "message": e.message}

@mcp.tool()
def get_complaint(complaint_id: str, ctx: Context) -> dict:
    """...docstring unchanged..."""
    try:
        service.check_access(current_user(ctx), complaint_id=complaint_id)   # customers: own complaints only
        return service.get_complaint(complaint_id)
    except DomainError as e:
        return {"error": e.code, "message": e.message}

@mcp.tool()
def create_complaint(customer_id: str,
                     channel: Literal["Phone", "Email", "Branch", "Web"],
                     category: Literal["Fee Dispute", "Service Delay", "Transaction Error", "Online Banking",
                                       "Card Issue", "Customer Service", "Fraud Claim"],
                     complaint_text: str,
                     priority: Literal["Low", "Medium", "High", "Critical"],
                     ctx: Context,
                     account_id: Optional[str] = None) -> dict:
    """Create a new complaint for a customer. customer_id looks like CUS001, account_id like ACC001.
    complaint_text should describe the problem in the customer's words (at least 10 characters)."""
    try:
        user = current_user(ctx)                 # any logged-in user can raise a complaint...
        service.check_access(user, customer_id=customer_id)   # ...but a customer only for themselves
        return service.create_complaint(customer_id, account_id, channel, category,
                                        complaint_text, priority, actor_id=user["user_id"])
    except DomainError as e:
        return {"error": e.code, "message": e.message}

@mcp.tool()
def change_status(complaint_id: str,
                  target_status: Literal["Open", "In Review", "Pending Approval", "Escalated", "Closed"],
                  reason: str,
                  ctx: Context) -> dict:
    """Move a complaint to a new status. complaint_id looks like CMP001.
    reason explains why (at least 5 characters). Only some moves are allowed per role."""
    try:
        user = staff_user(ctx)                   # who is calling comes from the token, not the model
        return service.change_status(complaint_id, target_status, reason, role=user["role"], actor_id=user["user_id"])
    except DomainError as e:
        return {"error": e.code, "message": e.message}

@mcp.tool()
def close_complaint(complaint_id: str,
                    ctx: Context,
                    compensation_cad: float = 0) -> dict:
    """Close a complaint, optionally with compensation in CAD. complaint_id looks like CMP001.
    Only a Supervisor can close. Compensation above CAD 1000 needs approval."""
    try:
        user = staff_user(ctx)                   # who is calling comes from the token, not the model
        return service.close(complaint_id, Decimal(str(compensation_cad)), role=user["role"], actor_id=user["user_id"])
    except DomainError as e:
        return {"error": e.code, "message": e.message}

@mcp.tool()
def get_account_balance(account_id: str, ctx: Context) -> dict:
    """Get an account's current balance, type and status. account_id looks like ACC001."""
    try:
        service.check_access(current_user(ctx), account_id=account_id)
        return service.get_account_balance(account_id)
    except DomainError as e:
        return {"error": e.code, "message": e.message}

# Sprint 3 tools

@mcp.tool()
def get_account_transactions(account_id: str, ctx: Context, limit: int = 20) -> dict:
    """List an account's recent transactions, newest first (type, amount, date, balance before/after).
    account_id looks like ACC001."""
    try:
        service.check_access(current_user(ctx), account_id=account_id)
        return service.get_transactions(account_id, limit)
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def update_complaint(complaint_id: str,
                     category: Literal["Fee Dispute", "Service Delay", "Transaction Error", "Online Banking",
                                       "Card Issue", "Customer Service", "Fraud Claim"],
                     priority: Literal["Low", "Medium", "High", "Critical"],
                     complaint_text: str,
                     ctx: Context) -> dict:
    """Replace a complaint's details: category, priority and text (all three are required).
    complaint_id looks like CMP001. Closed or deleted complaints can't be edited."""
    try:
        user = staff_user(ctx)                   # who is calling comes from the token, not the model
        return service.update_complaint(complaint_id, category, priority, complaint_text, role=user["role"], actor_id=user["user_id"])
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def assign_complaint(complaint_id: str, analyst_id: str,
                     ctx: Context) -> dict:
    """Assign a complaint to an analyst. complaint_id looks like CMP001, analyst_id like EMP001.
    Only a Supervisor can assign, and only to an employee whose role is Analyst."""
    try:
        user = staff_user(ctx)                   # who is calling comes from the token, not the model
        return service.assign_complaint(complaint_id, analyst_id, role=user["role"], actor_id=user["user_id"])
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def update_account_balance(account_id: str, amount: float, reason: str,
                           ctx: Context) -> dict:
    """Adjust an account balance by an amount in CAD: positive credits, negative debits.
    account_id looks like ACC001. reason is required. Supervisor only; over CAD 1000 needs approval.
    Records a transaction and an audit entry."""
    try:
        user = staff_user(ctx)                   # who is calling comes from the token, not the model
        return service.update_balance(account_id, amount, reason, role=user["role"], actor_id=user["user_id"])
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def reverse_fee(fee_id: str, reason: str,
                ctx: Context) -> dict:
    """Refund a fee back to its account. fee_id looks like FEE001. reason is required.
    Supervisor only. A fee can only be reversed once."""
    try:
        user = staff_user(ctx)                   # who is calling comes from the token, not the model
        return service.reverse_fee(fee_id, reason, role=user["role"], actor_id=user["user_id"])
    except DomainError as e:
        return {"error": e.code, "message": e.message}


@mcp.tool()
def delete_complaint(complaint_id: str, reason: str,
                     ctx: Context) -> dict:
    """Delete a complaint (soft delete: marked Deleted, history kept for audit).
    complaint_id looks like CMP001. reason is required. Supervisor only."""
    try:
        user = staff_user(ctx)                   # who is calling comes from the token, not the model
        return service.delete_complaint(complaint_id, reason, role=user["role"], actor_id=user["user_id"])
    except DomainError as e:
        return {"error": e.code, "message": e.message}


if __name__ == "__main__":
    mcp.run(transport="streamable-http")  # start server over HTTP

