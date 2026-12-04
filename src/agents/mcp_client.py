"""MCP client: tells the agents where the MCP servers are"""

from langchain_mcp_adapters.client import MultiServerMCPClient

client = MultiServerMCPClient({
    "complaints": {
        "transport": "streamable_http",
        "url": "http://127.0.0.1:8001/mcp",
    },
    "policy": {
        "transport": "streamable_http",
        "url": "http://127.0.0.1:8002/mcp",
    }
})
