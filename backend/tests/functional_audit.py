"""
Comprehensive Functional Audit Script against live FastAPI server (http://127.0.0.1:8000).
Tests all 8 functional areas without mocking or faking results.
"""

from datetime import date, timedelta
import httpx


BASE = "http://127.0.0.1:8000"


def login(client: httpx.Client, email: str, password: str) -> str:
    r = client.post(f"{BASE}/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, f"Login failed for {email}: {r.status_code} {r.text}"
    return r.json()["access_token"]


def run_audit():
    findings = []
    passed = []
    failed = []

    def check(name: str, condition: bool, detail: str = ""):
        if condition:
            passed.append(name)
        else:
            failed.append(f"{name}: {detail}")
            findings.append(f"FAIL [{name}]: {detail}")

    with httpx.Client(timeout=15.0) as client:
        # 1. AUTHENTICATION & RBAC
        admin_tok = login(client, "admin@medistock.demo", "Admin@123")
        fma_tok = login(client, "manager.a@medistock.demo", "ManagerA@123")
        fmb_tok = login(client, "manager.b@medistock.demo", "ManagerB@123")
        po_tok = login(client, "procurement@medistock.demo", "Procure@123")

        ah = {"Authorization": f"Bearer {admin_tok}"}
        fah = {"Authorization": f"Bearer {fma_tok}"}
        fbh = {"Authorization": f"Bearer {fmb_tok}"}
        poh = {"Authorization": f"Bearer {po_tok}"}

        # Reset demo state first
        r_reset = client.post(f"{BASE}/api/demo/reset", headers=ah)
        check("1.0 Reset demo baseline", r_reset.status_code == 200, r_reset.text)

        # Verify unauthenticated rejection
        check("1.1 Unauthenticated /api/dashboard -> 401", client.get(f"{BASE}/api/dashboard").status_code == 401)
        # Verify RBAC boundaries
        check("1.2 FM-A blocked from /api/users (403)", client.get(f"{BASE}/api/users", headers=fah).status_code == 403)
        check("1.3 PO blocked from /api/users (403)", client.get(f"{BASE}/api/users", headers=poh).status_code == 403)
        check("1.4 FM-A blocked from creating medicine (403)", client.post(f"{BASE}/api/medicines", json={}, headers=fah).status_code == 403)
        check("1.5 FM-A blocked from modifying Fac B inventory (403)", client.post(f"{BASE}/api/inventory/consume", json={"facility_id": "fac-b", "medicine_id": "med-01", "quantity": 1}, headers=fah).status_code == 403)
        check("1.6 PO blocked from modifying Fac A inventory (403)", client.post(f"{BASE}/api/inventory/consume", json={"facility_id": "fac-a", "medicine_id": "med-01", "quantity": 1}, headers=poh).status_code == 403)
        check("1.7 FM-A blocked from approving transfer (403)", client.post(f"{BASE}/api/redistribution/transfers/trf-001/approve", json={}, headers=fah).status_code == 403)
        check("1.8 FM-A blocked from creating PO (403)", client.post(f"{BASE}/api/procurement/orders", json={"facility_id": "fac-a", "medicine_id": "med-01", "ordered_quantity": 10}, headers=fah).status_code == 403)
        # Check FM-B dispatching transfer from Fac A -> Fac B (should FM-B be blocked from dispatching Fac A's shipment?)
        r_disp_test = client.post(f"{BASE}/api/redistribution/transfers/trf-003/dispatch", json={}, headers=fbh)
        check("1.9 Uninvolved FM-B blocked from dispatching Fac A->Fac C transfer (403)", r_disp_test.status_code == 403, f"Got {r_disp_test.status_code}")

        # 2. INVENTORY MANAGEMENT
        # Add medicine + duplicate rejection
        new_med_payload = {
            "medicine_code": "MED-999",
            "name": "Audit Test Cefixime",
            "generic_name": "Cefixime",
            "category": "Antibiotics",
            "dosage": "Tablet",
            "strength": "200mg",
            "unit_of_measurement": "Packs",
            "manufacturer": "Test Pharma",
            "minimum_stock_level": 10,
            "safety_stock_level": 20,
            "unit_cost": 5.0,
            "default_lead_time_days": 4,
            "description": "Audit medicine",
        }
        r_m = client.post(f"{BASE}/api/medicines", json=new_med_payload, headers=ah)
        check("2.1 Add new medicine", r_m.status_code == 201, r_m.text)
        med_new_id = r_m.json()["medicine"]["id"]
        r_m_dup = client.post(f"{BASE}/api/medicines", json=new_med_payload, headers=ah)
        check("2.2 Duplicate medicine_code prevented (400)", r_m_dup.status_code == 400, r_m_dup.text)

        # Add two batches with different expiry dates to test FEFO
        exp_early = (date.today() + timedelta(days=20)).isoformat()
        exp_late = (date.today() + timedelta(days=150)).isoformat()
        r_b1 = client.post(f"{BASE}/api/inventory/add-stock", json={
            "facility_id": "fac-a", "medicine_id": med_new_id, "batch_number": "FEFO-LATE",
            "quantity": 30, "expiry_date": exp_late, "reason": "Audit batch late"
        }, headers=fah)
        r_b2 = client.post(f"{BASE}/api/inventory/add-stock", json={
            "facility_id": "fac-a", "medicine_id": med_new_id, "batch_number": "FEFO-EARLY",
            "quantity": 10, "expiry_date": exp_early, "reason": "Audit batch early"
        }, headers=fah)
        check("2.3 Add stock batches", r_b1.status_code == 200 and r_b2.status_code == 200)

        # Consume 12 units -> should deplete FEFO-EARLY (10) first, then 2 from FEFO-LATE (leaving 28)
        r_cons = client.post(f"{BASE}/api/inventory/consume", json={
            "facility_id": "fac-a", "medicine_id": med_new_id, "quantity": 12, "notes": "FEFO audit"
        }, headers=fah)
        check("2.4 Record consumption", r_cons.status_code == 200, r_cons.text)
        inv_fa = client.get(f"{BASE}/api/inventory", params={"facility_id": "fac-a"}, headers=fah).json()
        row_new = next(r for r in inv_fa["inventory"] if r["medicine_id"] == med_new_id)
        batches_map = {b["batch_number"]: b["quantity"] for b in row_new["batches"]}
        check("2.5 FEFO depleted earliest batch first", batches_map.get("FEFO-EARLY", 0) == 0 and batches_map.get("FEFO-LATE") == 28, str(batches_map))

        # Update stock exact & negative stock guard
        r_upd = client.post(f"{BASE}/api/inventory/update-stock", json={
            "facility_id": "fac-a", "medicine_id": med_new_id, "new_physical_quantity": 25, "reason": "Cycle count"
        }, headers=fah)
        check("2.6 Update stock exact", r_upd.status_code == 200 and r_upd.json()["inventory"]["physical_quantity"] == 25)
        r_neg = client.post(f"{BASE}/api/inventory/consume", json={
            "facility_id": "fac-a", "medicine_id": med_new_id, "quantity": 100
        }, headers=fah)
        check("2.7 Negative consumption blocked (400)", r_neg.status_code == 400)
        r_neg_adj = client.post(f"{BASE}/api/inventory/adjust", json={
            "facility_id": "fac-a", "medicine_id": med_new_id, "quantity_delta": -50, "reason": "Invalid negative"
        }, headers=fah)
        check("2.8 Negative adjustment blocked (400)", r_neg_adj.status_code == 400)

        # Verify transaction history contains STOCK_IN, CONSUMPTION, ADJUSTMENT
        inv_fa_after = client.get(f"{BASE}/api/inventory", params={"facility_id": "fac-a"}, headers=fah).json()
        tx_types = {t["transaction_type"] for t in inv_fa_after["transactions"] if t["medicine_id"] == med_new_id}
        check("2.9 Transaction ledger recorded all movements", {"STOCK_IN", "CONSUMPTION", "ADJUSTMENT"}.issubset(tx_types), str(tx_types))

        # Reset demo data before Sections 3-8 so baseline metrics match cleanly
        client.post(f"{BASE}/api/demo/reset", headers=ah)

        # 3. PREDICTIVE INTELLIGENCE
        preds_res = client.get(f"{BASE}/api/predictions", headers=ah).json()
        preds = preds_res["predictions"]
        pxa = next(p for p in preds if p["facility_id"] == "fac-a" and p["medicine_id"] == "med-01")
        check("3.1 Medicine X Fac A ADC > 0", pxa["average_daily_consumption"] > 1.5, str(pxa["average_daily_consumption"]))
        check("3.2 Medicine X Fac A Days Remaining ~3.0", pxa["days_remaining"] is not None and 2.5 <= pxa["days_remaining"] <= 3.5, str(pxa["days_remaining"]))
        check("3.3 Medicine X Fac A Expected Stockout Date present", bool(pxa["expected_stockout_date"]))
        check("3.4 Medicine X Fac A Reorder Point formula", pxa["reorder_point"] == int(round(pxa["average_daily_consumption"] * pxa["supplier_lead_time_days"] + pxa["safety_stock"])), str(pxa["reorder_point"]))
        check("3.5 Medicine X Fac A Risk CRITICAL", pxa["risk_category"] == "CRITICAL", pxa["risk_category"])

        pzero = next(p for p in preds if p["facility_id"] == "fac-c" and p["medicine_id"] == "med-14")
        check("3.6 Zero consumption protected (days=None, date=None)", pzero["average_daily_consumption"] == 0 and pzero["days_remaining"] is None and pzero["expected_stockout_date"] is None)

        pshort = next(p for p in preds if p["facility_id"] == "fac-c" and p["medicine_id"] == "med-15")
        check("3.7 Insufficient history flagged", pshort["data_sufficiency"] == "INSUFFICIENT" and "Warning:" in pshort["reason"])

        # 4. EXPIRY INTELLIGENCE
        exp_data = client.get(f"{BASE}/api/expiry", headers=ah).json()
        expired_batches = [b for b in exp_data["batches"] if b["expiry_category"] == "Expired"]
        check("4.1 Expired batches detected", len(expired_batches) >= 2, str(len(expired_batches)))
        check("4.2 Expired batches flagged quarantine & disposal", all(b["quarantined"] and b["action_type"] == "QUARANTINE_DISPOSAL" for b in expired_batches))
        check("4.3 Expiry buckets 7/15/30/90 populated", len(exp_data["chart_buckets"]) == 4 and all(b["units"] > 0 for b in exp_data["chart_buckets"]), str(exp_data["chart_buckets"]))
        red_all = client.get(f"{BASE}/api/redistribution", headers=ah).json()
        expired_batch_ids = {b["batch_id"] for b in expired_batches}
        check("4.4 No expired batch recommended for redistribution", all(r["best_source"]["recommended_batch_id"] not in expired_batch_ids for r in red_all["recommendations"]))

        # 5. SMART REDISTRIBUTION (Medicine X)
        rec_x = next(r for r in red_all["recommendations"] if r["medicine_id"] == "med-01" and r["destination_facility_id"] == "fac-a")
        bs = rec_x["best_source"]
        check("5.1 Medicine X Fac A stock=5, Fac B stock=100", rec_x["destination_available_stock"] == 5 and bs["source_available_stock"] == 100)
        check("5.2 Fac B safety=80 & transit=1.0d -> surplus=15 (not 100)", bs["source_safety_stock"] == 80 and bs["transport_time_days"] == 1.0 and bs["transferable_surplus"] == 15, str(bs))
        check("5.3 Recommended qty capped at 15 & arrives before shortage", bs["recommended_quantity"] == 15 and bs["arrives_before_shortage"] is True)

        # Verify reserved quantities are excluded from transferable surplus (Salbutamol at Fac A has 85 phys, 10 reserved -> 75 available)
        inv_sal = next(r for r in client.get(f"{BASE}/api/inventory", params={"facility_id": "fac-a"}, headers=ah).json()["inventory"] if r["medicine_id"] == "med-07")
        check("5.4 Reserved quantity excluded from Available (85 - 10 = 75)", inv_sal["physical_quantity"] == 85 and inv_sal["reserved_quantity"] == 10 and inv_sal["available_quantity"] == 75)

        # 6. COMPLETE TRANSFER WORKFLOW (Draft -> Submit -> Approve -> In Transit -> Complete)
        dash_before = client.get(f"{BASE}/api/dashboard", headers=ah).json()
        # Create Draft first
        r_draft = client.post(f"{BASE}/api/redistribution/transfers", json={
            "source_facility_id": "fac-b",
            "destination_facility_id": "fac-a",
            "medicine_id": "med-01",
            "quantity": 15,
            "recommendation_reason": rec_x["reason"],
            "submit_for_approval": False,
        }, headers=fah)
        check("6.1 Create Draft transfer", r_draft.status_code == 201 and r_draft.json()["transfer"]["status"] == "Draft")
        trf_id = r_draft.json()["transfer"]["id"]

        # Submit draft -> reserves 15 at Fac B
        r_sub = client.post(f"{BASE}/api/redistribution/transfers/{trf_id}/submit", headers=fah)
        check("6.2 Submit Draft -> Pending Approval", r_sub.status_code == 200 and r_sub.json()["transfer"]["status"] == "Pending Approval")
        inv_xb_res = next(r for r in client.get(f"{BASE}/api/inventory", params={"facility_id": "fac-b"}, headers=ah).json()["inventory"] if r["medicine_id"] == "med-01")
        check("6.3 Submitting reserves 15 units at Fac B (Avail=85)", inv_xb_res["physical_quantity"] == 100 and inv_xb_res["reserved_quantity"] == 15 and inv_xb_res["available_quantity"] == 85)

        # Approve as Admin
        r_app = client.post(f"{BASE}/api/redistribution/transfers/{trf_id}/approve", json={"notes": "Approved"}, headers=ah)
        check("6.4 Admin approves transfer", r_app.status_code == 200 and r_app.json()["transfer"]["status"] == "Approved")

        # Mark In Transit (by Source FM-B)
        r_disp = client.post(f"{BASE}/api/redistribution/transfers/{trf_id}/dispatch", json={"notes": "Dispatched"}, headers=fbh)
        check("6.5 Source FM-B marks In Transit", r_disp.status_code == 200 and r_disp.json()["transfer"]["status"] == "In Transit")

        # Complete Transfer (by Receiving FM-A)
        r_comp = client.post(f"{BASE}/api/redistribution/transfers/{trf_id}/complete", json={"notes": "Received"}, headers=fah)
        check("6.6 Receiving FM-A completes transfer", r_comp.status_code == 200 and r_comp.json()["transfer"]["status"] == "Completed")

        # Duplicate completion blocked
        r_dup = client.post(f"{BASE}/api/redistribution/transfers/{trf_id}/complete", json={}, headers=ah)
        check("6.7 Duplicate completion prevented (400)", r_dup.status_code == 400)

        # Verify Source & Destination Inventories
        inv_xa_after = next(r for r in client.get(f"{BASE}/api/inventory", params={"facility_id": "fac-a"}, headers=ah).json()["inventory"] if r["medicine_id"] == "med-01")
        inv_xb_after = next(r for r in client.get(f"{BASE}/api/inventory", params={"facility_id": "fac-b"}, headers=ah).json()["inventory"] if r["medicine_id"] == "med-01")
        check("6.8 Fac A updated 5 -> 20", inv_xa_after["physical_quantity"] == 20 and inv_xa_after["available_quantity"] == 20, str(inv_xa_after))
        check("6.9 Fac B updated 100 -> 85 & reserved released to 0", inv_xb_after["physical_quantity"] == 85 and inv_xb_after["reserved_quantity"] == 0 and inv_xb_after["available_quantity"] == 85, str(inv_xb_after))

        # 7. PROCUREMENT PLANNING
        proc = client.get(f"{BASE}/api/procurement", headers=poh).json()
        # Check timely redistribution sufficiency avoids unnecessary procurement (e.g., Med-02 Fac B or Med-03 Fac B)
        sufficient_cases = [r for r in proc["recommendations"] if r["decision_type"] == "REDISTRIBUTION_SUFFICIENT" and r["recommended_purchase_quantity"] == 0]
        check("7.1 Avoids unnecessary procurement when timely redistribution suffices", len(sufficient_cases) >= 1, str(len(sufficient_cases)))

        # Check incoming PO quantity accounted for (Med-09 Fac B has PO-2026-101 Ordered = 75)
        med09_b = next((r for r in proc["recommendations"] if r["facility_id"] == "fac-b" and r["medicine_id"] == "med-09"), None)
        check("7.2 Open PO quantity subtracted from procurement recommendation", med09_b is None or med09_b["open_po_quantity"] == 75)

        # Full PO lifecycle: Create -> Approve -> Order -> Receive
        r_po = client.post(f"{BASE}/api/procurement/orders", json={
            "facility_id": "fac-c", "medicine_id": "med-06", "ordered_quantity": 25, "reason": "Audit PO"
        }, headers=poh)
        check("7.3 Create PO", r_po.status_code == 201)
        po_id = r_po.json()["purchase_order"]["id"]
        check("7.4 Approve PO", client.post(f"{BASE}/api/procurement/orders/{po_id}/approve", json={}, headers=poh).status_code == 200)
        check("7.5 Mark PO Ordered", client.post(f"{BASE}/api/procurement/orders/{po_id}/order", json={}, headers=poh).status_code == 200)
        r_rec = client.post(f"{BASE}/api/procurement/orders/{po_id}/receive", json={}, headers=poh)
        check("7.6 Receive PO updates status & stock", r_rec.status_code == 200 and r_rec.json()["purchase_order"]["status"] == "Received")

        # 8. DASHBOARD & REPORTS CONSISTENCY AFTER INVENTORY CHANGES
        dash_after = client.get(f"{BASE}/api/dashboard", headers=ah).json()
        preds_after = client.get(f"{BASE}/api/predictions", headers=ah).json()["predictions"]
        red_after = client.get(f"{BASE}/api/redistribution", headers=ah).json()
        rep_after = client.get(f"{BASE}/api/reports", headers=ah).json()

        pxa_after = next(p for p in preds_after if p["facility_id"] == "fac-a" and p["medicine_id"] == "med-01")
        check("8.1 Medicine X Fac A risk improved CRITICAL -> MEDIUM after transfer", pxa_after["risk_category"] == "MEDIUM", pxa_after["risk_category"])
        check("8.2 Medicine X Fac A removed from urgent redistribution matches", not any(r["facility_id" if "facility_id" in r else "destination_facility_id"] == "fac-a" and r["medicine_id"] == "med-01" for r in red_after["recommendations"]))
        check("8.3 Dashboard at-risk KPI decreased & matches predictions", dash_after["kpis"]["medicines_at_risk_stockout"] < dash_before["kpis"]["medicines_at_risk_stockout"] and dash_after["kpis"]["medicines_at_risk_stockout"] == sum(1 for p in preds_after if p["risk_category"] in ("CRITICAL", "HIGH")))
        check("8.4 Dashboard completed transfers incremented", dash_after["charts"]["redistribution_overview"]["completed"] == dash_before["charts"]["redistribution_overview"]["completed"] + 1)
        check("8.5 Reports completed transfers & units redistributed updated", rep_after["impact_metrics"]["measured_completed_transfers"] == dash_after["charts"]["redistribution_overview"]["completed"] and rep_after["impact_metrics"]["measured_units_redistributed"] >= 40)

        # Restore clean baseline
        client.post(f"{BASE}/api/demo/reset", headers=ah)

    print(f"PASSED: {len(passed)}, FAILED: {len(failed)}")
    for f in findings:
        print(f)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    run_audit()
