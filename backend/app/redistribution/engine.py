from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from app.utils.geo import estimate_transport_days


def compute_redistribution_recommendations(
    snapshot: Dict[str, Any],
    predictions: List[Dict[str, Any]],
    facility_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Match facilities facing predicted shortages with facilities holding eligible,
    non-expired transferable surplus above safety stock and transit demand.
    """
    today = date.today()
    facilities_map = {f["id"]: f for f in snapshot["facilities"] if f.get("status") == "active"}
    medicines_map = {m["id"]: m for m in snapshot["medicines"]}
    pred_map = {(p["facility_id"], p["medicine_id"]): p for p in predictions}

    # Index active non-quarantined batches
    batches_by_key: Dict[tuple, List[Dict[str, Any]]] = {}
    for b in snapshot.get("batches", []):
        if b["quantity"] > 0 and not b.get("quarantined", False):
            batches_by_key.setdefault((b["facility_id"], b["medicine_id"]), []).append(b)

    # Track pending/approved/in-transit transfers already addressing a (dst, med) pair
    active_transfers_by_dst: Dict[tuple, int] = {}
    for trf in snapshot.get("stock_transfers", []):
        if trf["status"] in ("Pending Approval", "Approved", "In Transit"):
            k = (trf["destination_facility_id"], trf["medicine_id"])
            active_transfers_by_dst[k] = active_transfers_by_dst.get(k, 0) + trf["quantity"]

    recommendations: List[Dict[str, Any]] = []

    for dst_pred in predictions:
        dst_fid = dst_pred["facility_id"]
        mid = dst_pred["medicine_id"]
        if facility_id and facility_id != "all" and dst_fid != facility_id:
            continue
        if dst_pred["risk_category"] not in ("CRITICAL", "HIGH", "MEDIUM"):
            continue
        if dst_pred["average_daily_consumption"] <= 0 and dst_pred["available_stock"] > 0:
            continue

        dst_fac = facilities_map.get(dst_fid)
        med = medicines_map.get(mid)
        if not dst_fac or not med:
            continue

        # Target enough to cover 14 days + safety stock minus current available & active incoming transfers
        active_incoming_trf = active_transfers_by_dst.get((dst_fid, mid), 0)
        target_level = max(
            dst_pred["safety_stock"],
            int(round(dst_pred["average_daily_consumption"] * 14 + dst_pred["safety_stock"] * 0.5)),
        )
        required_qty = max(
            0,
            target_level - dst_pred["available_stock"] - dst_pred["incoming_quantity"] - active_incoming_trf,
        )
        if required_qty <= 0:
            continue

        # Evaluate every potential source facility
        best_candidate: Optional[Dict[str, Any]] = None
        all_candidates: List[Dict[str, Any]] = []

        for src_fid, src_fac in facilities_map.items():
            if src_fid == dst_fid:
                continue
            src_pred = pred_map.get((src_fid, mid))
            if not src_pred:
                continue

            dist_km, transport_days = estimate_transport_days(
                src_fac["latitude"], src_fac["longitude"],
                dst_fac["latitude"], dst_fac["longitude"],
            )

            src_avail = src_pred["available_stock"]
            src_safety = src_pred["safety_stock"]
            src_adc = src_pred["average_daily_consumption"]
            demand_during_transfer = round(src_adc * transport_days, 2)

            raw_surplus = src_avail - src_safety - demand_during_transfer
            transferable_surplus = max(0, int(raw_surplus))
            if transferable_surplus <= 0:
                continue

            # Check eligible non-expired batches (must remain valid at least 2 days past arrival)
            min_expiry = today + timedelta(days=max(1, int(round(transport_days)) + 2))
            eligible_batches = sorted(
                [
                    b
                    for b in batches_by_key.get((src_fid, mid), [])
                    if date.fromisoformat(b["expiry_date"]) >= min_expiry
                    and (b["quantity"] - b.get("reserved_quantity", 0)) > 0
                ],
                key=lambda x: x["expiry_date"],
            )
            eligible_batch_qty = sum(
                b["quantity"] - b.get("reserved_quantity", 0) for b in eligible_batches
            )
            if eligible_batch_qty <= 0 or not eligible_batches:
                continue

            rec_qty = min(transferable_surplus, required_qty, eligible_batch_qty)
            if rec_qty <= 0:
                continue

            dst_days = dst_pred["days_remaining"]
            if dst_days is None:
                arrives_before_shortage = True
            elif dst_pred["available_stock"] == 0:
                arrives_before_shortage = False
            else:
                arrives_before_shortage = transport_days < dst_days

            post_dst_stock = dst_pred["available_stock"] + rec_qty
            post_dst_days = (
                round(post_dst_stock / dst_pred["average_daily_consumption"], 1)
                if dst_pred["average_daily_consumption"] > 0
                else None
            )
            post_src_stock = src_avail - rec_qty

            primary_batch = eligible_batches[0]
            candidate = {
                "source_facility_id": src_fid,
                "source_facility_code": src_fac["code"],
                "source_facility_name": src_fac["name"],
                "source_available_stock": src_avail,
                "source_safety_stock": src_safety,
                "source_adc": src_adc,
                "source_demand_during_transfer": demand_during_transfer,
                "transferable_surplus": transferable_surplus,
                "eligible_batch_qty": eligible_batch_qty,
                "recommended_batch_id": primary_batch["id"],
                "recommended_batch_number": primary_batch["batch_number"],
                "recommended_batch_expiry": primary_batch["expiry_date"],
                "distance_km": dist_km,
                "transport_time_days": transport_days,
                "recommended_quantity": rec_qty,
                "arrives_before_shortage": arrives_before_shortage,
                "post_transfer_destination_stock": post_dst_stock,
                "post_transfer_destination_days": post_dst_days,
                "post_transfer_source_stock": post_src_stock,
            }
            all_candidates.append(candidate)

        if not all_candidates:
            continue

        # Sort by arrives_before_shortage desc, then recommended_quantity desc, then transport_time_days asc
        all_candidates.sort(
            key=lambda c: (
                0 if c["arrives_before_shortage"] else 1,
                -c["recommended_quantity"],
                c["transport_time_days"],
            )
        )
        best_candidate = all_candidates[0]

        days_txt = f"{dst_pred['days_remaining']:.1f} days" if dst_pred["days_remaining"] is not None else "0 days (Out of stock)"
        if best_candidate["arrives_before_shortage"]:
            timing_note = (
                f"Transit time ({best_candidate['transport_time_days']}d) arrives before projected stockout ({days_txt})."
            )
        else:
            timing_note = (
                f"Warning: Transit time ({best_candidate['transport_time_days']}d) does not arrive before immediate stockout ({days_txt}); "
                "pair with emergency local buffer or expedited procurement."
            )

        reason = (
            f"{dst_fac['name']} holds {dst_pred['available_stock']} {med['unit_of_measurement']} of {med['name']} "
            f"({days_txt} remaining). {best_candidate['source_facility_name']} has {best_candidate['source_available_stock']} available, "
            f"with {best_candidate['transferable_surplus']} eligible units after protecting safety stock "
            f"({best_candidate['source_safety_stock']}) and transit consumption ({best_candidate['source_demand_during_transfer']}). "
            f"{timing_note}"
        )

        recommendations.append({
            "id": f"rec-trf-{dst_fid}-{mid}",
            "severity": dst_pred["risk_category"],
            "medicine_id": mid,
            "medicine_code": med["medicine_code"],
            "medicine_name": med["name"],
            "unit_of_measurement": med["unit_of_measurement"],
            "destination_facility_id": dst_fid,
            "destination_facility_code": dst_fac["code"],
            "destination_facility_name": dst_fac["name"],
            "destination_available_stock": dst_pred["available_stock"],
            "destination_adc": dst_pred["average_daily_consumption"],
            "destination_days_remaining": dst_pred["days_remaining"],
            "destination_required_qty": required_qty,
            "active_incoming_transfer_qty": active_incoming_trf,
            "best_source": best_candidate,
            "alternative_sources": all_candidates[1:],
            "reason": reason,
        })

    sev_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    recommendations.sort(key=lambda r: (sev_order.get(r["severity"], 9), -(r["best_source"]["recommended_quantity"])))
    return recommendations

