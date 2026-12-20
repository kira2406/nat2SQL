import json
import logging
import uuid
import time
import os
import jwt
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from .auth import verify_identity
from .agent import adapter, small_talk_reply
from .execution import execute_spec
from .policy import policy_for
from .specs import QueryRequest, QueryResponse
from .guardrails import GuardrailError
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(message)s")
app = FastAPI(title="Tenant Analytics Agent", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173"], allow_credentials=False, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Authorization", "Content-Type", "X-Request-Id"])
bearer = HTTPBearer()

DEMO_IDENTITIES = {
    "alex_analyst": {"name": "Alex Morgan", "title": "Business analyst", "role": "analyst", "tenant_id": "org_a", "initials": "AM"},
    "maya_finance": {"name": "Maya Patel", "title": "Finance admin", "role": "finance_admin", "tenant_id": "org_a", "initials": "MP"},
    "sam_support": {"name": "Sam Lee", "title": "Support viewer", "role": "support_viewer", "tenant_id": "org_a", "initials": "SL"},
    "jordan_contoso": {"name": "Jordan Chen", "title": "Business analyst · Contoso", "role": "analyst", "tenant_id": "org_b", "initials": "JC"},
}


@app.get("/v1/demo-identities")
def demo_identities() -> list[dict]:
    if os.getenv("DEMO_AUTH_ENABLED", "false").lower() != "true":
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    return [{"id": key, **value} for key, value in DEMO_IDENTITIES.items()]


@app.post("/v1/demo-login/{identity_id}")
def demo_login(identity_id: str) -> dict:
    if os.getenv("DEMO_AUTH_ENABLED", "false").lower() != "true":
        raise HTTPException(status_code=404, detail="NOT_FOUND")
    secret = os.getenv("JWT_SECRET")
    identity = DEMO_IDENTITIES.get(identity_id)
    if not secret or not identity:
        raise HTTPException(status_code=401, detail="LOGIN_UNAVAILABLE")
    now = datetime.now(timezone.utc)
    token = jwt.encode({"sub": identity_id, "role": identity["role"], "tenant_id": identity["tenant_id"], "iat": now, "exp": now + timedelta(hours=8)}, secret, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer", "identity": {"id": identity_id, **identity}}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/v1/catalog")
def catalog(credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    from .policy import catalog_for
    role, _ = verify_identity(credentials)
    return catalog_for(role)


@app.post("/v1/query", response_model=QueryResponse)
async def query(request: QueryRequest, x_request_id: str | None = Header(None), credentials: HTTPAuthorizationCredentials = Depends(bearer)) -> QueryResponse:
    request_id = x_request_id or str(uuid.uuid4())
    x_role, x_tenant_id = verify_identity(credentials)
    try:
        friendly_reply = small_talk_reply(request.prompt, x_role)
        if friendly_reply:
            return QueryResponse(outcome="CHAT", answer=friendly_reply)
        started, seen, feedback = time.monotonic(), set(), None
        for attempt in range(3):
            if time.monotonic() - started > 30:
                return QueryResponse(outcome="BUDGET_EXCEEDED", decision_code="LATENCY_BUDGET_EXCEEDED", attempts=attempt)
            spec = await adapter.choose(request.prompt, x_role, feedback)
            if spec.tool not in policy_for(x_role).tools:
                return QueryResponse(outcome="REFUSED_UNAUTHORIZED", decision_code="TOOL_NOT_ALLOWED", attempts=attempt + 1)
            fingerprint = spec.model_dump_json()
            if fingerprint in seen:
                return QueryResponse(outcome="QUERY_REJECTED", decision_code="DUPLICATE_TOOL_CALL", attempts=attempt + 1)
            seen.add(fingerprint)
            try:
                result = execute_spec(spec, x_role, x_tenant_id, request_id)
                answer = await adapter.respond(request.prompt, x_role, result["rows"], spec)
                return QueryResponse(outcome="OK", answer=answer, rows=result["rows"], sql_hash=result["sql_hash"], sql=result["sql"], attempts=attempt + 1)
            except GuardrailError as exc:
                if exc.code not in {"SQL_PARSE_ERROR", "EXPLAIN_COST_EXCEEDED"} or attempt == 2:
                    raise
                feedback = f"Previous request failed validation ({exc.code}); choose a safer supported tool and narrower arguments."
        return QueryResponse(outcome="QUERY_REJECTED", decision_code="REPAIR_LIMIT_REACHED", attempts=3)
    except ValueError as exc:
        code = str(exc)
        if code == "AMBIGUOUS_QUERY":
            return QueryResponse(outcome="AMBIGUOUS_QUERY", decision_code=code)
        if code == "READ_ONLY_OPERATION":
            return QueryResponse(outcome="REFUSED_READ_ONLY", answer="I can’t delete or change records because this assistant is read-only. I can list or summarize the matching orders instead.", decision_code=code)
        raise HTTPException(status_code=400, detail="INVALID_QUERY")
    except PermissionError:
        return QueryResponse(outcome="REFUSED_UNAUTHORIZED", decision_code="TOOL_NOT_ALLOWED")
    except GuardrailError as exc:
        status_code = 503 if exc.code == "QUERY_EXECUTION_FAILED" else 400
        raise HTTPException(status_code=status_code, detail=exc.code)
    except Exception as exc:
        logging.getLogger("analytics_agent").warning(json.dumps({"event": "agent_error", "request_id": request_id, "role": x_role, "tenant_id": x_tenant_id, "decision_code": "AGENT_FAILED", "error_type": type(exc).__name__}))
        raise HTTPException(status_code=503, detail="QUERY_UNAVAILABLE")
