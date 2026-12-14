"""MCP server exposing the ticket tracker as tools: search, read, create (create needs a human approval).

python mcp_server.py      # stdio; the agent starts it itself (see graph.py)

Any MCP client (Claude Desktop, Claude Code, the agent here) gets the same three tools. Approving is
deliberately not a tool: only the human review step can approve a draft.
"""
from mcp.server.mcpserver import MCPServer

import store

server = MCPServer('tickets', instructions='Search, read and create tickets in the Fatura tracker. '
                                           'create_ticket only works with an approval id from a human.')


@server.tool()
def search_tickets(query: str, k: int = 5) -> list[dict]:
    """Find existing tickets similar to the query (hybrid vector + keyword search). Returns id, title,
    description and a 0-1 similarity for the top k."""
    with store.connect() as db:
        return store.search(db, query, k)


@server.tool()
def get_ticket(ticket_id: str) -> dict:
    """Read one ticket by id, for example T-104."""
    with store.connect() as db:
        return store.get(db, ticket_id) or {'error': f'no ticket {ticket_id}'}


@server.tool()
def create_ticket(title: str, description: str, assignee: str = '', labels: list[str] | None = None,
                  approval_id: str = '') -> dict:
    """Create a ticket. Needs approval_id from a human approval of this exact title and description;
    otherwise it is refused."""
    with store.connect() as db:
        return store.create(db, title, description, assignee, labels or [], approval_id)


if __name__ == '__main__':
    server.run()
