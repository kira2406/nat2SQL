from dataclasses import dataclass


@dataclass(frozen=True)
class RolePolicy:
    tables: frozenset[str]
    columns: frozenset[str]
    tools: frozenset[str]
    pii_mode: str = "none"


POLICIES = {
    "analyst": RolePolicy(
        frozenset({"orders", "organizations"}),
        frozenset({"orders.id", "orders.tenant_id", "orders.created_at", "orders.amount", "orders.status", "organizations.id", "organizations.name"}),
        frozenset({"orders_summary", "orders_list"}),
    ),
    "finance_admin": RolePolicy(
        frozenset({"invoices", "orders", "organizations"}),
        frozenset({"invoices.id", "invoices.tenant_id", "invoices.issued_at", "invoices.amount", "invoices.status", "orders.id", "orders.tenant_id", "orders.created_at", "orders.amount", "orders.status", "organizations.id", "organizations.name"}),
        frozenset({"orders_summary", "orders_list", "invoice_revenue"}),
    ),
    "support_viewer": RolePolicy(
        frozenset({"users", "organizations", "audit_logs"}),
        frozenset({"users.id", "users.tenant_id", "users.email", "users.phone", "users.created_at", "organizations.id", "organizations.name", "audit_logs.id", "audit_logs.tenant_id", "audit_logs.created_at", "audit_logs.action"}),
        frozenset({"support_customer_lookup"}), "masked",
    ),
}


def policy_for(role: str) -> RolePolicy:
    try:
        return POLICIES[role]
    except KeyError as exc:
        raise PermissionError("REFUSED_UNAUTHORIZED") from exc


def catalog_for(role: str) -> dict:
    policy = policy_for(role)
    descriptions = {
        "orders_summary": "Summarize tenant orders by day or status over a date range.",
        "orders_list": "List individual tenant orders with optional status and date filters.",
        "invoice_revenue": "Aggregate tenant invoice revenue by day or status.",
        "support_customer_lookup": "Find support users by email substring; contacts are masked.",
    }
    return {name: descriptions[name] for name in sorted(policy.tools)}
