"""MCP client: tells the agents where the MCP servers are, and forwards the user's token."""

from langchain_mcp_adapters.client import MultiServerMCPClient


async def forward_token(request, handler):
    """Interceptor: runs before every MCP tool call and adds the logged-in user's token as a header.
    The token comes from the agent's run-time context, never from the model."""
    context = getattr(request.runtime, "context", None) or {}
    token = context.get("token") if isinstance(context, dict) else None
    if token:
        request = request.override(headers={"Authorization": f"Bearer {token}"})
    return await handler(request)


client = MultiServerMCPClient(
    {
        "complaints": {"transport": "streamable_http", "url": "http://127.0.0.1:8001/mcp"},
        "policy": {"transport": "streamable_http", "url": "http://127.0.0.1:8002/mcp"},
    },
    tool_interceptors=[forward_token],
)
