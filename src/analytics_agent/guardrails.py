import hashlib
import sqlglot
from sqlglot import exp
from .compiler import CompiledQuery
from .policy import policy_for


class GuardrailError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def validate_query(query: CompiledQuery, role: str, tenant_id: str) -> str:
    policy = policy_for(role)
    try:
        parsed = sqlglot.parse(query.sql, read="postgres")
    except sqlglot.errors.ParseError as exc:
        raise GuardrailError("SQL_PARSE_ERROR") from exc
    if len(parsed) != 1 or not isinstance(parsed[0], (exp.Select, exp.Subquery)):
        raise GuardrailError("SQL_STATEMENT_BLOCKED")
    tree = parsed[0]
    if any(isinstance(node, exp.Join) for node in tree.walk()):
        raise GuardrailError("JOIN_NOT_ALLOWED")
    # COUNT(*) is an aggregate expression, not a request to project every column.
    # Continue to reject SELECT * and qualified table.* projections.
    if any(isinstance(node, exp.Star) and not isinstance(node.parent, exp.Count) for node in tree.walk()):
        raise GuardrailError("STAR_PROJECTION_BLOCKED")
    tables = {table.name.lower() for table in tree.find_all(exp.Table)}
    if not tables or not tables <= policy.tables:
        raise GuardrailError("TABLE_NOT_ALLOWED")
    select_aliases = {alias.alias.lower() for alias in tree.find_all(exp.Alias)}
    allowed_functions = {"DATE_TRUNC", "TIMESTAMP_TRUNC", "COUNT", "SUM", "REGEXP_REPLACE", "RIGHT", "CASE", "COALESCE", "CAST", "AND"}
    for fn in tree.find_all(exp.Func):
        if fn.sql_name().upper() not in allowed_functions:
            raise GuardrailError("FUNCTION_NOT_ALLOWED")
    for column in tree.find_all(exp.Column):
        qualified = f"{column.table}.{column.name}" if column.table else None
        allowed_names = {name.split(".", 1)[1] for name in policy.columns}
        if column.name == "*" or (qualified and qualified not in policy.columns) or (not qualified and column.name not in allowed_names and column.name.lower() not in select_aliases):
            raise GuardrailError("COLUMN_NOT_ALLOWED")
    limit_node = tree.args.get("limit")
    if not limit_node or not limit_node.expression.is_number or int(limit_node.expression.this) > 500:
        raise GuardrailError("LIMIT_REQUIRED_OR_EXCEEDED")
    if "tenant_id = %s" not in query.sql:
        raise GuardrailError("TENANT_SCOPE_REQUIRED")
    if not query.params or str(query.params[0]) != str(tenant_id):
        raise GuardrailError("TENANT_SCOPE_REQUIRED")
    return hashlib.sha256(query.sql.encode()).hexdigest()
