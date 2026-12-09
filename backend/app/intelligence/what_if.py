from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from app.utils.geo import estimate_transport_days


def run_what_if_simulation(
    snapshot: Dict[str, Any],
    predictions: List[Dict[str, Any]],
    redist_recs: List[Dict[str, Any]],
    proc_recs: List[Dict[str, Any]],
    facility_id: str,
    medicine_id: str,
    source_facility_id: Optional[str] = None,
    transfer_quantity: Optional[int] = None,
    procurement_quantity: Optional[int] = None,
    supplier_lead_time_days: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Non-mutating What-If Supply Simulation comparing 4 scenarios:
    1. No action
    2. Redistribution
    3. Procurement
    4. Redistribution + Procurement
    """
    today = date.today()
    pred_map = {(p["facility_id"], p["medicine_id"]): p for p in predictions}
    facilities_map = {f["id"]: f for f in snapshot["facilities"]}
    medicines_map = {m["id"]: m for m in snapshot["medicines"]}

    dst_pred = pred_map.get((facility_id, medicine_id))
    dst_fac = facilities_map.get(facility_id)
    med = medicines_map.get(medicine_id)
    if not dst_pred or not dst_fac or not med:
        raise ValueError("Target facility/medicine prediction not found.")

    r_rec = next(
        (r for r in redist_recs if r["destination_facility_id"] == facility_id and r["medicine_id"] == medicine_id),
        None,
    )
    p_rec = next(
        (p for p in proc_recs if p["facility_id"] == facility_id and p["medicine_id"] == medicine_id),
        None,
    )

    # Determine source facility & transfer quantity
    chosen_src_id = source_facility_id
    if not chosen_src_id and r_rec:
        chosen_src_id = r_rec["best_source"]["source_facility_id"]
    if not chosen_src_id:
        # Pick peer with highest available stock
        peers = [p for p in predictions if p["medicine_id"] == medicine_id and p["facility_id"] != facility_id]
        peers.sort(key=lambda p: -p["available_stock"])
        chosen_src_id = peers[0]["facility_id"] if peers else None

    src_pred = pred_map.get((chosen_src_id, medicine_id)) if chosen_src_id else None
    src_fac = facilities_map.get(chosen_src_id) if chosen_src_id else None

    transport_days = 1.0
    if src_fac:
        _, transport_days = estimate_transport_days(
            src_fac["latitude"], src_fac["longitude"],
            dst_fac["latitude"], dst_fac["longitude"],
        )

    # Default transfer qty if not specified
    if transfer_quantity is not None:
        sim_trf_qty = transfer_quantity
    elif r_rec and src_pred and r_rec["best_source"]["source_facility_id"] == chosen_src_id:
        sim_trf_qty = r_rec["best_source"]["recommended_quantity"]
    elif src_pred:
        sim_trf_qty = max(
            0,
            int(src_pred["available_stock"] - src_pred["safety_stock"] - src_pred["average_daily_consumption"] * transport_days),
        )
    else:
        sim_trf_qty = 0

    lead_days = supplier_lead_time_days or dst_pred["supplier_lead_time_days"]
    if procurement_quantity is not None:
        sim_proc_qty = procurement_quantity
    elif p_rec and p_rec["recommended_purchase_quantity"] > 0:
        sim_proc_qty = p_rec["recommended_purchase_quantity"]
    else:
        sim_proc_qty = max(20, dst_pred["recommended_replenishment_qty"])

    dst_avail_before = dst_pred["available_stock"]
    dst_adc = dst_pred["average_daily_consumption"]
    dst_days_before = dst_pred["days_remaining"]
    dst_safety = dst_pred["safety_stock"]

    src_avail_before = src_pred["available_stock"] if src_pred else 0
    src_adc = src_pred["average_daily_consumption"] if src_pred else 0.0
    src_safety = src_pred["safety_stock"] if src_pred else 0
    src_days_before = src_pred["days_remaining"] if src_pred else None

    # Check expiry eligibility at source for sim_trf_qty
    min_exp = today + timedelta(days=max(1, int(round(transport_days)) + 2))
    eligible_batches = [
        b
        for b in snapshot.get("batches", [])
        if chosen_src_id
        and b["facility_id"] == chosen_src_id
        and b["medicine_id"] == medicine_id
        and not b.get("quarantined", False)
        and date.fromisoformat(b["expiry_date"]) >= min_exp
        and (b["quantity"] - b.get("reserved_quantity", 0)) > 0
    ]
    eligible_batch_qty = sum(b["quantity"] - b.get("reserved_quantity", 0) for b in eligible_batches)

    def _calc_days(stock: int, adc_val: float) -> Optional[float]:
        if adc_val <= 0:
            return None
        return round(stock / adc_val, 1)

    def _build_scenario(
        code: str,
        name: str,
        trf_qty: int,
        proc_qty: int,
        notes: str,
    ) -> Dict[str, Any]:
        dst_after = dst_avail_before + trf_qty + proc_qty
        src_after = max(0, src_avail_before - trf_qty) if src_pred else 0
        dst_days_after = _calc_days(dst_after, dst_adc)
        src_days_after = _calc_days(src_after, src_adc) if src_pred else None

        # Shortage prevention evaluation:
        # Transfer prevents immediate shortage if arrival < dst_days_before (or dst already > 0 and trf > 0) and resulting runway > 7d
        # Procurement prevents shortage only if lead_days < dst_days_before (or combined with transfer)
        if dst_adc <= 0:
            shortage_prevented = dst_after > 0
        else:
            trf_arrives_in_time = trf_qty > 0 and (dst_days_before is not None and transport_days < dst_days_before)
            proc_arrives_in_time = proc_qty > 0 and (dst_days_before is not None and lead_days < dst_days_before)
            covered_until_proc = trf_arrives_in_time and (
                _calc_days(dst_avail_before + trf_qty, dst_adc) or 0
            ) >= lead_days
            if trf_qty == 0 and proc_qty == 0:
                shortage_prevented = (dst_days_before or 999) > 14
            elif proc_qty == 0:
                shortage_prevented = trf_arrives_in_time and (dst_days_after or 0) > 7
            elif trf_qty == 0:
                shortage_prevented = proc_arrives_in_time
            else:
                shortage_prevented = trf_arrives_in_time and (covered_until_proc or proc_arrives_in_time)

        src_above_safety = True if (trf_qty == 0 or not src_pred) else (src_after >= src_safety)
        expiry_ok = True if trf_qty == 0 else (eligible_batch_qty >= trf_qty)
        est_cost = round((18.0 if trf_qty > 0 else 0.0) + (proc_qty * float(med.get("unit_cost", 10.0))), 2)

        return {
            "scenario_code": code,
            "scenario_name": name,
            "transfer_quantity": trf_qty,
            "procurement_quantity": proc_qty,
            "destination_stock_before": dst_avail_before,
            "destination_stock_after": dst_after,
            "destination_days_before": dst_days_before,
            "destination_days_after": dst_days_after,
            "source_stock_before": src_avail_before if src_pred else None,
            "source_stock_after": src_after if src_pred else None,
            "source_days_before": src_days_before,
            "source_days_after": src_days_after,
            "shortage_prevented": shortage_prevented,
            "source_above_safety_stock": src_above_safety,
            "batch_expiry_satisfied": expiry_ok,
            "estimated_total_cost": est_cost,
            "notes": notes,
        }

    scenarios = [
        _build_scenario(
            "NO_ACTION",
            "Scenario 1: No Action",
            0,
            0,
            f"Baseline trajectory without intervention. Stockout projected in {dst_days_before} days." if dst_days_before is not None else "No consumption recorded.",
        ),
        _build_scenario(
            "REDISTRIBUTION",
            "Scenario 2: Redistribution Only",
            sim_trf_qty,
            0,
            f"Transfer {sim_trf_qty} {med['unit_of_measurement']} from {src_fac['code'] if src_fac else 'N/A'} ({transport_days}d transit).",
        ),
        _build_scenario(
            "PROCUREMENT",
            "Scenario 3: Procurement Only",
            0,
            sim_proc_qty,
            f"Order {sim_proc_qty} {med['unit_of_measurement']} from external supplier ({lead_days}d lead time).",
        ),
        _build_scenario(
            "HYBRID",
            "Scenario 4: Redistribution + Procurement",
            sim_trf_qty,
            sim_proc_qty,
            f"Bridge immediate risk via {sim_trf_qty} transferred units + replenish {sim_proc_qty} units via PO.",
        ),
    ]

    return {
        "simulated": True,
        "notice": "Simulation only — actual facility inventories are unchanged.",
        "medicine": {
            "id": med["id"],
            "name": med["name"],
            "unit_of_measurement": med["unit_of_measurement"],
            "unit_cost": med["unit_cost"],
        },
        "destination_facility": {
            "id": dst_fac["id"],
            "code": dst_fac["code"],
            "name": dst_fac["name"],
            "adc": dst_adc,
            "safety_stock": dst_safety,
        },
        "source_facility": {
            "id": src_fac["id"],
            "code": src_fac["code"],
            "name": src_fac["name"],
            "adc": src_adc,
            "safety_stock": src_safety,
            "transport_time_days": transport_days,
            "eligible_non_expired_qty": eligible_batch_qty,
        } if src_fac else None,
        "scenarios": scenarios,
    }

