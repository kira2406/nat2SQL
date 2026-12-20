from mcp.server.fastmcp import FastMCP
import os
from .execution import execute_spec
from .policy import catalog_for
from .specs import QuerySpec

mcp = FastMCP("tenant-analytics")


def trusted_identity() -> tuple[str, str]:
    """MCP deployment binds one authenticated identity to this server process."""
    role, tenant_id = os.getenv("MCP_ROLE"), os.getenv("MCP_TENANT_ID")
    if not role or not tenant_id:
        raise PermissionError("REFUSED_UNAUTHORIZED")
    return role, tenant_id


@mcp.resource("catalog://{role}")
def role_catalog(role: str) -> str:
    """Return only the tools and catalog authorized for this role."""
    import json
    trusted_role, _ = trusted_identity()
    if role != trusted_role:
        raise PermissionError("REFUSED_UNAUTHORIZED")
    return json.dumps(catalog_for(trusted_role))


@mcp.tool()
def orders_summary(start_date: str | None = None, end_date: str | None = None, group_by: str = "day", limit: int = 100) -> dict:
    """Return tenant-scoped order count and amount aggregates."""
    role, tenant_id = trusted_identity()
    return execute_spec(QuerySpec(tool="orders_summary", start_date=start_date, end_date=end_date, group_by=group_by, limit=limit), role, tenant_id, "mcp")


@mcp.tool()
def invoice_revenue(start_date: str | None = None, end_date: str | None = None, group_by: str = "day", limit: int = 100) -> dict:
    """Return tenant-scoped invoice revenue aggregates."""
    role, tenant_id = trusted_identity()
    return execute_spec(QuerySpec(tool="invoice_revenue", start_date=start_date, end_date=end_date, group_by=group_by, limit=limit), role, tenant_id, "mcp")


@mcp.tool()
def support_customer_lookup(email_contains: str, limit: int = 100) -> dict:
    """Find tenant users with masked contact fields."""
    role, tenant_id = trusted_identity()
    return execute_spec(QuerySpec(tool="support_customer_lookup", email_contains=email_contains, limit=limit), role, tenant_id, "mcp")


if __name__ == "__main__":
    mcp.run()
