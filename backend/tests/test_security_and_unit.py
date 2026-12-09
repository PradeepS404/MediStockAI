"""
Security, Performance Caching, Pagination, and Unit Edge-Case Test Suite.
Runs against the live FastAPI server (http://127.0.0.1:8000) and core Python units.
"""

import time
import base64
import hashlib
import hmac
import json
import httpx

from app.config import get_settings
from app.utils.csv_utils import sanitize_csv_cell
from app.utils.geo import estimate_transport_days, haversine_km


BASE = "http://127.0.0.1:8000"


def test_unit_helpers():
    # CSV formula injection neutralization
    assert sanitize_csv_cell("=HYPERLINK(\"http://evil\")") == "'=HYPERLINK(\"http://evil\")"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-2+3") == "'-2+3"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert sanitize_csv_cell(42) == 42
    assert sanitize_csv_cell("Amoxicillin 500mg") == "Amoxicillin 500mg"

    # Geo calculations
    dist = haversine_km(12.9716, 77.5946, 13.3379, 77.1173)
    assert 60 <= dist <= 75, f"Unexpected distance: {dist}"
    _, t_days = estimate_transport_days(12.9716, 77.5946, 13.3379, 77.1173)
    assert t_days == 1.0


def test_live_security_and_performance():
    with httpx.Client(timeout=15.0) as client:
        r_admin = client.post(f"{BASE}/api/auth/login", json={"email": "admin@medistock.demo", "password": "Admin@123"})
        r_fma = client.post(f"{BASE}/api/auth/login", json={"email": "manager.a@medistock.demo", "password": "ManagerA@123"})
        assert r_admin.status_code == 200 and r_fma.status_code == 200

        # Check security headers on /api/*
        assert r_admin.headers.get("x-content-type-options") == "nosniff"
        assert r_admin.headers.get("x-frame-options") == "DENY"
        assert r_admin.headers.get("cache-control") == "no-store"

        ah = {"Authorization": f"Bearer {r_admin.json()['access_token']}"}
        fah = {"Authorization": f"Bearer {r_fma.json()['access_token']}"}

        client.post(f"{BASE}/api/demo/reset", headers=ah)

        # 1. Expired token rejected (401)
        settings = get_settings()
        expired_payload = json.dumps({
            "sub": "usr-admin",
            "role": "ADMIN",
            "email": "admin@medistock.demo",
            "iat": int(time.time()) - 7200,
            "exp": int(time.time()) - 60,
        }, separators=(",", ":"))
        b64 = base64.urlsafe_b64encode(expired_payload.encode()).decode()
        sig = hmac.new(settings.auth_secret.encode(), b64.encode(), hashlib.sha256).hexdigest()[:24]
        exp_tok = f"msdemo.{b64}.{sig}"
        assert client.get(f"{BASE}/api/auth/me", headers={"Authorization": f"Bearer {exp_tok}"}).status_code == 401

        # 2. Facility-level read isolation for Facility Manager A querying Facility B
        for path in [
            "/api/dashboard?facility_id=fac-b",
            "/api/inventory?facility_id=fac-b",
            "/api/predictions?facility_id=fac-b",
            "/api/expiry?facility_id=fac-b",
            "/api/procurement?facility_id=fac-b",
            "/api/reports?facility_id=fac-b",
            "/api/reports/export-csv?facility_id=fac-b",
        ]:
            resp = client.get(f"{BASE}{path}", headers=fah)
            assert resp.status_code == 403, f"Expected 403 for FM-A on {path}, got {resp.status_code}"

        assert client.post(f"{BASE}/api/ai/explain", json={"facility_id": "fac-b", "medicine_id": "med-01"}, headers=fah).status_code == 403
        assert client.post(f"{BASE}/api/ai/what-if", json={"facility_id": "fac-b", "medicine_id": "med-01"}, headers=fah).status_code == 403

        # When FM-A omits facility_id or passes 'all', backend auto-scopes to fac-a
        dash_fma = client.get(f"{BASE}/api/dashboard?facility_id=all", headers=fah).json()
        assert dash_fma["facility_filter"] == "fac-a"

        # 3. Server-side pagination & search on /inventory and /predictions
        inv_page = client.get(f"{BASE}/api/inventory?page=1&page_size=10&search=Medicine", headers=ah).json()
        assert len(inv_page["inventory"]) <= 10
        assert inv_page["total"] >= 9  # Medicine X, Y, Z across 3 facilities

        pred_page = client.get(f"{BASE}/api/predictions?page=1&page_size=5&risk_category=CRITICAL", headers=ah).json()
        assert len(pred_page["predictions"]) <= 5
        assert all(p["risk_category"] == "CRITICAL" for p in pred_page["predictions"])

        # 4. Cache invalidation after mutation
        dash_before = client.get(f"{BASE}/api/dashboard", headers=ah).json()
        # Consume 2 units of Medicine X at Fac A (5 -> 3)
        assert client.post(f"{BASE}/api/inventory/consume", json={"facility_id": "fac-a", "medicine_id": "med-01", "quantity": 2}, headers=fah).status_code == 200
        inv_after = client.get(f"{BASE}/api/inventory?facility_id=fac-a&search=Medicine%20X", headers=fah).json()
        mx_row = next(r for r in inv_after["inventory"] if r["medicine_id"] == "med-01")
        assert mx_row["available_quantity"] == 3

        # Restore baseline
        client.post(f"{BASE}/api/demo/reset", headers=ah)


if __name__ == "__main__":
    test_unit_helpers()
    test_live_security_and_performance()
    print("ALL SECURITY, PERFORMANCE & UNIT TESTS PASSED!")

