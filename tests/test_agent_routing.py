import pytest
from analytics_agent.agent import _deterministic_choice


def test_analyst_order_prompt_routes_without_llm():
    spec = _deterministic_choice("Show me order totals by day for January 2025", "analyst")
    assert spec is not None
    assert spec.tool == "orders_summary"
    assert spec.start_date.isoformat() == "2025-01-01"
    assert spec.end_date.isoformat() == "2025-01-31"


def test_finance_invoice_status_routes_to_revenue_tool():
    spec = _deterministic_choice("Break down invoice revenue by status", "finance_admin")
    assert spec is not None
    assert spec.tool == "invoice_revenue"
    assert spec.group_by == "status"


def test_pending_orders_routes_to_detail_tool():
    spec = _deterministic_choice("Can you show me the pending orders in orders table?", "analyst")
    assert spec is not None
    assert spec.tool == "orders_list"
    assert spec.status_filter == "pending"


def test_pending_order_count_routes_to_filtered_aggregate():
    spec = _deterministic_choice("How many pending orders do we have?", "analyst")
    assert spec is not None
    assert spec.tool == "orders_summary"
    assert spec.group_by == "status"
    assert spec.status_filter == "pending"


def test_support_requires_customer_identifier():
    with pytest.raises(ValueError, match="AMBIGUOUS_QUERY"):
        _deterministic_choice("Find a customer", "support_viewer")
