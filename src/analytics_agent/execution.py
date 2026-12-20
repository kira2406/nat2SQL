import json
import logging
import os
import time
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from .compiler import compile_query
from .guardrails import GuardrailError, validate_query
from .specs import QuerySpec

logger = logging.getLogger("analytics_agent")
load_dotenv()
MAX_COST = float(os.getenv("EXPLAIN_COST_LIMIT", "100000"))
TIMEOUT_MS = int(os.getenv("QUERY_TIMEOUT_MS", "3000"))
MAX_ROWS = int(os.getenv("MAX_ROWS", "500"))


def execute_spec(spec: QuerySpec, role: str, tenant_id: str, request_id: str) -> dict:
    start = time.perf_counter()
    query = compile_query(spec, tenant_id, role)
    sql_hash = validate_query(query, role, tenant_id)
    database_url = os.getenv("DATABASE_URL", "postgresql://analytics_app:analytics_dev@localhost:5432/analytics")
    try:
        with psycopg.connect(database_url, row_factory=dict_row) as conn:
            with conn.transaction():
                conn.execute("SELECT set_config('statement_timeout', %s, true)", (str(TIMEOUT_MS),))
                conn.execute("SET LOCAL ROLE analytics_reader")
                conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
                explain = conn.execute("EXPLAIN (FORMAT JSON) " + query.sql, query.params).fetchone()
                cost = explain["QUERY PLAN"][0]["Plan"]["Total Cost"]
                if cost > MAX_COST:
                    raise GuardrailError("EXPLAIN_COST_EXCEEDED")
                rows = conn.execute(query.sql, query.params).fetchmany(min(MAX_ROWS, spec.limit))
    except GuardrailError:
        raise
    except Exception as exc:
        logger.warning(json.dumps({"event": "query_error", "request_id": request_id, "role": role, "tenant_id": tenant_id, "sql_hash": sql_hash, "decision_code": "EXECUTION_FAILED", "error_type": type(exc).__name__, "sqlstate": getattr(exc, "sqlstate", None)}))
        raise GuardrailError("QUERY_EXECUTION_FAILED") from exc
    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    logger.info(json.dumps({"event": "query_complete", "request_id": request_id, "role": role, "tenant_id": tenant_id, "sql_hash": sql_hash, "latency_ms": latency_ms, "estimated_tokens": 0, "estimated_cost_usd": 0, "decision_code": "ALLOW", "rows": len(rows)}))
    return {"rows": [dict(row) for row in rows], "sql_hash": sql_hash, "sql": query.sql, "latency_ms": latency_ms}
