from __future__ import annotations

import csv
import io
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.deps import (
    ensure_facility_write_access,
    get_current_user,
    require_roles,
    resolve_facility_read_scope,
)
from app.database.adapter import BusinessRuleError, MockDataRepository, NotFoundError, get_repository
from app.intelligence.ai_advisor import generate_ai_explanation
from app.intelligence.expiry_engine import analyze_expiry
from app.intelligence.what_if import run_what_if_simulation
from app.schemas.models import (
    AIExplainRequest,
    FacilityCreate,
    FacilityUpdate,
    MedicineCreate,
    MedicineUpdate,
    ProcurementActionRequest,
    ProcurementCreateRequest,
    SettingsUpdateRequest,
    StockAddRequest,
    StockAdjustRequest,
    StockConsumeRequest,
    StockUpdateRequest,
    TransferActionRequest,
    TransferCreateRequest,
    UserCreateRequest,
    UserUpdateRequest,
    WhatIfRequest,
)
from app.services.analytics_service import build_dashboard_payload, get_cached_network_analytics
from app.utils.csv_utils import sanitize_csv_cell

logger = logging.getLogger("medistock.api")
router = APIRouter(prefix="/api", tags=["MediStock Core"])


def _handle_err(exc: Exception) -> None:
    if isinstance(exc, NotFoundError):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, BusinessRuleError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if isinstance(exc, ValueError):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    logger.exception("Unhandled error in MediStock API", exc_info=exc)
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="An internal server error occurred.",
    ) from exc


