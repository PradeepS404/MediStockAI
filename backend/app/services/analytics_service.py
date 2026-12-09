from __future__ import annotations

from datetime import date, timedelta
import threading
from typing import Any, Dict, List, Optional, Tuple

from app.forecasting.engine import compute_predictions
from app.intelligence.expiry_engine import analyze_expiry
from app.procurement.engine import compute_procurement_recommendations
from app.redistribution.engine import compute_redistribution_recommendations

_CACHE_LOCK = threading.Lock()
_CACHE_KEY: Optional[Tuple[int, str]] = None
_CACHE_DATA: Dict[str, Any] = {}


def get_cached_network_analytics(snapshot: Dict[str, Any], state_version: Optional[int] = None) -> Dict[str, Any]:
    """
    Compute and cache full-network predictions, expiry, redistribution, and procurement
    keyed by (state_version, today_iso). Avoids redundant O(N) Pandas/Sklearn runs on read requests.
    """
    global _CACHE_KEY, _CACHE_DATA
    today_iso = date.today().isoformat()
    if state_version is not None:
        key = (state_version, today_iso)
        with _CACHE_LOCK:
            if _CACHE_KEY == key and _CACHE_DATA:
                return _CACHE_DATA

    all_preds = compute_predictions(snapshot)
    expiry = analyze_expiry(snapshot, all_preds)
    redist_recs = compute_redistribution_recommendations(snapshot, all_preds)
    proc_recs = compute_procurement_recommendations(snapshot, all_preds, redist_recs)

    bundle = {
        "predictions": all_preds,
        "expiry": expiry,
        "redist_recs": redist_recs,
        "proc_recs": proc_recs,
    }
    if state_version is not None:
        with _CACHE_LOCK:
            _CACHE_KEY = (state_version, today_iso)
            _CACHE_DATA = bundle
    return bundle


