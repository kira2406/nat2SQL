from dataclasses import dataclass
from datetime import date
from .specs import QuerySpec


@dataclass(frozen=True)
class CompiledQuery:
    sql: str
    params: tuple
    tool: str


def compile_query(spec: QuerySpec, tenant_id: str, role: str) -> CompiledQuery:
    params: list = [tenant_id]
    clauses = ["tenant_id = %s"]
    if spec.start_date:
        clauses.append("issued_at >= %s" if spec.tool == "invoice_revenue" else "created_at >= %s")
        params.append(spec.start_date)
    if spec.end_date:
        clauses.append("issued_at < %s" if spec.tool == "invoice_revenue" else "created_at < %s")
        params.append(date.fromordinal(spec.end_date.toordinal() + 1))
    where = " AND ".join(clauses)
    limit = min(spec.limit, 500)
    if spec.tool == "orders_list":
        if role not in {"analyst", "finance_admin"}:
            raise PermissionError("REFUSED_UNAUTHORIZED")
        if spec.status_filter:
            clauses.append("status = %s")
            params.append(spec.status_filter)
        where = " AND ".join(clauses)
        sql = f"SELECT id, created_at, amount, status FROM orders WHERE {where} ORDER BY created_at DESC LIMIT {limit}"
    elif spec.tool == "orders_summary":
        if spec.status_filter:
            clauses.append("status = %s")
            params.append(spec.status_filter)
        where = " AND ".join(clauses)
        bucket = "date_trunc('day', created_at)::date" if spec.group_by == "day" else "status"
        sql = f"SELECT {bucket} AS bucket, count(*)::bigint AS order_count, sum(amount)::numeric AS total_amount FROM orders WHERE {where} GROUP BY bucket ORDER BY bucket LIMIT {limit}"
    elif spec.tool == "invoice_revenue":
        bucket = "date_trunc('day', issued_at)::date" if spec.group_by == "day" else "status"
        sql = f"SELECT {bucket} AS bucket, count(*)::bigint AS invoice_count, sum(amount)::numeric AS revenue FROM invoices WHERE {where} GROUP BY bucket ORDER BY bucket LIMIT {limit}"
    elif spec.tool == "support_customer_lookup":
        if role != "support_viewer":
            raise PermissionError("REFUSED_UNAUTHORIZED")
        if not spec.email_contains:
            raise ValueError("AMBIGUOUS_QUERY")
        sql = f"SELECT id, regexp_replace(email, '^(.).+(@.*)$', '\\1***\\2') AS email, CASE WHEN phone IS NULL THEN NULL ELSE '***' || right(phone, 2) END AS phone, created_at FROM users WHERE {where} AND email ILIKE %s ORDER BY id LIMIT {limit}"
        params.append("%" + spec.email_contains.replace("%", "\\%").replace("_", "\\_") + "%")
    else:
        raise PermissionError("REFUSED_UNAUTHORIZED")
    return CompiledQuery(sql, tuple(params), spec.tool)
