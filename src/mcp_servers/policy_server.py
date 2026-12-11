"""
Policy MCP server: provides a tool to search approved bank policy documents.

# Terminal 1: complaints server (port 8001)
python -m src.mcp_servers.complaints_server

# Terminal 2: policy server (port 8002)
python -m src.mcp_servers.policy_server

# Terminal 3: the FastAPI app (port 8000), start this last
uvicorn src.api.main:app --reload
"""

from mcp.server.fastmcp import Context, FastMCP
from src.mcp_servers.identity import staff_user

from src.domain.errors import DomainError
from src.services.policy_service import PolicyService

mcp = FastMCP("policy", port=8002) #separate port

service = PolicyService() #same serive api router uses

@mcp.tool()
def search_policy(query: str, ctx: Context, top_k: int = 5) -> dict:
    """Search approved bank policy documents. Returns passages with an evidence_ref
    to cite and a score. Use for any question about rules, thresholds or procedures."""
    try:
        user = staff_user(ctx)                   # staff only: policy is internal (D3)
        return service.search(query, role=user["role"], top_k=top_k)   # role decides which documents are visible
    except DomainError as e:
        return {"error": e.code, "message": e.message}

if __name__ == "__main__":
    mcp.run(transport="streamable-http")