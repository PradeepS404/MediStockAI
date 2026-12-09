from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional


def compute_procurement_recommendations(
    snapshot: Dict[str, Any],
    predictions: List[Dict[str, Any]],
    redistribution_recs: List[Dict[str, Any]],
    facility_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Generate intelligent procurement recommendations considering:
    - Existing available stock
    - Confirmed incoming purchase orders
    - Forecast demand over (lead_time + review_period) + safety stock
    - Feasible, timely redistribution alternatives & cost comparison
    """
    today = date.today()
    medicines_map = {m["id"]: m for m in snapshot["medicines"]}
    suppliers = snapshot.get("suppliers", [])
    default_supplier = suppliers[0] if suppliers else None

    redist_map = {(r["destination_facility_id"], r["medicine_id"]): r for r in redistribution_recs}

    # Existing active POs (Recommended, Pending Approval, Approved, Ordered)
    open_po_map: Dict[tuple, int] = {}
    for po in snapshot.get("purchase_orders", []):
        if po["status"] in ("Recommended", "Pending Approval", "Approved", "Ordered"):
            k = (po["facility_id"], po["medicine_id"])
            open_po_map[k] = open_po_map.get(k, 0) + max(0, po["ordered_quantity"] - po.get("received_quantity", 0))

    recommendations: List[Dict[str, Any]] = []

    for pred in predictions:
        fid = pred["facility_id"]
        mid = pred["medicine_id"]
        if facility_id and facility_id != "all" and fid != facility_id:
            continue

        med = medicines_map.get(mid)
        if not med:
            continue

        adc = pred["average_daily_consumption"]
        available = pred["available_stock"]
        safety = pred["safety_stock"]
        lead_time = pred["supplier_lead_time_days"]
        incoming = pred["incoming_quantity"]
        open_po_qty = open_po_map.get((fid, mid), 0)
        reorder_point = pred["reorder_point"]

        # Expected demand over replenishment cycle (lead_time + 14 days review)
        review_days = 14
        expected_demand = round(adc * (lead_time + review_days), 1)
        gross_needed = max(0, int(round(expected_demand + safety - available - open_po_qty)))

        if gross_needed <= 0 and available > reorder_point:
            continue
        if pred["risk_category"] == "LOW" and available > reorder_point:
            continue

        # Check if feasible timely redistribution covers this need
        r_rec = redist_map.get((fid, mid))
        redist_qty = 0
        redist_timely = False
        if r_rec:
            redist_qty = r_rec["best_source"]["recommended_quantity"]
            redist_timely = r_rec["best_source"]["arrives_before_shortage"]

        # Net procurement quantity after timely redistribution
        net_needed = max(0, gross_needed - (redist_qty if redist_timely else 0))

        # Cost & feasibility comparison
        unit_cost = float(med.get("unit_cost", 10.0))
        est_proc_cost = round(net_needed * unit_cost, 2)
        transfer_logistics_est = 18.0 if redist_qty > 0 else 0.0

        if redist_timely and available + redist_qty >= reorder_point and net_needed == 0:
            decision_type = "REDISTRIBUTION_SUFFICIENT"
            rationale = (
                f"Timely redistribution of {redist_qty} {med['unit_of_measurement']} from "
                f"{r_rec['best_source']['source_facility_name']} ({r_rec['best_source']['transport_time_days']}d transit, "
                f"est. ${transfer_logistics_est:.2f} logistics) resolves the shortage without new external procurement."
            )
        elif redist_qty > 0 and net_needed > 0:
            decision_type = "HYBRID_REDISTRIBUTION_AND_PROCUREMENT"
            rationale = (
                f"Redistribution supplies {redist_qty} {med['unit_of_measurement']} rapidly "
                f"({r_rec['best_source']['transport_time_days']}d) to bridge immediate risk, while procuring "
                f"{net_needed} {med['unit_of_measurement']} (${est_proc_cost:.2f}, {lead_time}d supplier lead time) "
                f"restores full safety and cycle stock."
            )
        elif net_needed > 0:
            decision_type = "PROCUREMENT_REQUIRED"
            rationale = (
                f"No sufficient transferable network surplus available. Procure {net_needed} {med['unit_of_measurement']} "
                f"(${est_proc_cost:.2f}, {lead_time}d lead time) to cover {lead_time + review_days}-day demand "
                f"({expected_demand:.0f} units) plus safety stock ({safety})."
            )
        else:
            continue

        # Suggested reorder date
        if adc > 0 and available > reorder_point:
            days_until_rop = max(0, int((available - reorder_point) / adc))
            suggested_date = (today + timedelta(days=days_until_rop)).isoformat()
        else:
            suggested_date = today.isoformat()

        recommendations.append({
            "id": f"rec-po-{fid}-{mid}",
            "facility_id": fid,
            "facility_code": pred["facility_code"],
            "facility_name": pred["facility_name"],
            "medicine_id": mid,
            "medicine_code": med["medicine_code"],
            "medicine_name": med["name"],
            "unit_of_measurement": med["unit_of_measurement"],
            "risk_category": pred["risk_category"],
            "current_stock": available,
            "average_daily_consumption": adc,
            "safety_stock": safety,
            "reorder_point": reorder_point,
            "supplier_lead_time_days": lead_time,
            "expected_demand": expected_demand,
            "incoming_quantity": incoming,
            "open_po_quantity": open_po_qty,
            "redistributable_quantity": redist_qty,
            "redistribution_timely": redist_timely,
            "recommended_purchase_quantity": net_needed,
            "gross_replenishment_quantity": gross_needed,
            "unit_cost": unit_cost,
            "estimated_cost": est_proc_cost,
            "suggested_reorder_date": suggested_date,
            "suggested_supplier_id": default_supplier["id"] if default_supplier else None,
            "suggested_supplier_name": default_supplier["name"] if default_supplier else "Primary Supplier",
            "decision_type": decision_type,
            "rationale": rationale,
        })

    sev_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    recommendations.sort(key=lambda r: (sev_order.get(r["risk_category"], 9), -r["recommended_purchase_quantity"]))
    return recommendations

