import pytest
from analytics_agent.policy import catalog_for, policy_for


def test_catalog_is_filtered_by_role():
    assert set(catalog_for("analyst")) == {"orders_summary", "orders_list"}
    assert "invoice_revenue" in catalog_for("finance_admin")
    assert "support_customer_lookup" not in catalog_for("finance_admin")


def test_unknown_role_is_denied():
    with pytest.raises(PermissionError):
        policy_for("root")
