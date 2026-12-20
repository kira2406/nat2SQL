import os
import jwt
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from .policy import policy_for


def verify_identity(credentials: HTTPAuthorizationCredentials) -> tuple[str, str]:
    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise HTTPException(status_code=503, detail="AUTH_NOT_CONFIGURED")
    try:
        claims = jwt.decode(credentials.credentials, secret, algorithms=["HS256"], options={"require": ["sub", "exp", "tenant_id", "role"]})
        role, tenant_id = claims["role"], claims["tenant_id"]
        policy_for(role)
        if not isinstance(tenant_id, str) or not tenant_id:
            raise ValueError("bad tenant")
        return role, tenant_id
    except Exception as exc:
        raise HTTPException(status_code=401, detail="INVALID_IDENTITY") from exc
