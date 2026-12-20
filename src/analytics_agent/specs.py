from datetime import date
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class QuerySpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tool: Literal["orders_summary", "orders_list", "invoice_revenue", "support_customer_lookup"]
    start_date: date | None = None
    end_date: date | None = None
    group_by: Literal["day", "status"] = "day"
    status_filter: Literal["pending", "paid", "cancelled", "refunded", "open"] | None = None
    email_contains: str | None = Field(default=None, max_length=128)
    limit: int = Field(default=100, ge=1, le=500)


class QueryRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)


class QueryResponse(BaseModel):
    outcome: str
    answer: str | None = None
    rows: list[dict] = Field(default_factory=list)
    decision_code: str = "ALLOW"
    sql_hash: str | None = None
    sql: str | None = None
    attempts: int = 1