def build_dashboard_payload(
    snapshot: Dict[str, Any],
    facility_id: Optional[str] = None,
    state_version: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Derive all Dashboard KPIs, 6 charts, and AI recommendation cards
    from the exact same centralized snapshot and intelligence engines.
    """
    today = date.today()
    fid_filter = facility_id if facility_id and facility_id != "all" else None

    bundle = get_cached_network_analytics(snapshot, state_version=state_version)
    all_predictions = bundle["predictions"]
    if fid_filter:
        predictions = [p for p in all_predictions if p["facility_id"] == fid_filter]
        expiry = analyze_expiry(snapshot, all_predictions, facility_id=fid_filter)
        redist_recs = [r for r in bundle["redist_recs"] if r["destination_facility_id"] == fid_filter]
        proc_recs = [pr for pr in bundle["proc_recs"] if pr["facility_id"] == fid_filter]
    else:
        predictions = all_predictions
        expiry = bundle["expiry"]
        redist_recs = bundle["redist_recs"]
        proc_recs = bundle["proc_recs"]

    active_medicines = [m for m in snapshot["medicines"] if m.get("status") == "active"]
    at_risk_items = [p for p in predictions if p["risk_category"] in ("CRITICAL", "HIGH")]
    critical_items = [p for p in predictions if p["risk_category"] == "CRITICAL"]

    pending_transfers = [
        t for t in snapshot.get("stock_transfers", [])
        if t["status"] in ("Pending Approval", "Approved", "In Transit")
        and (not fid_filter or t["source_facility_id"] == fid_filter or t["destination_facility_id"] == fid_filter)
    ]

    pending_pos = [
        po for po in snapshot.get("purchase_orders", [])
        if po["status"] in ("Recommended", "Pending Approval")
        and (not fid_filter or po["facility_id"] == fid_filter)
    ]

    # KPI Cards (all dynamically derived)
    kpis = {
        "total_medicines_tracked": len(active_medicines),
        "medicines_at_risk_stockout": len(at_risk_items),
        "critical_stockout_count": len(critical_items),
        "medicines_expiring_soon": expiry["summary"]["expiring_soon_batch_count"],
        "expiring_30_days_units": expiry["summary"]["expiring_30_days_units"],
        "pending_redistribution_requests": len([t for t in snapshot.get("stock_transfers", []) if t["status"] == "Pending Approval" and (not fid_filter or t["source_facility_id"] == fid_filter or t["destination_facility_id"] == fid_filter)]),
        "recommended_redistribution_opportunities": len(redist_recs),
        "pending_procurement_requests": len(pending_pos),
        "recommended_procurement_opportunities": len([pr for pr in proc_recs if pr["recommended_purchase_quantity"] > 0]),
    }

    # Chart A: Predictive Stockout Trend (LINE CHART - Today, 3 days, 7 days, 14 days)
    # Focus on the top critical/high item (or aggregated at-risk items) + allow item selector
    focus_pred = predictions[0] if predictions else None
    trend_series = []
    for idx, horizon in enumerate((0, 3, 7, 14)):
        label = "Today" if horizon == 0 else f"{horizon} days"
        total_rem = 0.0
        total_cons = 0.0
        for p in predictions:
            pt = p["projection_points"][idx]
            total_rem += pt["projected_remaining_stock"]
            total_cons += pt["projected_consumption"]
        trend_series.append({
            "label": label,
            "horizon_days": horizon,
            "projected_remaining_stock": round(total_rem, 1),
            "cumulative_consumption": round(total_cons, 1),
            "focus_medicine_name": focus_pred["medicine_name"] if focus_pred else "N/A",
            "focus_remaining": focus_pred["projection_points"][idx]["projected_remaining_stock"] if focus_pred else 0,
            "focus_consumption": focus_pred["projection_points"][idx]["projected_consumption"] if focus_pred else 0,
        })

    # Chart B: Facility-wise Inventory (BAR CHART comparing Facility A, B, C)
    facilities_map = {f["id"]: f for f in snapshot["facilities"]}
    fac_totals: Dict[str, Dict[str, Any]] = {}
    for f in snapshot["facilities"]:
        if f.get("status") != "active":
            continue
        fac_totals[f["id"]] = {
            "facility_id": f["id"],
            "facility_code": f["code"],
            "facility_name": f["name"],
            "available_stock": 0,
            "reserved_stock": 0,
            "physical_stock": 0,
        }
    for inv in snapshot.get("inventory", []):
        fid = inv["facility_id"]
        if fid in fac_totals:
            phys = int(inv["physical_quantity"])
            resv = int(inv["reserved_quantity"])
            fac_totals[fid]["physical_stock"] += phys
            fac_totals[fid]["reserved_stock"] += resv
            fac_totals[fid]["available_stock"] += max(0, phys - resv)
    facility_inventory_chart = list(fac_totals.values())

    # Chart C: Inventory Health Distribution (DONUT CHART)
    health_counts = {
        "Healthy Stock": 0,
        "Low Stock": 0,
        "Critical Stock": 0,
        "Out of Stock": 0,
    }
    for p in predictions:
        status_lbl = p["stock_status"]
        if status_lbl in health_counts:
            health_counts[status_lbl] += 1
    health_distribution_chart = [
        {"name": k, "value": v} for k, v in health_counts.items()
    ]

    # Chart D: Medicine Expiry Analysis (BAR CHART - 7, 15, 30, 90 days)
    expiry_chart = expiry["chart_buckets"]

    # Chart E: Consumption Trend (LINE CHART - Historical 14d + Projected 7d)
    cons_by_date: Dict[str, int] = {}
    for c in snapshot.get("consumption_records", []):
        if fid_filter and c["facility_id"] != fid_filter:
            continue
        cons_by_date[c["consumed_date"]] = cons_by_date.get(c["consumed_date"], 0) + int(c["quantity"])

    avg_network_daily = sum(p["average_daily_consumption"] for p in predictions)
    consumption_trend_chart = []
    for d_off in range(-13, 1):
        d_str = (today + timedelta(days=d_off)).isoformat()
        consumption_trend_chart.append({
            "date": d_str[5:],
            "full_date": d_str,
            "historical": cons_by_date.get(d_str, 0),
            "projected": round(avg_network_daily, 1) if d_off == 0 else None,
        })
    for d_off in (3, 7, 14):
        d_str = (today + timedelta(days=d_off)).isoformat()
        consumption_trend_chart.append({
            "date": f"+{d_off}d",
            "full_date": d_str,
            "historical": None,
            "projected": round(avg_network_daily, 1),
        })

    # Chart F: Redistribution Overview
    trf_list = [
        t for t in snapshot.get("stock_transfers", [])
        if not fid_filter or t["source_facility_id"] == fid_filter or t["destination_facility_id"] == fid_filter
    ]
    redistribution_overview = {
        "pending": sum(1 for t in trf_list if t["status"] in ("Draft", "Pending Approval")),
        "approved": sum(1 for t in trf_list if t["status"] in ("Approved", "In Transit")),
        "completed": sum(1 for t in trf_list if t["status"] == "Completed"),
        "rejected": sum(1 for t in trf_list if t["status"] in ("Rejected", "Cancelled")),
    }

    # AI Recommendation Cards (Top 6 actionable items derived from predictions + redistribution + procurement)
    ai_cards: List[Dict[str, Any]] = []
    for r in redist_recs[:4]:
        bs = r["best_source"]
        days_txt = f"{r['destination_days_remaining']:.1f} days" if r["destination_days_remaining"] is not None else "0 days"
        ai_cards.append({
            "id": r["id"],
            "severity": r["severity"],
            "medicine_id": r["medicine_id"],
            "medicine_name": r["medicine_name"],
            "facility_id": r["destination_facility_id"],
            "facility_name": r["destination_facility_name"],
            "headline": f"{r['destination_facility_code']} may run out of {r['medicine_name']} in {days_txt}.",
            "reason": r["reason"],
            "recommended_action": (
                f"Transfer {bs['recommended_quantity']} eligible {r['unit_of_measurement']} from "
                f"{bs['source_facility_code']} ({bs['transport_time_days']}d transit) after safety-stock "
                f"({bs['source_safety_stock']}) and expiry validation."
            ),
            "action_type": "REDISTRIBUTION",
            "source_facility_id": bs["source_facility_id"],
            "recommended_quantity": bs["recommended_quantity"],
        })

    # Add procurement-only critical cards if not covered by redistribution
    covered_keys = {(c["facility_id"], c["medicine_id"]) for c in ai_cards}
    for pr in proc_recs:
        if (pr["facility_id"], pr["medicine_id"]) in covered_keys:
            continue
        if pr["recommended_purchase_quantity"] <= 0:
            continue
        ai_cards.append({
            "id": pr["id"],
            "severity": pr["risk_category"],
            "medicine_id": pr["medicine_id"],
            "medicine_name": pr["medicine_name"],
            "facility_id": pr["facility_id"],
            "facility_name": pr["facility_name"],
            "headline": f"{pr['facility_code']} needs replenishment of {pr['medicine_name']} ({pr['current_stock']} left).",
            "reason": pr["rationale"],
            "recommended_action": (
                f"Procure {pr['recommended_purchase_quantity']} {pr['unit_of_measurement']} "
                f"(${pr['estimated_cost']:.2f}, lead time {pr['supplier_lead_time_days']}d)."
            ),
            "action_type": "PROCUREMENT",
            "recommended_quantity": pr["recommended_purchase_quantity"],
        })
        if len(ai_cards) >= 6:
            break

    return {
        "simulated": True,
        "facility_filter": fid_filter or "all",
        "kpis": kpis,
        "charts": {
            "predictive_stockout_trend": trend_series,
            "focus_prediction": focus_pred,
            "facility_inventory": facility_inventory_chart,
            "inventory_health_distribution": health_distribution_chart,
            "medicine_expiry_analysis": expiry_chart,
            "consumption_trend": consumption_trend_chart,
            "redistribution_overview": redistribution_overview,
        },
        "ai_recommendations": ai_cards,
        "active_transfers_count": len(pending_transfers),
    }

