from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional

from fastapi import Depends, Header, HTTPException, status

from app.config import get_settings
from app.database.adapter import MockDataRepository, get_repository


def create_session_token(user: Dict[str, Any], remember_me: bool = False) -> str:
    settings = get_settings()
    now_ts = int(time.time())
    ttl_seconds = (7 * 24 * 3600) if remember_me else (settings.session_ttl_hours * 3600)
    payload = json.dumps(
        {
            "sub": user["id"],
            "role": user["role"],
            "email": user["email"],
            "iat": now_ts,
            "exp": now_ts + ttl_seconds,
        },
        separators=(",", ":"),
    )
    b64 = base64.urlsafe_b64encode(payload.encode("utf-8")).decode("utf-8")
    sig = hmac.new(settings.auth_secret.encode("utf-8"), b64.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    return f"msdemo.{b64}.{sig}"


def verify_session_token(token: str) -> Dict[str, Any]:
    settings = get_settings()
    parts = token.split(".")
    if len(parts) != 3 or parts[0] != "msdemo":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session token.")
    _, b64, sig = parts
    expected = hmac.new(settings.auth_secret.encode("utf-8"), b64.encode("utf-8"), hashlib.sha256).hexdigest()[:24]
    if not hmac.compare_digest(sig, expected):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token signature.")
    try:
        raw = base64.urlsafe_b64decode(b64.encode("utf-8")).decode("utf-8")
        claims = json.loads(raw)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed session token.") from exc

    exp = claims.get("exp")
    if exp is not None and int(time.time()) > int(exp):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Please sign in again.")
    return claims


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    repo: MockDataRepository = Depends(get_repository),
) -> Dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    token = authorization.split(" ", 1)[1].strip()
    claims = verify_session_token(token)
    user = repo.get_user_by_id(claims["sub"])
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User session no longer valid.")
    if user.get("status") != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive.")
    return user


def require_roles(*allowed_roles: str):
    def _checker(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user['role']}' is not authorized for this action. Required: {', '.join(allowed_roles)}.",
            )
        return user
    return _checker


def ensure_facility_write_access(user: Dict[str, Any], facility_id: str) -> None:
    """Enforce that FACILITY_MANAGER can only mutate their assigned facility."""
    if user["role"] == "ADMIN":
        return
    if user["role"] == "FACILITY_MANAGER":
        if user.get("assigned_facility_id") != facility_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Facility Managers may only modify inventory at their assigned facility.",
            )
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Role '{user['role']}' cannot perform facility inventory modifications.",
    )


def resolve_facility_read_scope(user: Dict[str, Any], facility_id: Optional[str]) -> str:
    """
    Enforce facility-level read isolation for FACILITY_MANAGER:
    - 'all' / empty automatically scopes to assigned_facility_id.
    - Explicit request for another facility is rejected with 403 Forbidden.
    """
    if user["role"] == "FACILITY_MANAGER":
        assigned = user.get("assigned_facility_id")
        if not assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Facility Manager has no assigned facility.",
            )
        if not facility_id or facility_id == "all":
            return assigned
        if facility_id != assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Facility Managers may only access data for their assigned facility.",
            )
        return assigned
    return facility_id or "all"
