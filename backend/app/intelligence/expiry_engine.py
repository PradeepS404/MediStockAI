from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from app.utils.geo import estimate_transport_days


def analyze_expiry(
    snapshot: Dict[str, Any],
    predictions: List[Dict[str, Any]],
    facility_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Batch-level expiry intelligence:
    - Categorizes batches into Expired, <=7d, <=30d, <=90d, Safe
    - Calculates estimated consumption before expiry & quantity at risk
    - Recommends FEFO priority, eligible redistribution (never expired), or quarantine disposal
    """
    today = date.today()
    facilities_map = {f["id"]: f for f in snapshot["facilities"]}
    medicines_map = {m["id"]: m for m in snapshot["medicines"]}
    pred_map = {(p["facility_id"], p["medicine_id"]): p for p in predictions}

    batch_rows: List[Dict[str, Any]] = []
    buckets_7_15_30_90 = {"within_7": 0, "within_15": 0, "within_30": 0, "within_90": 0, "expired": 0}

    for b in snapshot.get("batches", []):
        if b["quantity"] <= 0:
            continue
        fid = b["facility_id"]
        mid = b["medicine_id"]
        if facility_id and facility_id != "all" and fid != facility_id:
            continue
        fac = facilities_map.get(fid)
        med = medicines_map.get(mid)
        if not fac or not med:
            continue

        exp_date = date.fromisoformat(b["expiry_date"])
        days_rem = (exp_date - today).days
        avail_qty = max(0, int(b["quantity"]) - int(b.get("reserved_quantity", 0)))
        pred = pred_map.get((fid, mid))
        adc = pred["average_daily_consumption"] if pred else 0.0

        if days_rem < 0:
            category = "Expired"
            buckets_7_15_30_90["expired"] += b["quantity"]
            est_cons = 0.0
            at_risk_qty = int(b["quantity"])
        elif days_rem <= 7:
            category = "Expiring within 7 days"
            buckets_7_15_30_90["within_7"] += b["quantity"]
            est_cons = round(adc * days_rem, 1)
            at_risk_qty = max(0, int(round(avail_qty - est_cons)))
        elif days_rem <= 30:
            category = "Expiring within 30 days"
            if days_rem <= 15:
                buckets_7_15_30_90["within_15"] += b["quantity"]
            else:
                buckets_7_15_30_90["within_30"] += b["quantity"]
            est_cons = round(adc * days_rem, 1)
            at_risk_qty = max(0, int(round(avail_qty - est_cons)))
        elif days_rem <= 90:
            category = "Expiring within 90 days"
            buckets_7_15_30_90["within_90"] += b["quantity"]
            est_cons = round(adc * days_rem, 1)
            at_risk_qty = max(0, int(round(avail_qty - est_cons)))
        else:
            category = "Safe"
            est_cons = round(adc * days_rem, 1)
            at_risk_qty = 0

        # Recommendation logic (never recommend transferring expired stock)
        eligible_target = None
        if days_rem < 0 or b.get("quarantined", False):
            recommendation = (
                f"QUARANTINE & DISPOSE: Batch {b['batch_number']} is expired ({abs(days_rem)} days ago). "
                "Do not dispense or transfer; initiate authorized pharmaceutical disposal."
            )
            action_type = "QUARANTINE_DISPOSAL"
        elif at_risk_qty > 0 and days_rem <= 30:
            # Check alternative facilities with demand that could consume it before expiry
            best_alt = None
            for other_fac in snapshot["facilities"]:
                ofid = other_fac["id"]
                if ofid == fid or other_fac.get("status") != "active":
                    continue
                _, t_days = estimate_transport_days(
                    fac["latitude"], fac["longitude"], other_fac["latitude"], other_fac["longitude"]
                )
                if days_rem <= t_days + 2:
                    continue  # Too close to expiry for safe transit & use
                other_pred = pred_map.get((ofid, mid))
                if other_pred and other_pred["average_daily_consumption"] > 0:
                    demand_before_exp = other_pred["average_daily_consumption"] * max(0, days_rem - t_days)
                    if demand_before_exp >= 3:
                        best_alt = {
                            "facility_id": ofid,
                            "facility_name": other_fac["name"],
                            "adc": other_pred["average_daily_consumption"],
                            "transport_days": t_days,
                            "absorbable_units": int(round(min(at_risk_qty, demand_before_exp))),
                        }
                        break
            if best_alt:
                eligible_target = best_alt
                recommendation = (
                    f"FEFO + REDISTRIBUTE: Prioritize local FEFO dispensing and consider transferring up to "
                    f"{best_alt['absorbable_units']} units to {best_alt['facility_name']} "
                    f"(transport: {best_alt['transport_days']}d, demand: {best_alt['adc']:.1f}/day)."
                )
                action_type = "FEFO_AND_REDISTRIBUTE"
            else:
                recommendation = (
                    f"FEFO PRIORITY: Prioritize Batch {b['batch_number']} for immediate clinical dispensing. "
                    f"Estimated {at_risk_qty} units may remain unconsumed before expiry."
                )
                action_type = "PRIORITIZE_FEFO"
        elif days_rem <= 90:
            recommendation = (
                f"MONITOR FEFO: Ensure Batch {b['batch_number']} is issued ahead of newer batches "
                f"(estimated consumption before expiry: {est_cons:.0f} {med['unit_of_measurement']})."
            )
            action_type = "MONITOR_FEFO"
        else:
            recommendation = "Safe shelf life; maintain standard FEFO rotation."
            action_type = "SAFE"

        batch_rows.append({
            "batch_id": b["id"],
            "batch_number": b["batch_number"],
            "facility_id": fid,
            "facility_code": fac["code"],
            "facility_name": fac["name"],
            "medicine_id": mid,
            "medicine_code": med["medicine_code"],
            "medicine_name": med["name"],
            "unit_of_measurement": med["unit_of_measurement"],
            "physical_quantity": int(b["quantity"]),
            "reserved_quantity": int(b.get("reserved_quantity", 0)),
            "available_quantity": avail_qty,
            "expiry_date": b["expiry_date"],
            "days_remaining": days_rem,
            "average_daily_consumption": adc,
            "estimated_consumption_before_expiry": est_cons,
            "at_risk_quantity": at_risk_qty,
            "expiry_category": category,
            "quarantined": bool(b.get("quarantined", False) or days_rem < 0),
            "action_type": action_type,
            "recommendation": recommendation,
            "eligible_redistribution_target": eligible_target,
        })

    batch_rows.sort(key=lambda r: r["days_remaining"])

    # Chart series for Dashboard "Medicine Expiry Analysis" (within 7, 15, 30, 90 days)
    chart_buckets = [
        {"window": "Within 7 days", "units": buckets_7_15_30_90["within_7"], "key": "within_7"},
        {"window": "Within 15 days", "units": buckets_7_15_30_90["within_15"], "key": "within_15"},
        {"window": "Within 30 days", "units": buckets_7_15_30_90["within_30"], "key": "within_30"},
        {"window": "Within 90 days", "units": buckets_7_15_30_90["within_90"], "key": "within_90"},
    ]

    summary = {
        "expired_batches": sum(1 for r in batch_rows if r["expiry_category"] == "Expired"),
        "expired_units": buckets_7_15_30_90["expired"],
        "expiring_7_days_units": buckets_7_15_30_90["within_7"],
        "expiring_30_days_units": buckets_7_15_30_90["within_7"] + buckets_7_15_30_90["within_15"] + buckets_7_15_30_90["within_30"],
        "expiring_90_days_units": sum(buckets_7_15_30_90[k] for k in ("within_7", "within_15", "within_30", "within_90")),
        "total_at_risk_units": sum(r["at_risk_quantity"] for r in batch_rows),
        "expiring_soon_batch_count": sum(1 for r in batch_rows if 0 <= r["days_remaining"] <= 30),
    }

    return {
        "batches": batch_rows,
        "chart_buckets": chart_buckets,
        "summary": summary,
    }

