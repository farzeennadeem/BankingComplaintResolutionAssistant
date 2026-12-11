"""Who is calling an MCP tool: read from the Authorization header the client forwards."""
import jwt
from mcp.server.fastmcp import Context

from src.api.auth import decode_token
from src.domain.errors import ForbiddenRole, Unauthorized

STAFF_ROLES = {"Analyst", "Supervisor"}


def current_user(ctx: Context) -> dict:
    """The logged-in user behind this tool call, or UNAUTHORIZED."""
    request = ctx.request_context.request                  # the HTTP request that carried the tool call
    header = request.headers.get("authorization", "") if request else ""
    if not header.startswith("Bearer "):
        raise Unauthorized("No token: the user must log in first.")
    try:
        return decode_token(header.removeprefix("Bearer "))
    except jwt.InvalidTokenError:                        # bad signature or expired
        raise Unauthorized("Invalid or expired token.")


def staff_user(ctx: Context) -> dict:
    """Like current_user, but customers are refused (FORBIDDEN_ROLE)."""
    user = current_user(ctx)
    if user["role"] not in STAFF_ROLES:
        raise ForbiddenRole("Customers cannot use this tool.")
    return user
