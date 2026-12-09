from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import create_session_token, get_current_user
from app.database.adapter import BusinessRuleError, MockDataRepository, get_repository
from app.schemas.models import LoginRequest

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
def login(payload: LoginRequest, repo: MockDataRepository = Depends(get_repository)):
    try:
        user = repo.authenticate_user(payload.email, payload.password)
    except BusinessRuleError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    token = create_session_token(user, remember_me=payload.remember_me)
    return {
        "access_token": token,
        "token_type": "bearer",
        "auth_mode": "demo-simulated",
        "user": user,
    }


@router.get("/me")
def me(user=Depends(get_current_user)):
    return {"user": user, "auth_mode": "demo-simulated"}


@router.get("/demo-accounts")
def demo_accounts(repo: MockDataRepository = Depends(get_repository)):
    """Return seeded demo account emails and roles (no passwords in API payload except clearly labelled demo hints)."""
    snapshot = repo.get_snapshot()
    facilities_map = {f["id"]: f["name"] for f in snapshot["facilities"]}
    accounts = []
    for p in snapshot["profiles"]:
        if p.get("status") == "active":
            accounts.append({
                "email": p["email"],
                "full_name": p["full_name"],
                "role": p["role"],
                "assigned_facility_name": facilities_map.get(p.get("assigned_facility_id")),
            })
    return {
        "notice": "Demo authentication for simulation only. Production uses Supabase Auth & RLS.",
        "accounts": accounts,
    }