# ---------------- Dashboard ----------------
@router.get("/dashboard")
def get_dashboard(
    facility_id: Optional[str] = Query(default="all"),
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    effective_fid = resolve_facility_read_scope(user, facility_id)
    snapshot = repo.get_snapshot()
    return build_dashboard_payload(snapshot, facility_id=effective_fid, state_version=repo.version)


# ---------------- Facilities ----------------
@router.get("/facilities")
def list_facilities(
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    preds = get_cached_network_analytics(snapshot, state_version=repo.version)["predictions"]
    fac_summaries = []
    for f in snapshot["facilities"]:
        f_preds = [p for p in preds if p["facility_id"] == f["id"]]
        f_inv = [i for i in snapshot["inventory"] if i["facility_id"] == f["id"]]
        fac_summaries.append({
            **f,
            "total_physical_units": sum(i["physical_quantity"] for i in f_inv),
            "total_reserved_units": sum(i["reserved_quantity"] for i in f_inv),
            "total_available_units": sum(max(0, i["physical_quantity"] - i["reserved_quantity"]) for i in f_inv),
            "medicines_tracked": len(f_inv),
            "critical_count": sum(1 for p in f_preds if p["risk_category"] == "CRITICAL"),
            "high_risk_count": sum(1 for p in f_preds if p["risk_category"] == "HIGH"),
        })
    return {"facilities": fac_summaries}


@router.post("/facilities", status_code=status.HTTP_201_CREATED)
def create_facility(
    payload: FacilityCreate,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        fac = repo.create_facility(payload.model_dump(), user)
        return {"facility": fac}
    except Exception as exc:
        _handle_err(exc)


@router.patch("/facilities/{facility_id}")
def update_facility(
    facility_id: str,
    payload: FacilityUpdate,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        fac = repo.update_facility(facility_id, payload.model_dump(exclude_none=True), user)
        return {"facility": fac}
    except Exception as exc:
        _handle_err(exc)


# ---------------- Medicines ----------------
@router.get("/medicines")
def list_medicines(
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    fac_map = {f["id"]: f for f in snapshot["facilities"]}
    meds_out = []
    for m in snapshot["medicines"]:
        m_inv = [i for i in snapshot["inventory"] if i["medicine_id"] == m["id"]]
        by_facility = []
        for inv in m_inv:
            f = fac_map.get(inv["facility_id"])
            if f:
                by_facility.append({
                    "facility_id": f["id"],
                    "facility_code": f["code"],
                    "facility_name": f["name"],
                    "physical_quantity": inv["physical_quantity"],
                    "reserved_quantity": inv["reserved_quantity"],
                    "available_quantity": max(0, inv["physical_quantity"] - inv["reserved_quantity"]),
                })
        meds_out.append({
            **m,
            "total_network_available": sum(x["available_quantity"] for x in by_facility),
            "total_network_physical": sum(x["physical_quantity"] for x in by_facility),
            "facility_availability": by_facility,
        })
    return {"medicines": meds_out}


@router.post("/medicines", status_code=status.HTTP_201_CREATED)
def create_medicine(
    payload: MedicineCreate,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        med = repo.create_medicine(payload.model_dump(), user)
        return {"medicine": med}
    except Exception as exc:
        _handle_err(exc)


@router.patch("/medicines/{medicine_id}")
def update_medicine(
    medicine_id: str,
    payload: MedicineUpdate,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        med = repo.update_medicine(medicine_id, payload.model_dump(exclude_none=True), user)
        return {"medicine": med}
    except Exception as exc:
        _handle_err(exc)


# ---------------- Inventory & Batches & Transactions ----------------
@router.get("/inventory")
def list_inventory(
    facility_id: Optional[str] = Query(default="all"),
    search: Optional[str] = Query(default=None),
    stock_status: Optional[str] = Query(default=None),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    effective_fid = resolve_facility_read_scope(user, facility_id)
    snapshot = repo.get_snapshot()
    preds = get_cached_network_analytics(snapshot, state_version=repo.version)["predictions"]
    pred_map = {(p["facility_id"], p["medicine_id"]): p for p in preds}
    fac_map = {f["id"]: f for f in snapshot["facilities"]}
    med_map = {m["id"]: m for m in snapshot["medicines"]}
    q = search.strip().lower() if search else None

    rows = []
    for inv in snapshot["inventory"]:
        if effective_fid != "all" and inv["facility_id"] != effective_fid:
            continue
        fac = fac_map.get(inv["facility_id"])
        med = med_map.get(inv["medicine_id"])
        if not fac or not med:
            continue
        p = pred_map.get((inv["facility_id"], inv["medicine_id"]))
        status_lbl = p["stock_status"] if p else "Healthy Stock"
        if stock_status and stock_status != "ALL" and status_lbl != stock_status:
            continue
        fac_batches = sorted(
            [
                b for b in snapshot["batches"]
                if b["facility_id"] == inv["facility_id"] and b["medicine_id"] == inv["medicine_id"] and b["quantity"] > 0
            ],
            key=lambda x: x["expiry_date"],
        )
        nearest_batch = fac_batches[0] if fac_batches else None
        if q:
            hay = f"{med['name']} {med['medicine_code']} {fac['name']} {nearest_batch['batch_number'] if nearest_batch else ''}".lower()
            if q not in hay:
                continue
        rows.append({
            **inv,
            "facility_code": fac["code"],
            "facility_name": fac["name"],
            "medicine_code": med["medicine_code"],
            "medicine_name": med["name"],
            "category": med["category"],
            "unit_of_measurement": med["unit_of_measurement"],
            "available_quantity": max(0, inv["physical_quantity"] - inv["reserved_quantity"]),
            "safety_stock": p["safety_stock"] if p else med["safety_stock_level"],
            "stock_status": status_lbl,
            "risk_category": p["risk_category"] if p else "LOW",
            "nearest_batch_number": nearest_batch["batch_number"] if nearest_batch else "N/A",
            "nearest_expiry_date": nearest_batch["expiry_date"] if nearest_batch else None,
            "batches": fac_batches,
        })

    total_rows = len(rows)
    if page is not None:
        start = (page - 1) * page_size
        rows = rows[start:start + page_size]

    txs = []
    for tx in snapshot.get("transactions", []):
        if effective_fid != "all" and tx["facility_id"] != effective_fid:
            continue
        fac = fac_map.get(tx["facility_id"])
        med = med_map.get(tx["medicine_id"])
        txs.append({
            **tx,
            "facility_code": fac["code"] if fac else tx["facility_id"],
            "facility_name": fac["name"] if fac else tx["facility_id"],
            "medicine_name": med["name"] if med else tx["medicine_id"],
        })

    return {"inventory": rows, "total": total_rows, "transactions": txs[:250]}


@router.post("/inventory/add-stock")
def add_stock(
    payload: StockAddRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    ensure_facility_write_access(user, payload.facility_id)
    try:
        return repo.add_stock(
            payload.facility_id,
            payload.medicine_id,
            payload.batch_number,
            payload.quantity,
            payload.expiry_date,
            payload.reason,
            user,
        )
    except Exception as exc:
        _handle_err(exc)


@router.post("/inventory/update-stock")
def update_stock(
    payload: StockUpdateRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    ensure_facility_write_access(user, payload.facility_id)
    try:
        return repo.update_stock_exact(
            payload.facility_id,
            payload.medicine_id,
            payload.new_physical_quantity,
            payload.reason,
            payload.batch_id,
            user,
        )
    except Exception as exc:
        _handle_err(exc)


@router.post("/inventory/consume")
def consume_stock(
    payload: StockConsumeRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    ensure_facility_write_access(user, payload.facility_id)
    try:
        return repo.record_consumption(
            payload.facility_id,
            payload.medicine_id,
            payload.quantity,
            payload.consumed_date,
            payload.notes,
            user,
        )
    except Exception as exc:
        _handle_err(exc)


@router.post("/inventory/adjust")
def adjust_stock(
    payload: StockAdjustRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    ensure_facility_write_access(user, payload.facility_id)
    try:
        return repo.adjust_stock(
            payload.facility_id,
            payload.medicine_id,
            payload.quantity_delta,
            payload.reason,
            payload.batch_id,
            user,
        )
    except Exception as exc:
        _handle_err(exc)


# ---------------- Predictive Intelligence ----------------
@router.get("/predictions")
def get_predictions(
    facility_id: Optional[str] = Query(default="all"),
    risk_category: Optional[str] = Query(default=None),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    effective_fid = resolve_facility_read_scope(user, facility_id)
    snapshot = repo.get_snapshot()
    all_preds = get_cached_network_analytics(snapshot, state_version=repo.version)["predictions"]
    preds = [p for p in all_preds if effective_fid == "all" or p["facility_id"] == effective_fid]
    if risk_category and risk_category != "ALL":
        preds = [p for p in preds if p["risk_category"] == risk_category]
    total = len(preds)
    if page is not None:
        start = (page - 1) * page_size
        preds = preds[start:start + page_size]
    return {
        "thresholds": {
            "critical_days": snapshot["settings"].get("risk_critical_days", 3),
            "high_days": snapshot["settings"].get("risk_high_days", 7),
            "medium_days": snapshot["settings"].get("risk_medium_days", 14),
        },
        "total": total,
        "predictions": preds,
    }


# ---------------- Expiry Intelligence ----------------
@router.get("/expiry")
def get_expiry(
    facility_id: Optional[str] = Query(default="all"),
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    effective_fid = resolve_facility_read_scope(user, facility_id)
    snapshot = repo.get_snapshot()
    bundle = get_cached_network_analytics(snapshot, state_version=repo.version)
    if effective_fid == "all":
        return bundle["expiry"]
    return analyze_expiry(snapshot, bundle["predictions"], facility_id=effective_fid)


@router.post("/expiry/batches/{batch_id}/dispose")
def dispose_expired_batch(
    batch_id: str,
    user: Dict[str, Any] = Depends(require_roles("ADMIN", "FACILITY_MANAGER")),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    batch = next((b for b in snapshot["batches"] if b["id"] == batch_id), None)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    ensure_facility_write_access(user, batch["facility_id"])
    try:
        return repo.quarantine_or_dispose_batch(batch_id, user)
    except Exception as exc:
        _handle_err(exc)


# ---------------- Smart Redistribution ----------------
@router.get("/redistribution")
def get_redistribution(
    facility_id: Optional[str] = Query(default="all"),
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    effective_fid = resolve_facility_read_scope(user, facility_id)
    snapshot = repo.get_snapshot()
    bundle = get_cached_network_analytics(snapshot, state_version=repo.version)
    recs = (
        bundle["redist_recs"]
        if effective_fid == "all"
        else [r for r in bundle["redist_recs"] if r["destination_facility_id"] == effective_fid or r["best_source"]["source_facility_id"] == effective_fid]
    )
    fac_map = {f["id"]: f for f in snapshot["facilities"]}
    med_map = {m["id"]: m for m in snapshot["medicines"]}

    transfers = []
    for t in snapshot.get("stock_transfers", []):
        if effective_fid != "all":
            if t["source_facility_id"] != effective_fid and t["destination_facility_id"] != effective_fid:
                continue
        src = fac_map.get(t["source_facility_id"])
        dst = fac_map.get(t["destination_facility_id"])
        med = med_map.get(t["medicine_id"])
        transfers.append({
            **t,
            "source_facility_code": src["code"] if src else t["source_facility_id"],
            "source_facility_name": src["name"] if src else t["source_facility_id"],
            "destination_facility_code": dst["code"] if dst else t["destination_facility_id"],
            "destination_facility_name": dst["name"] if dst else t["destination_facility_id"],
            "medicine_name": med["name"] if med else t["medicine_id"],
            "unit_of_measurement": med["unit_of_measurement"] if med else "Units",
        })

    return {"recommendations": recs, "transfers": transfers}


@router.post("/redistribution/transfers", status_code=status.HTTP_201_CREATED)
def create_transfer(
    payload: TransferCreateRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN", "FACILITY_MANAGER")),
    repo: MockDataRepository = Depends(get_repository),
):
    if user["role"] == "FACILITY_MANAGER":
        fid = user.get("assigned_facility_id")
        if fid not in (payload.source_facility_id, payload.destination_facility_id):
            raise HTTPException(
                status_code=403,
                detail="Facility Managers can only create transfers involving their assigned facility.",
            )
    try:
        from app.utils.geo import estimate_transport_days

        src = repo.get_facility(payload.source_facility_id)
        dst = repo.get_facility(payload.destination_facility_id)
        _, t_days = estimate_transport_days(src["latitude"], src["longitude"], dst["latitude"], dst["longitude"])
        trf = repo.create_transfer(
            payload.source_facility_id,
            payload.destination_facility_id,
            payload.medicine_id,
            payload.quantity,
            t_days,
            payload.recommendation_reason,
            payload.batch_id,
            payload.submit_for_approval,
            user,
        )
        return {"transfer": trf}
    except Exception as exc:
        _handle_err(exc)


@router.post("/redistribution/transfers/{transfer_id}/submit")
def submit_transfer(
    transfer_id: str,
    user: Dict[str, Any] = Depends(require_roles("ADMIN", "FACILITY_MANAGER")),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    trf = next((t for t in snapshot["stock_transfers"] if t["id"] == transfer_id), None)
    if not trf:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if user["role"] == "FACILITY_MANAGER" and user.get("assigned_facility_id") not in (
        trf["source_facility_id"],
        trf["destination_facility_id"],
    ):
        raise HTTPException(
            status_code=403,
            detail="Facility Managers may only submit transfers involving their assigned facility.",
        )
    try:
        return {"transfer": repo.submit_draft_transfer(transfer_id, user)}
    except Exception as exc:
        _handle_err(exc)


@router.post("/redistribution/transfers/{transfer_id}/approve")
def approve_transfer(
    transfer_id: str,
    payload: TransferActionRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        return {"transfer": repo.approve_transfer(transfer_id, payload.notes, user)}
    except Exception as exc:
        _handle_err(exc)


@router.post("/redistribution/transfers/{transfer_id}/dispatch")
def dispatch_transfer(
    transfer_id: str,
    payload: TransferActionRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN", "FACILITY_MANAGER")),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    trf = next((t for t in snapshot["stock_transfers"] if t["id"] == transfer_id), None)
    if not trf:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if user["role"] == "FACILITY_MANAGER" and user.get("assigned_facility_id") != trf["source_facility_id"]:
        raise HTTPException(
            status_code=403,
            detail="Only Admin or the source Facility Manager can dispatch a transfer.",
        )
    try:
        return {"transfer": repo.dispatch_transfer(transfer_id, payload.notes, user)}
    except Exception as exc:
        _handle_err(exc)


@router.post("/redistribution/transfers/{transfer_id}/reject")
def reject_transfer(
    transfer_id: str,
    payload: TransferActionRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        return {"transfer": repo.reject_transfer(transfer_id, payload.reason or payload.notes, user)}
    except Exception as exc:
        _handle_err(exc)


@router.post("/redistribution/transfers/{transfer_id}/cancel")
def cancel_transfer(
    transfer_id: str,
    payload: TransferActionRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN", "FACILITY_MANAGER")),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    trf = next((t for t in snapshot["stock_transfers"] if t["id"] == transfer_id), None)
    if not trf:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if user["role"] == "FACILITY_MANAGER" and user.get("assigned_facility_id") not in (
        trf["source_facility_id"],
        trf["destination_facility_id"],
    ):
        raise HTTPException(
            status_code=403,
            detail="Facility Managers may only cancel transfers involving their assigned facility.",
        )
    try:
        return {"transfer": repo.cancel_transfer(transfer_id, payload.reason or payload.notes, user)}
    except Exception as exc:
        _handle_err(exc)


@router.post("/redistribution/transfers/{transfer_id}/complete")
def complete_transfer(
    transfer_id: str,
    payload: TransferActionRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN", "FACILITY_MANAGER")),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    trf = next((t for t in snapshot["stock_transfers"] if t["id"] == transfer_id), None)
    if not trf:
        raise HTTPException(status_code=404, detail="Transfer not found.")
    if user["role"] == "FACILITY_MANAGER" and user.get("assigned_facility_id") != trf["destination_facility_id"]:
        raise HTTPException(
            status_code=403,
            detail="Only Admin or the receiving Facility Manager can confirm receipt & complete transfer.",
        )
    try:
        return {"transfer": repo.complete_transfer(transfer_id, payload.notes, user)}
    except Exception as exc:
        _handle_err(exc)


# ---------------- Procurement ----------------
@router.get("/procurement")
def get_procurement(
    facility_id: Optional[str] = Query(default="all"),
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    effective_fid = resolve_facility_read_scope(user, facility_id)
    snapshot = repo.get_snapshot()
    bundle = get_cached_network_analytics(snapshot, state_version=repo.version)
    proc_recs = (
        bundle["proc_recs"]
        if effective_fid == "all"
        else [pr for pr in bundle["proc_recs"] if pr["facility_id"] == effective_fid]
    )

    fac_map = {f["id"]: f for f in snapshot["facilities"]}
    med_map = {m["id"]: m for m in snapshot["medicines"]}
    sup_map = {s["id"]: s for s in snapshot["suppliers"]}

    pos = []
    for po in snapshot.get("purchase_orders", []):
        if effective_fid != "all" and po["facility_id"] != effective_fid:
            continue
        fac = fac_map.get(po["facility_id"])
        med = med_map.get(po["medicine_id"])
        sup = sup_map.get(po["supplier_id"])
        pos.append({
            **po,
            "facility_code": fac["code"] if fac else po["facility_id"],
            "facility_name": fac["name"] if fac else po["facility_id"],
            "medicine_name": med["name"] if med else po["medicine_id"],
            "unit_of_measurement": med["unit_of_measurement"] if med else "Units",
            "supplier_name": sup["name"] if sup else "Primary Supplier",
        })

    return {
        "recommendations": proc_recs,
        "purchase_orders": pos,
        "suppliers": snapshot["suppliers"],
    }


@router.post("/procurement/orders", status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: ProcurementCreateRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN", "PROCUREMENT_OFFICER")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        snapshot = repo.get_snapshot()
        proc_recs = get_cached_network_analytics(snapshot, state_version=repo.version)["proc_recs"]
        match = next(
            (pr for pr in proc_recs if pr["facility_id"] == payload.facility_id and pr["medicine_id"] == payload.medicine_id),
            None,
        )
        rec_qty = match["recommended_purchase_quantity"] if match else payload.ordered_quantity
        po = repo.create_purchase_order(
            payload.facility_id,
            payload.medicine_id,
            payload.supplier_id,
            payload.ordered_quantity,
            rec_qty,
            payload.reason,
            payload.submit_for_approval,
            user,
        )
        return {"purchase_order": po}
    except Exception as exc:
        _handle_err(exc)


@router.post("/procurement/orders/{po_id}/{action}")
def act_on_purchase_order(
    po_id: str,
    action: str,
    payload: ProcurementActionRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN", "PROCUREMENT_OFFICER")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        po = repo.update_purchase_order_status(po_id, action, payload.model_dump(exclude_none=True), user)
        return {"purchase_order": po}
    except Exception as exc:
        _handle_err(exc)


# ---------------- AI Decision Centre & What-If Simulation ----------------
@router.post("/ai/explain")
async def ai_explain(
    payload: AIExplainRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    resolve_facility_read_scope(user, payload.facility_id)
    try:
        snapshot = repo.get_snapshot()
        bundle = get_cached_network_analytics(snapshot, state_version=repo.version)
        return await generate_ai_explanation(
            snapshot,
            bundle["predictions"],
            bundle["redist_recs"],
            bundle["proc_recs"],
            bundle["expiry"],
            payload.facility_id,
            payload.medicine_id,
            payload.question,
        )
    except Exception as exc:
        _handle_err(exc)


@router.post("/ai/what-if")
def ai_what_if(
    payload: WhatIfRequest,
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    resolve_facility_read_scope(user, payload.facility_id)
    try:
        snapshot = repo.get_snapshot()
        bundle = get_cached_network_analytics(snapshot, state_version=repo.version)
        return run_what_if_simulation(
            snapshot,
            bundle["predictions"],
            bundle["redist_recs"],
            bundle["proc_recs"],
            payload.facility_id,
            payload.medicine_id,
            payload.source_facility_id,
            payload.transfer_quantity,
            payload.procurement_quantity,
            payload.supplier_lead_time_days,
        )
    except Exception as exc:
        _handle_err(exc)


# ---------------- Notifications ----------------
@router.get("/notifications")
def list_notifications(
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    notifs = snapshot.get("notifications", [])
    if user["role"] == "FACILITY_MANAGER" and user.get("assigned_facility_id"):
        fid = user["assigned_facility_id"]
        notifs = [n for n in notifs if n.get("facility_id") in (None, fid)]
    unread_count = sum(1 for n in notifs if not n["is_read"])
    return {"notifications": notifs, "unread_count": unread_count}


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: str,
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        return {"notification": repo.mark_notification_read(notif_id)}
    except Exception as exc:
        _handle_err(exc)


@router.post("/notifications/read-all")
def mark_all_read(
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    count = repo.mark_all_notifications_read()
    return {"marked_read": count}


# ---------------- Reports & Analytics ----------------
@router.get("/reports")
def get_reports(
    facility_id: Optional[str] = Query(default="all"),
    days: int = Query(default=30, ge=7, le=90),
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    from datetime import date, timedelta

    effective_fid = resolve_facility_read_scope(user, facility_id)
    snapshot = repo.get_snapshot()
    fid = effective_fid if effective_fid and effective_fid != "all" else None
    bundle = get_cached_network_analytics(snapshot, state_version=repo.version)
    all_preds = bundle["predictions"]
    preds = [p for p in all_preds if not fid or p["facility_id"] == fid]
    expiry = bundle["expiry"] if not fid else analyze_expiry(snapshot, all_preds, facility_id=fid)
    redist_recs = bundle["redist_recs"] if not fid else [r for r in bundle["redist_recs"] if r["destination_facility_id"] == fid]
    proc_recs = bundle["proc_recs"] if not fid else [pr for pr in bundle["proc_recs"] if pr["facility_id"] == fid]

    cutoff = (date.today() - timedelta(days=days)).isoformat()
    fac_map = {f["id"]: f for f in snapshot["facilities"]}
    med_map = {m["id"]: m for m in snapshot["medicines"]}

    # Consumption summary grouped by medicine + facility
    cons_summary_map: Dict[tuple, int] = {}
    for c in snapshot.get("consumption_records", []):
        if c["consumed_date"] < cutoff:
            continue
        if fid and c["facility_id"] != fid:
            continue
        k = (c["facility_id"], c["medicine_id"])
        cons_summary_map[k] = cons_summary_map.get(k, 0) + int(c["quantity"])

    consumption_report = []
    for (cfid, cmid), total_qty in cons_summary_map.items():
        f = fac_map.get(cfid)
        m = med_map.get(cmid)
        if f and m:
            consumption_report.append({
                "facility_code": f["code"],
                "facility_name": f["name"],
                "medicine_code": m["medicine_code"],
                "medicine_name": m["name"],
                "category": m["category"],
                "window_days": days,
                "total_consumed": total_qty,
                "avg_daily": round(total_qty / days, 2),
                "unit": m["unit_of_measurement"],
            })
    consumption_report.sort(key=lambda r: -r["total_consumed"])

    # Facility performance summary
    facility_performance = []
    for f in snapshot["facilities"]:
        if fid and f["id"] != fid:
            continue
        f_preds = [p for p in all_preds if p["facility_id"] == f["id"]]
        f_batches = [b for b in expiry["batches"] if b["facility_id"] == f["id"]]
        f_trf = [t for t in snapshot["stock_transfers"] if t["source_facility_id"] == f["id"] or t["destination_facility_id"] == f["id"]]
        healthy_pct = round(
            (sum(1 for p in f_preds if p["stock_status"] == "Healthy Stock") / max(1, len(f_preds))) * 100, 1
        )
        facility_performance.append({
            "facility_code": f["code"],
            "facility_name": f["name"],
            "facility_type": f["facility_type"],
            "medicines_tracked": len(f_preds),
            "healthy_stock_pct": healthy_pct,
            "critical_risk_count": sum(1 for p in f_preds if p["risk_category"] == "CRITICAL"),
            "expiring_30d_units": sum(b["physical_quantity"] for b in f_batches if 0 <= b["days_remaining"] <= 30),
            "completed_transfers": sum(1 for t in f_trf if t["status"] == "Completed"),
        })

    filtered_transfers = [
        t for t in snapshot["stock_transfers"]
        if not fid or t["source_facility_id"] == fid or t["destination_facility_id"] == fid
    ]
    filtered_orders = [
        po for po in snapshot["purchase_orders"]
        if not fid or po["facility_id"] == fid
    ]
    completed_transfers = [t for t in filtered_transfers if t["status"] == "Completed"]
    measured_units_redistributed = sum(t["quantity"] for t in completed_transfers)
    simulated_preventable_shortages = len(redist_recs)

    return {
        "simulated_notice": "Reports distinguish actual recorded transactions from predictive/simulated estimates.",
        "impact_metrics": {
            "measured_completed_transfers": len(completed_transfers),
            "measured_units_redistributed": measured_units_redistributed,
            "simulated_preventable_shortages": simulated_preventable_shortages,
            "simulated_units_at_expiry_risk": expiry["summary"]["total_at_risk_units"],
        },
        "inventory_summary": preds,
        "consumption_report": consumption_report,
        "stockout_predictions": [p for p in preds if p["risk_category"] in ("CRITICAL", "HIGH", "MEDIUM")],
        "expiry_report": expiry["batches"],
        "redistribution_report": filtered_transfers,
        "procurement_report": {
            "orders": filtered_orders,
            "recommendations": proc_recs,
        },
        "facility_performance": facility_performance,
    }


@router.get("/reports/export-csv")
def export_report_csv(
    report_type: str = Query(default="inventory"),
    facility_id: Optional[str] = Query(default="all"),
    days: int = Query(default=30, ge=7, le=90),
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    data = get_reports(facility_id=facility_id, days=days, user=user, repo=repo)
    output = io.StringIO()
    writer = csv.writer(output)

    def _write_row(vals):
        writer.writerow([sanitize_csv_cell(v) for v in vals])

    if report_type == "consumption":
        _write_row(["Facility", "Medicine", "Category", "Window Days", "Total Consumed", "Avg Daily", "Unit"])
        for r in data["consumption_report"]:
            _write_row([r["facility_name"], r["medicine_name"], r["category"], r["window_days"], r["total_consumed"], r["avg_daily"], r["unit"]])
    elif report_type == "expiry":
        _write_row(["Facility", "Medicine", "Batch", "Available Qty", "Expiry Date", "Days Remaining", "At Risk Qty", "Category"])
        for r in data["expiry_report"]:
            _write_row([r["facility_name"], r["medicine_name"], r["batch_number"], r["available_quantity"], r["expiry_date"], r["days_remaining"], r["at_risk_quantity"], r["expiry_category"]])
    elif report_type == "predictions":
        _write_row(["Facility", "Medicine", "Available Stock", "ADC", "Days Remaining", "Expected Stockout", "Reorder Point", "Risk"])
        for r in data["stockout_predictions"]:
            _write_row([r["facility_name"], r["medicine_name"], r["available_stock"], r["average_daily_consumption"], r["days_remaining"], r["expected_stockout_date"], r["reorder_point"], r["risk_category"]])
    elif report_type == "redistribution":
        _write_row(["Transfer Code", "Source", "Destination", "Medicine", "Batch", "Quantity", "Status", "Created At"])
        for r in data["redistribution_report"]:
            _write_row([r["transfer_code"], r["source_facility_id"], r["destination_facility_id"], r["medicine_id"], r["batch_number"], r["quantity"], r["status"], r["created_at"]])
    elif report_type == "procurement":
        _write_row(["PO Number", "Facility", "Medicine", "Ordered Qty", "Received Qty", "Estimated Cost", "Status"])
        for r in data["procurement_report"]["orders"]:
            _write_row([r["po_number"], r["facility_id"], r["medicine_id"], r["ordered_quantity"], r["received_quantity"], r["total_estimated_cost"], r["status"]])
    elif report_type == "facility_performance":
        _write_row(["Code", "Facility", "Type", "Medicines Tracked", "Healthy Stock %", "Critical Risks", "Expiring 30d Units", "Completed Transfers"])
        for r in data["facility_performance"]:
            _write_row([r["facility_code"], r["facility_name"], r["facility_type"], r["medicines_tracked"], r["healthy_stock_pct"], r["critical_risk_count"], r["expiring_30d_units"], r["completed_transfers"]])
    else:
        _write_row(["Facility", "Medicine", "Physical", "Reserved", "Available", "Safety Stock", "ADC", "Days Remaining", "Risk"])
        for r in data["inventory_summary"]:
            _write_row([r["facility_name"], r["medicine_name"], r["physical_stock"], r["reserved_stock"], r["available_stock"], r["safety_stock"], r["average_daily_consumption"], r["days_remaining"], r["risk_category"]])

    safe_report_type = "".join(ch for ch in report_type if ch.isalnum() or ch == "_") or "inventory"
    csv_bytes = output.getvalue()
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=medistock_{safe_report_type}_report.csv"},
    )


# ---------------- Settings & Users & Audit Logs & Demo Reset ----------------
@router.get("/settings")
def get_app_settings(
    user: Dict[str, Any] = Depends(get_current_user),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    return {"settings": snapshot["settings"], "meta": snapshot["meta"]}


@router.patch("/settings")
def update_app_settings(
    payload: SettingsUpdateRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        updated = repo.update_settings(payload.model_dump(exclude_none=True), user)
        return {"settings": updated}
    except Exception as exc:
        _handle_err(exc)


@router.get("/users")
def list_users(
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    snapshot = repo.get_snapshot()
    return {
        "users": repo.list_users(),
        "audit_logs": snapshot.get("audit_logs", [])[:100],
    }


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        return {"user": repo.create_user(payload.model_dump(), user)}
    except Exception as exc:
        _handle_err(exc)


@router.patch("/users/{user_id}")
def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    try:
        return {"user": repo.update_user(user_id, payload.model_dump(exclude_none=True), user)}
    except Exception as exc:
        _handle_err(exc)


@router.post("/demo/reset")
def reset_demo_data(
    user: Dict[str, Any] = Depends(require_roles("ADMIN")),
    repo: MockDataRepository = Depends(get_repository),
):
    meta = repo.reset_demo_data(user)
    return {"status": "reset", "meta": meta}

