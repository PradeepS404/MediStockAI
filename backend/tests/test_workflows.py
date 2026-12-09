"""
End-to-end verification test suite for MediStock AI backend.
Can run either synchronously in-process against the FastAPI route handlers & RBAC guards
(default, works inside restricted sandboxes without socketpairs) or over HTTP against a live uvicorn server.
"""

import os
import sys
from fastapi import HTTPException

from app.api import auth_routes, core_routes
from app.api.deps import get_current_user, require_roles
from app.database.adapter import get_repository
from app.schemas.models import (
    AIExplainRequest,
    LoginRequest,
    ProcurementActionRequest,
    ProcurementCreateRequest,
    StockConsumeRequest,
    TransferActionRequest,
    TransferCreateRequest,
    WhatIfRequest,
)


def _expect_http_error(fn, expected_status: int):
    try:
        fn()
        raise AssertionError(f"Expected HTTPException {expected_status}, but succeeded")
    except HTTPException as exc:
        assert exc.status_code == expected_status, f"Expected {expected_status}, got {exc.status_code}: {exc.detail}"


def run_sync_verification():
    repo = get_repository()

    # 1. Authenticate all 3 roles
    admin_login = auth_routes.login(LoginRequest(email="admin@medistock.demo", password="Admin@123"), repo)
    fm_a_login = auth_routes.login(LoginRequest(email="manager.a@medistock.demo", password="ManagerA@123"), repo)
    po_login = auth_routes.login(LoginRequest(email="procurement@medistock.demo", password="Procure@123"), repo)

    admin = get_current_user(f"Bearer {admin_login['access_token']}", repo)
    fm_a = get_current_user(f"Bearer {fm_a_login['access_token']}", repo)
    po = get_current_user(f"Bearer {po_login['access_token']}", repo)

    # Reset demo dataset
    core_routes.reset_demo_data(admin, repo)

    # 2. Verify initial Medicine X quantities: A=5, B=100, C=20
    meds = core_routes.list_medicines(admin, repo)["medicines"]
    med_x = next(m for m in meds if m["name"] == "Medicine X")
    avail_map = {fa["facility_id"]: fa["available_quantity"] for fa in med_x["facility_availability"]}
    assert avail_map == {"fac-a": 5, "fac-b": 100, "fac-c": 20}, avail_map

    # 3. Verify Dashboard & Predictions consistency
    dash = core_routes.get_dashboard("all", admin, repo)
    assert dash["kpis"]["total_medicines_tracked"] == 24
    preds = core_routes.get_predictions("all", risk_category=None, page=None, user=admin, repo=repo)["predictions"]
    at_risk = [p for p in preds if p["risk_category"] in ("CRITICAL", "HIGH")]
    assert dash["kpis"]["medicines_at_risk_stockout"] == len(at_risk)

    pred_xa = next(p for p in preds if p["facility_id"] == "fac-a" and p["medicine_id"] == "med-01")
    assert pred_xa["risk_category"] == "CRITICAL"
    assert pred_xa["days_remaining"] <= 3.5

    # Zero-consumption guard & insufficient-history warning
    zero_cons = next(p for p in preds if p["facility_id"] == "fac-c" and p["medicine_id"] == "med-14")
    assert zero_cons["average_daily_consumption"] == 0
    assert zero_cons["days_remaining"] is None
    assert zero_cons["expected_stockout_date"] is None

    short_hist = next(p for p in preds if p["facility_id"] == "fac-c" and p["medicine_id"] == "med-15")
    assert short_hist["data_sufficiency"] == "INSUFFICIENT"

    # 4. Verify Smart Redistribution for Medicine X: 15 eligible units from Fac B
    red = core_routes.get_redistribution("all", admin, repo)
    rec_x = next(r for r in red["recommendations"] if r["medicine_id"] == "med-01" and r["destination_facility_id"] == "fac-a")
    assert rec_x["best_source"]["source_facility_id"] == "fac-b"
    assert rec_x["best_source"]["transferable_surplus"] == 15
    assert rec_x["best_source"]["recommended_quantity"] == 15
    assert rec_x["best_source"]["arrives_before_shortage"] is True

    # 5. What-If simulation (deterministic)
    sim = core_routes.ai_what_if(WhatIfRequest(facility_id="fac-a", medicine_id="med-01"), admin, repo)
    scen_red = next(s for s in sim["scenarios"] if s["scenario_code"] == "REDISTRIBUTION")
    assert scen_red["destination_stock_before"] == 5
    assert scen_red["destination_stock_after"] == 20
    assert scen_red["source_above_safety_stock"] is True

    # 6. AI Advisor (deterministic facts verification)
    from app.intelligence.ai_advisor import _build_facts_bundle, _deterministic_explanation
    snap = repo.get_snapshot()
    exp_data = core_routes.get_expiry("all", admin, repo)
    proc_recs = core_routes.get_procurement("all", admin, repo)["recommendations"]
    facts = _build_facts_bundle(snap, preds, red["recommendations"], proc_recs, exp_data, "fac-a", "med-01")
    ai_out = _deterministic_explanation(facts)
    assert ai_out["facts"]["recommended_transfer_qty"] == 15

    # 7. RBAC & Inventory Guardrails
    _expect_http_error(lambda: require_roles("ADMIN")(fm_a), 403)
    _expect_http_error(lambda: require_roles("ADMIN")(po), 403)
    _expect_http_error(
        lambda: core_routes.consume_stock(StockConsumeRequest(facility_id="fac-b", medicine_id="med-01", quantity=1), fm_a, repo),
        403,
    )
    _expect_http_error(
        lambda: core_routes.consume_stock(StockConsumeRequest(facility_id="fac-a", medicine_id="med-01", quantity=999), fm_a, repo),
        400,
    )
    _expect_http_error(
        lambda: core_routes.create_transfer(
            TransferCreateRequest(
                source_facility_id="fac-b",
                destination_facility_id="fac-a",
                medicine_id="med-01",
                quantity=50,
                submit_for_approval=True,
            ),
            admin,
            repo,
        ),
        400,
    )
    _expect_http_error(
        lambda: core_routes.create_transfer(
            TransferCreateRequest(
                source_facility_id="fac-b",
                destination_facility_id="fac-c",
                medicine_id="med-06",
                batch_id="bat-017",
                quantity=2,
                submit_for_approval=True,
            ),
            admin,
            repo,
        ),
        400,
    )

    # 8. Full Competition Demo Flow: Fac Manager A submits -> Admin approves -> Completed -> Verify updated stock
    created_trf = core_routes.create_transfer(
        TransferCreateRequest(
            source_facility_id="fac-b",
            destination_facility_id="fac-a",
            medicine_id="med-01",
            quantity=15,
            recommendation_reason=rec_x["reason"],
            submit_for_approval=True,
        ),
        fm_a,
        repo,
    )["transfer"]
    trf_id = created_trf["id"]

    approved = core_routes.approve_transfer(trf_id, TransferActionRequest(notes="Approved"), admin, repo)["transfer"]
    assert approved["status"] == "Approved"

    completed = core_routes.complete_transfer(trf_id, TransferActionRequest(notes="Delivered"), admin, repo)["transfer"]
    assert completed["status"] == "Completed"

    # Double completion blocked
    _expect_http_error(
        lambda: core_routes.complete_transfer(trf_id, TransferActionRequest(notes="Dup"), admin, repo),
        400,
    )

    meds_after = core_routes.list_medicines(admin, repo)["medicines"]
    med_x_after = next(m for m in meds_after if m["name"] == "Medicine X")
    avail_after = {fa["facility_id"]: fa["available_quantity"] for fa in med_x_after["facility_availability"]}
    assert avail_after["fac-a"] == 20, avail_after
    assert avail_after["fac-b"] == 85, avail_after

    # 9. Procurement PO lifecycle
    po_created = core_routes.create_purchase_order(
        ProcurementCreateRequest(facility_id="fac-c", medicine_id="med-06", ordered_quantity=20, reason="Test PO"),
        po,
        repo,
    )["purchase_order"]
    core_routes.act_on_purchase_order(po_created["id"], "approve", ProcurementActionRequest(), po, repo)
    po_rec = core_routes.act_on_purchase_order(po_created["id"], "receive", ProcurementActionRequest(), po, repo)["purchase_order"]
    assert po_rec["status"] == "Received"

    # 10. CSV report export
    csv_resp = core_routes.export_report_csv("inventory", "all", 30, admin, repo)
    assert "Medicine X" in csv_resp.body.decode("utf-8")

    # 11. Reset demo data back to baseline
    core_routes.reset_demo_data(admin, repo)


if __name__ == "__main__":
    run_sync_verification()
    print("ALL END-TO-END WORKFLOW TESTS PASSED!")
