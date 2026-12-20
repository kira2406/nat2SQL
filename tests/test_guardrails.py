import pytest
from analytics_agent.compiler import CompiledQuery, compile_query
from analytics_agent.guardrails import GuardrailError, validate_query
from analytics_agent.specs import QuerySpec


def test_compiler_adds_tenant_predicate_and_bound_dates():
    query = compile_query(QuerySpec(tool="orders_summary", start_date="2025-01-01"), "org_a", "analyst")
    assert "tenant_id = %s" in query.sql
    assert query.params[0] == "org_a"
    assert query.params[1].isoformat() == "2025-01-01"


def test_star_projection_is_blocked():
    query = CompiledQuery("SELECT * FROM orders WHERE tenant_id = %s", ("org_a",), "orders_summary")
    with pytest.raises(GuardrailError, match="STAR_PROJECTION_BLOCKED"):
        validate_query(query, "analyst", "org_a")


def test_count_star_aggregate_is_allowed():
    query = CompiledQuery(
        "SELECT count(*)::bigint AS order_count FROM orders WHERE tenant_id = %s LIMIT 50",
        ("org_a",),
        "orders_summary",
    )
    validate_query(query, "analyst", "org_a")


def test_date_trunc_summary_and_order_detail_are_allowed():
    summary = compile_query(QuerySpec(tool="orders_summary"), "org_a", "analyst")
    validate_query(summary, "analyst", "org_a")
    details = compile_query(QuerySpec(tool="orders_list", status_filter="pending"), "org_a", "analyst")
    validate_query(details, "analyst", "org_a")
    assert "status = %s" in details.sql
    assert details.params == ("org_a", "pending")


def test_pending_order_summary_binds_status_filter():
    query = compile_query(QuerySpec(tool="orders_summary", group_by="status", status_filter="pending"), "org_a", "analyst")
    assert "status = %s" in query.sql
    assert query.params == ("org_a", "pending")
    validate_query(query, "analyst", "org_a")


def test_cross_tenant_or_unscoped_query_is_blocked():
    query = CompiledQuery("SELECT amount FROM orders", (), "orders_summary")
    with pytest.raises(GuardrailError):
        validate_query(query, "analyst", "org_a")


def test_non_select_is_blocked():
    query = CompiledQuery("DELETE FROM orders WHERE tenant_id = %s", ("org_a",), "orders_summary")
    with pytest.raises(GuardrailError, match="SQL_STATEMENT_BLOCKED"):
        validate_query(query, "analyst", "org_a")
