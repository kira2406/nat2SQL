# Natural Language Analytics Agent

Tenant-scoped analytics over typed query tools. The model selects a tool and validated arguments; SQL is compiled by the server and checked before execution.

## Local run

```sh
cp .env.example .env
uv sync
docker compose up --build
```

Open [http://localhost:5173](http://localhost:5173), select a demo identity, and ask a question. The role switcher in the lower left lets you compare the tenant and role filtered catalog. Demo login is enabled only when `DEMO_AUTH_ENABLED=true`; it should be disabled outside local demos. Set `LLM_API_KEY` in `.env` to enable natural-language tool selection.

API: `POST /v1/query` with a signed HS256 bearer token containing `sub`, `exp`, `role`, and `tenant_id` claims; optionally pass `X-Request-Id`. Set a strong `JWT_SECRET` in `.env`. Supported tools are `orders_summary`, `invoice_revenue`, and `support_customer_lookup`. MCP is available from `analytics_agent.mcp_server:mcp` for an MCP stdio transport. Bind `MCP_ROLE` and `MCP_TENANT_ID` from a trusted authenticated session; the tool arguments cannot set identity.

Run checks with `uv run pytest`; execute database-backed evals with `uv run python -m evals.run --dataset evals/dataset.jsonl --report evals/report.json`.

The compose password and JWT secret are development defaults; production must provision a strong signing key and restricted database credentials.
