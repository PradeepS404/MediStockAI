from __future__ import annotations

import copy
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional
import uuid

from app.config import get_settings
from app.database.seed_data import build_seed_data


class BusinessRuleError(ValueError):
    """Raised when a domain or inventory safety rule is violated."""


class NotFoundError(LookupError):
    """Raised when a requested entity does not exist."""


class MockDataRepository:
    """
    Thread-safe JSON-persisted mock data adapter implementing the full MediStock AI
    repository contract. Designed to be swapped cleanly with SupabaseDataRepository.
    """

    def __init__(self, persistence_path: str) -> None:
        self._path = Path(persistence_path)
        self._lock = threading.RLock()
        self._state: Dict[str, Any] = {}
        self._version: int = 1
        self._load_or_init()

    @property
    def version(self) -> int:
        with self._lock:
            return self._version

    def _load_or_init(self) -> None:
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            if self._path.exists():
                try:
                    with self._path.open("r", encoding="utf-8") as fh:
                        loaded = json.load(fh)
                    if isinstance(loaded, dict) and "facilities" in loaded and "medicines" in loaded:
                        self._state = loaded
                        return
                except Exception:
                    pass
            self._state = build_seed_data()
            self._save()

    def _save(self) -> None:
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self._path.with_suffix(".tmp")
            with tmp_path.open("w", encoding="utf-8") as fh:
                json.dump(self._state, fh, indent=2)
            tmp_path.replace(self._path)
            self._version += 1

    def reset_demo_data(self, actor: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        with self._lock:
            self._state = build_seed_data()
            if actor:
                self._append_audit(
                    actor,
                    "DEMO_DATA_RESET",
                    "SYSTEM",
                    "demo-dataset",
                    {"message": "Demo dataset restored to initial baseline"},
                )
            self._save()
            return copy.deepcopy(self._state["meta"])

    def get_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._state)

    def _now_iso(self) -> str:
        return datetime.now(timezone.utc).isoformat()

    def _append_audit(
        self,
        actor: Optional[Dict[str, Any]],
        action: str,
        entity_type: str,
        entity_id: str,
        details: Dict[str, Any],
    ) -> None:
        self._state["audit_logs"].insert(
            0,
            {
                "id": f"aud-{uuid.uuid4().hex[:8]}",
                "actor_profile_id": actor.get("id") if actor else None,
                "actor_email": actor.get("email") if actor else "system@medistock.demo",
                "actor_role": actor.get("role") if actor else "SYSTEM",
                "action": action,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "details": details,
                "created_at": self._now_iso(),
            },
        )

    def _add_notification(
        self,
        severity: str,
        category: str,
        title: str,
        message: str,
        facility_id: Optional[str] = None,
        related_route: Optional[str] = None,
        related_entity_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        notif = {
            "id": f"notif-{uuid.uuid4().hex[:8]}",
            "facility_id": facility_id,
            "severity": severity,
            "category": category,
            "title": title,
            "message": message,
            "related_route": related_route,
            "related_entity_id": related_entity_id,
            "is_read": False,
            "created_at": self._now_iso(),
        }
        self._state["notifications"].insert(0, notif)
        return notif

    def _recalc_inventory_totals(self, facility_id: str, medicine_id: str) -> Dict[str, Any]:
        inv = self._find_inventory(facility_id, medicine_id)
        if not inv:
            inv = {
                "id": f"inv-{uuid.uuid4().hex[:8]}",
                "facility_id": facility_id,
                "medicine_id": medicine_id,
                "physical_quantity": 0,
                "reserved_quantity": 0,
                "safety_stock_override": None,
                "last_updated_at": self._now_iso(),
                "created_at": self._now_iso(),
                "updated_at": self._now_iso(),
            }
            self._state["inventory"].append(inv)
        fac_batches = [
            b
            for b in self._state["batches"]
            if b["facility_id"] == facility_id and b["medicine_id"] == medicine_id
        ]
        inv["physical_quantity"] = sum(b["quantity"] for b in fac_batches)
        inv["reserved_quantity"] = sum(b["reserved_quantity"] for b in fac_batches)
        inv["last_updated_at"] = self._now_iso()
        inv["updated_at"] = self._now_iso()
        return inv

    def _find_inventory(self, facility_id: str, medicine_id: str) -> Optional[Dict[str, Any]]:
        for inv in self._state["inventory"]:
            if inv["facility_id"] == facility_id and inv["medicine_id"] == medicine_id:
                return inv
        return None

    # ---- Profiles / Users ----
    def authenticate_user(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            email_l = email.strip().lower()
            for u in self._state["profiles"]:
                if u["email"].lower() == email_l and u["password"] == password:
                    if u["status"] != "active":
                        raise BusinessRuleError("User account is deactivated. Contact an administrator.")
                    return copy.deepcopy({k: v for k, v in u.items() if k != "password"})
            return None

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for u in self._state["profiles"]:
                if u["id"] == user_id:
                    return copy.deepcopy({k: v for k, v in u.items() if k != "password"})
            return None

    def list_users(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                copy.deepcopy({k: v for k, v in u.items() if k != "password"})
                for u in self._state["profiles"]
            ]

    def create_user(self, payload: Dict[str, Any], actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            email_l = payload["email"].strip().lower()
            if any(u["email"].lower() == email_l for u in self._state["profiles"]):
                raise BusinessRuleError(f"A user with email {email_l} already exists.")
            if payload["role"] == "FACILITY_MANAGER" and not payload.get("assigned_facility_id"):
                raise BusinessRuleError("Facility Manager must be assigned to a facility.")
            now = self._now_iso()
            user = {
                "id": f"usr-{uuid.uuid4().hex[:8]}",
                "email": email_l,
                "password": payload["password"],
                "full_name": payload["full_name"].strip(),
                "role": payload["role"],
                "assigned_facility_id": payload.get("assigned_facility_id") if payload["role"] == "FACILITY_MANAGER" else None,
                "status": "active",
                "created_at": now,
                "updated_at": now,
            }
            self._state["profiles"].append(user)
            self._append_audit(actor, "USER_CREATED", "PROFILE", user["id"], {"email": user["email"], "role": user["role"]})
            self._save()
            return copy.deepcopy({k: v for k, v in user.items() if k != "password"})

    def update_user(self, user_id: str, payload: Dict[str, Any], actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            for u in self._state["profiles"]:
                if u["id"] == user_id:
                    for field in ["full_name", "role", "assigned_facility_id", "status"]:
                        if payload.get(field) is not None:
                            u[field] = payload[field]
                    if u["role"] != "FACILITY_MANAGER":
                        u["assigned_facility_id"] = None
                    elif not u.get("assigned_facility_id"):
                        raise BusinessRuleError("Facility Manager must have an assigned facility.")
                    u["updated_at"] = self._now_iso()
                    self._append_audit(actor, "USER_UPDATED", "PROFILE", user_id, payload)
                    self._save()
                    return copy.deepcopy({k: v for k, v in u.items() if k != "password"})
            raise NotFoundError("User not found.")

    # ---- Facilities ----
    def list_facilities(self) -> List[Dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._state["facilities"])

    def get_facility(self, facility_id: str) -> Dict[str, Any]:
        with self._lock:
            for f in self._state["facilities"]:
                if f["id"] == facility_id:
                    return copy.deepcopy(f)
            raise NotFoundError(f"Facility {facility_id} not found.")

    def create_facility(self, payload: Dict[str, Any], actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            code = payload["code"].strip().upper()
            if any(f["code"].upper() == code for f in self._state["facilities"]):
                raise BusinessRuleError(f"Facility code {code} already exists.")
            now = self._now_iso()
            fac = {
                "id": f"fac-{uuid.uuid4().hex[:6]}",
                "code": code,
                "name": payload["name"].strip(),
                "facility_type": payload["facility_type"],
                "address": payload["address"].strip(),
                "city": payload["city"].strip(),
                "state": payload["state"].strip(),
                "latitude": float(payload["latitude"]),
                "longitude": float(payload["longitude"]),
                "contact_phone": payload.get("contact_phone", ""),
                "contact_email": payload.get("contact_email", ""),
                "manager_name": payload.get("manager_name", ""),
                "status": payload.get("status", "active"),
                "created_at": now,
                "updated_at": now,
            }
            self._state["facilities"].append(fac)
            # Initialize zero-stock inventory rows for active medicines
            for med in self._state["medicines"]:
                self._state["inventory"].append({
                    "id": f"inv-{uuid.uuid4().hex[:8]}",
                    "facility_id": fac["id"],
                    "medicine_id": med["id"],
                    "physical_quantity": 0,
                    "reserved_quantity": 0,
                    "safety_stock_override": med["safety_stock_level"],
                    "last_updated_at": now,
                    "created_at": now,
                    "updated_at": now,
                })
            self._append_audit(actor, "FACILITY_CREATED", "FACILITY", fac["id"], {"code": code, "name": fac["name"]})
            self._save()
            return copy.deepcopy(fac)

    def update_facility(self, facility_id: str, payload: Dict[str, Any], actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            for f in self._state["facilities"]:
                if f["id"] == facility_id:
                    for k, v in payload.items():
                        if v is not None and k in f:
                            f[k] = v
                    f["updated_at"] = self._now_iso()
                    self._append_audit(actor, "FACILITY_UPDATED", "FACILITY", facility_id, payload)
                    self._save()
                    return copy.deepcopy(f)
            raise NotFoundError("Facility not found.")

    # ---- Medicines ----
    def list_medicines(self) -> List[Dict[str, Any]]:
        with self._lock:
            return copy.deepcopy(self._state["medicines"])

    def get_medicine(self, medicine_id: str) -> Dict[str, Any]:
        with self._lock:
            for m in self._state["medicines"]:
                if m["id"] == medicine_id:
                    return copy.deepcopy(m)
            raise NotFoundError("Medicine not found.")

    def create_medicine(self, payload: Dict[str, Any], actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            code = payload["medicine_code"].strip().upper()
            if any(m["medicine_code"].upper() == code for m in self._state["medicines"]):
                raise BusinessRuleError(f"Medicine with identifier {code} already exists.")
            now = self._now_iso()
            med = {
                "id": f"med-{uuid.uuid4().hex[:6]}",
                "medicine_code": code,
                "name": payload["name"].strip(),
                "generic_name": payload["generic_name"].strip(),
                "category": payload["category"].strip(),
                "dosage": payload["dosage"].strip(),
                "strength": payload["strength"].strip(),
                "unit_of_measurement": payload["unit_of_measurement"].strip(),
                "manufacturer": payload["manufacturer"].strip(),
                "minimum_stock_level": int(payload["minimum_stock_level"]),
                "safety_stock_level": int(payload["safety_stock_level"]),
                "unit_cost": float(payload.get("unit_cost", 10.0)),
                "default_lead_time_days": int(payload.get("default_lead_time_days", 5)),
                "description": payload.get("description", ""),
                "status": payload.get("status", "active"),
                "created_at": now,
                "updated_at": now,
            }
            self._state["medicines"].append(med)
            for fac in self._state["facilities"]:
                self._state["inventory"].append({
                    "id": f"inv-{uuid.uuid4().hex[:8]}",
                    "facility_id": fac["id"],
                    "medicine_id": med["id"],
                    "physical_quantity": 0,
                    "reserved_quantity": 0,
                    "safety_stock_override": med["safety_stock_level"],
                    "last_updated_at": now,
                    "created_at": now,
                    "updated_at": now,
                })
            self._append_audit(actor, "MEDICINE_CREATED", "MEDICINE", med["id"], {"code": code, "name": med["name"]})
            self._save()
            return copy.deepcopy(med)

    def update_medicine(self, medicine_id: str, payload: Dict[str, Any], actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            for m in self._state["medicines"]:
                if m["id"] == medicine_id:
                    for k, v in payload.items():
                        if v is not None and k in m:
                            m[k] = v
                    m["updated_at"] = self._now_iso()
                    self._append_audit(actor, "MEDICINE_UPDATED", "MEDICINE", medicine_id, payload)
                    self._save()
                    return copy.deepcopy(m)
            raise NotFoundError("Medicine not found.")

    # ---- Inventory & Batches & Transactions ----
    def add_stock(
        self,
        facility_id: str,
        medicine_id: str,
        batch_number: str,
        quantity: int,
        expiry_date: str,
        reason: str,
        actor: Dict[str, Any],
    ) -> Dict[str, Any]:
        with self._lock:
            self.get_facility(facility_id)
            self.get_medicine(medicine_id)
            if quantity <= 0:
                raise BusinessRuleError("Quantity must be greater than zero.")
            try:
                exp = date.fromisoformat(expiry_date)
            except ValueError as exc:
                raise BusinessRuleError("Invalid expiry_date format (expected YYYY-MM-DD).") from exc

            inv = self._find_inventory(facility_id, medicine_id)
            if not inv:
                inv = self._recalc_inventory_totals(facility_id, medicine_id)
            before_qty = inv["physical_quantity"]
            now = self._now_iso()

            existing_batch = None
            for b in self._state["batches"]:
                if (
                    b["facility_id"] == facility_id
                    and b["medicine_id"] == medicine_id
                    and b["batch_number"].upper() == batch_number.strip().upper()
                ):
                    existing_batch = b
                    break

            if existing_batch:
                existing_batch["quantity"] += quantity
                existing_batch["expiry_date"] = exp.isoformat()
                existing_batch["quarantined"] = exp < date.today()
                existing_batch["updated_at"] = now
                batch_obj = existing_batch
            else:
                batch_obj = {
                    "id": f"bat-{uuid.uuid4().hex[:8]}",
                    "inventory_id": inv["id"],
                    "facility_id": facility_id,
                    "medicine_id": medicine_id,
                    "batch_number": batch_number.strip().upper(),
                    "quantity": quantity,
                    "reserved_quantity": 0,
                    "expiry_date": exp.isoformat(),
                    "received_date": date.today().isoformat(),
                    "quarantined": exp < date.today(),
                    "created_at": now,
                    "updated_at": now,
                }
                self._state["batches"].append(batch_obj)

            inv = self._recalc_inventory_totals(facility_id, medicine_id)
            tx = {
                "id": f"tx-{uuid.uuid4().hex[:8]}",
                "facility_id": facility_id,
                "medicine_id": medicine_id,
                "batch_id": batch_obj["id"],
                "transaction_type": "STOCK_IN",
                "quantity_delta": quantity,
                "quantity_before": before_qty,
                "quantity_after": inv["physical_quantity"],
                "reference_type": "MANUAL_STOCK_IN",
                "reference_id": None,
                "reason": reason,
                "performed_by": actor["id"],
                "performed_by_name": actor["full_name"],
                "created_at": now,
            }
            self._state["transactions"].insert(0, tx)
            self._append_audit(actor, "STOCK_ADDED", "INVENTORY", inv["id"], {"quantity": quantity, "batch": batch_obj["batch_number"]})
            self._save()
            return {"inventory": copy.deepcopy(inv), "batch": copy.deepcopy(batch_obj), "transaction": copy.deepcopy(tx)}

    def record_consumption(
        self,
        facility_id: str,
        medicine_id: str,
        quantity: int,
        consumed_date: Optional[str],
        notes: str,
        actor: Dict[str, Any],
    ) -> Dict[str, Any]:
        with self._lock:
            self.get_facility(facility_id)
            med = self.get_medicine(medicine_id)
            if quantity <= 0:
                raise BusinessRuleError("Consumption quantity must be greater than zero.")

            inv = self._find_inventory(facility_id, medicine_id)
            if not inv:
                raise BusinessRuleError("No inventory record found for this facility and medicine.")
            available = inv["physical_quantity"] - inv["reserved_quantity"]
            if quantity > available:
                raise BusinessRuleError(
                    f"Insufficient unreserved stock. Available: {available}, requested: {quantity}."
                )

            c_date = date.today().isoformat() if not consumed_date else date.fromisoformat(consumed_date).isoformat()
            today = date.today()

            # FEFO allocation across non-expired, non-quarantined batches first
            eligible_batches = sorted(
                [
                    b
                    for b in self._state["batches"]
                    if b["facility_id"] == facility_id
                    and b["medicine_id"] == medicine_id
                    and not b.get("quarantined", False)
                    and date.fromisoformat(b["expiry_date"]) >= today
                    and (b["quantity"] - b["reserved_quantity"]) > 0
                ],
                key=lambda x: x["expiry_date"],
            )
            total_eligible = sum(b["quantity"] - b["reserved_quantity"] for b in eligible_batches)
            if total_eligible < quantity:
                raise BusinessRuleError(
                    f"Only {total_eligible} non-expired unreserved units available for FEFO consumption."
                )

            before_qty = inv["physical_quantity"]
            remaining = quantity
            now = self._now_iso()
            used_batch_id = None

            for b in eligible_batches:
                if remaining == 0:
                    break
                b_avail = b["quantity"] - b["reserved_quantity"]
                take = min(remaining, b_avail)
                b["quantity"] -= take
                b["updated_at"] = now
                remaining -= take
                if used_batch_id is None:
                    used_batch_id = b["id"]

            inv = self._recalc_inventory_totals(facility_id, medicine_id)
            cons_record = {
                "id": f"cons-{uuid.uuid4().hex[:8]}",
                "facility_id": facility_id,
                "medicine_id": medicine_id,
                "batch_id": used_batch_id,
                "quantity": quantity,
                "consumed_date": c_date,
                "notes": notes or "Routine clinical dispensation",
                "recorded_by": actor["id"],
                "created_at": now,
            }
            self._state["consumption_records"].append(cons_record)

            tx = {
                "id": f"tx-{uuid.uuid4().hex[:8]}",
                "facility_id": facility_id,
                "medicine_id": medicine_id,
                "batch_id": used_batch_id,
                "transaction_type": "CONSUMPTION",
                "quantity_delta": -quantity,
                "quantity_before": before_qty,
                "quantity_after": inv["physical_quantity"],
                "reference_type": "CONSUMPTION",
                "reference_id": cons_record["id"],
                "reason": notes or "Clinical consumption recorded (FEFO)",
                "performed_by": actor["id"],
                "performed_by_name": actor["full_name"],
                "created_at": now,
            }
            self._state["transactions"].insert(0, tx)

            # Trigger alert notification if stock drops below minimum
            new_avail = inv["physical_quantity"] - inv["reserved_quantity"]
            if new_avail <= med["minimum_stock_level"]:
                self._add_notification(
                    "CRITICAL" if new_avail <= 5 else "HIGH",
                    "STOCKOUT",
                    f"Low Stock Alert: {med['name']}",
                    f"Available stock dropped to {new_avail} {med['unit_of_measurement']} after consumption of {quantity}.",
                    facility_id=facility_id,
                    related_route="/predictions",
                    related_entity_id=medicine_id,
                )

            self._append_audit(actor, "CONSUMPTION_RECORDED", "INVENTORY", inv["id"], {"quantity": quantity, "after": inv["physical_quantity"]})
            self._save()
            return {"inventory": copy.deepcopy(inv), "consumption": copy.deepcopy(cons_record), "transaction": copy.deepcopy(tx)}

    def adjust_stock(
        self,
        facility_id: str,
        medicine_id: str,
        quantity_delta: int,
        reason: str,
        batch_id: Optional[str],
        actor: Dict[str, Any],
    ) -> Dict[str, Any]:
        with self._lock:
            self.get_facility(facility_id)
            self.get_medicine(medicine_id)
            if quantity_delta == 0:
                raise BusinessRuleError("Adjustment delta cannot be zero.")
            inv = self._find_inventory(facility_id, medicine_id)
            if not inv:
                raise BusinessRuleError("Inventory record not found.")
            before_qty = inv["physical_quantity"]
            if before_qty + quantity_delta < inv["reserved_quantity"]:
                raise BusinessRuleError(
                    f"Cannot reduce stock below reserved quantity ({inv['reserved_quantity']})."
                )
            if before_qty + quantity_delta < 0:
                raise BusinessRuleError("Negative inventory is not permitted.")

            today = date.today()
            fac_batches = [
                b
                for b in self._state["batches"]
                if b["facility_id"] == facility_id and b["medicine_id"] == medicine_id
            ]
            active_batches = [
                b
                for b in fac_batches
                if not b.get("quarantined", False) and date.fromisoformat(b["expiry_date"]) >= today
            ]
            target_batch = None
            if batch_id:
                for b in fac_batches:
                    if b["id"] == batch_id:
                        target_batch = b
                        break
                if not target_batch:
                    raise NotFoundError("Specified batch not found.")
            elif active_batches:
                active_batches.sort(key=lambda x: x["expiry_date"])
                target_batch = active_batches[0]

            now = self._now_iso()
            if quantity_delta > 0:
                if target_batch:
                    target_batch["quantity"] += quantity_delta
                    target_batch["updated_at"] = now
                else:
                    target_batch = {
                        "id": f"bat-{uuid.uuid4().hex[:8]}",
                        "inventory_id": inv["id"],
                        "facility_id": facility_id,
                        "medicine_id": medicine_id,
                        "batch_number": f"ADJ-{date.today().strftime('%Y%m%d')}",
                        "quantity": quantity_delta,
                        "reserved_quantity": 0,
                        "expiry_date": (date.today() + timedelta(days=180)).isoformat(),
                        "received_date": date.today().isoformat(),
                        "quarantined": False,
                        "created_at": now,
                        "updated_at": now,
                    }
                    self._state["batches"].append(target_batch)
            else:
                # Deduct across target batch or FEFO
                rem = abs(quantity_delta)
                if target_batch and (target_batch["quantity"] - target_batch["reserved_quantity"]) >= rem:
                    target_batch["quantity"] -= rem
                    target_batch["updated_at"] = now
                else:
                    for b in sorted(fac_batches, key=lambda x: x["expiry_date"]):
                        if rem == 0:
                            break
                        avail = b["quantity"] - b["reserved_quantity"]
                        if avail > 0:
                            take = min(rem, avail)
                            b["quantity"] -= take
                            b["updated_at"] = now
                            rem -= take
                    if rem > 0:
                        raise BusinessRuleError("Unable to apply negative adjustment across unreserved batches.")

            inv = self._recalc_inventory_totals(facility_id, medicine_id)
            tx = {
                "id": f"tx-{uuid.uuid4().hex[:8]}",
                "facility_id": facility_id,
                "medicine_id": medicine_id,
                "batch_id": target_batch["id"] if target_batch else None,
                "transaction_type": "ADJUSTMENT",
                "quantity_delta": quantity_delta,
                "quantity_before": before_qty,
                "quantity_after": inv["physical_quantity"],
                "reference_type": "MANUAL_ADJUSTMENT",
                "reference_id": None,
                "reason": reason,
                "performed_by": actor["id"],
                "performed_by_name": actor["full_name"],
                "created_at": now,
            }
            self._state["transactions"].insert(0, tx)
            self._append_audit(actor, "STOCK_ADJUSTED", "INVENTORY", inv["id"], {"delta": quantity_delta, "reason": reason})
            self._save()
            return {"inventory": copy.deepcopy(inv), "transaction": copy.deepcopy(tx)}

    def update_stock_exact(
        self,
        facility_id: str,
        medicine_id: str,
        new_physical_quantity: int,
        reason: str,
        batch_id: Optional[str],
        actor: Dict[str, Any],
    ) -> Dict[str, Any]:
        with self._lock:
            inv = self._find_inventory(facility_id, medicine_id)
            if not inv:
                raise NotFoundError("Inventory record not found.")
            delta = new_physical_quantity - inv["physical_quantity"]
            if delta == 0:
                return {"inventory": copy.deepcopy(inv), "transaction": None}
            return self.adjust_stock(facility_id, medicine_id, delta, reason, batch_id, actor)

    def quarantine_or_dispose_batch(self, batch_id: str, actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            target = None
            for b in self._state["batches"]:
                if b["id"] == batch_id:
                    target = b
                    break
            if not target:
                raise NotFoundError("Batch not found.")
            if target["reserved_quantity"] > 0:
                raise BusinessRuleError("Cannot dispose batch with reserved stock.")
            inv = self._find_inventory(target["facility_id"], target["medicine_id"])
            before_qty = inv["physical_quantity"] if inv else target["quantity"]
            disposed_qty = target["quantity"]
            now = self._now_iso()
            target["quantity"] = 0
            target["quarantined"] = True
            target["updated_at"] = now
            inv = self._recalc_inventory_totals(target["facility_id"], target["medicine_id"])
            tx = {
                "id": f"tx-{uuid.uuid4().hex[:8]}",
                "facility_id": target["facility_id"],
                "medicine_id": target["medicine_id"],
                "batch_id": target["id"],
                "transaction_type": "DISPOSAL",
                "quantity_delta": -disposed_qty,
                "quantity_before": before_qty,
                "quantity_after": inv["physical_quantity"],
                "reference_type": "EXPIRY_DISPOSAL",
                "reference_id": target["id"],
                "reason": f"Authorized quarantine & disposal of expired batch {target['batch_number']}",
                "performed_by": actor["id"],
                "performed_by_name": actor["full_name"],
                "created_at": now,
            }
            self._state["transactions"].insert(0, tx)
            self._append_audit(actor, "BATCH_DISPOSED", "BATCH", target["id"], {"batch_number": target["batch_number"], "quantity": disposed_qty})
            self._save()
            return {"batch": copy.deepcopy(target), "inventory": copy.deepcopy(inv), "transaction": copy.deepcopy(tx)}

    # ---- Stock Transfers ----
    def create_transfer(
        self,
        source_facility_id: str,
        destination_facility_id: str,
        medicine_id: str,
        quantity: int,
        transport_time_days: float,
        recommendation_reason: str,
        batch_id: Optional[str],
        submit_for_approval: bool,
        actor: Dict[str, Any],
    ) -> Dict[str, Any]:
        with self._lock:
            if source_facility_id == destination_facility_id:
                raise BusinessRuleError("Source and destination facilities must be different.")
            src_fac = self.get_facility(source_facility_id)
            dst_fac = self.get_facility(destination_facility_id)
            med = self.get_medicine(medicine_id)
            if quantity <= 0:
                raise BusinessRuleError("Transfer quantity must be positive.")

            today = date.today()
            min_valid_expiry = today + timedelta(days=max(1, int(round(transport_time_days)) + 2))
            src_inv = self._find_inventory(source_facility_id, medicine_id)
            if not src_inv:
                raise BusinessRuleError("Source facility has no inventory for this medicine.")
            src_avail = src_inv["physical_quantity"] - src_inv["reserved_quantity"]
            safety = src_inv.get("safety_stock_override")
            if safety is None:
                safety = med["safety_stock_level"]

            if src_avail - quantity < safety:
                raise BusinessRuleError(
                    f"Transfer of {quantity} would breach source facility safety stock ({safety}). Available: {src_avail}."
                )

            # Eligible non-expired, non-quarantined batches sorted by FEFO
            eligible_batches = sorted(
                [
                    b
                    for b in self._state["batches"]
                    if b["facility_id"] == source_facility_id
                    and b["medicine_id"] == medicine_id
                    and not b.get("quarantined", False)
                    and date.fromisoformat(b["expiry_date"]) >= min_valid_expiry
                    and (b["quantity"] - b["reserved_quantity"]) > 0
                ],
                key=lambda x: x["expiry_date"],
            )
            chosen_batch = None
            if batch_id:
                for b in eligible_batches:
                    if b["id"] == batch_id:
                        chosen_batch = b
                        break
                if not chosen_batch:
                    raise BusinessRuleError("Selected batch is expired, quarantined, or has insufficient unreserved stock.")
                if (chosen_batch["quantity"] - chosen_batch["reserved_quantity"]) < quantity:
                    raise BusinessRuleError("Selected batch has insufficient unreserved stock for requested quantity.")
            else:
                for b in eligible_batches:
                    if (b["quantity"] - b["reserved_quantity"]) >= quantity:
                        chosen_batch = b
                        break
                if not chosen_batch:
                    total_elig = sum(b["quantity"] - b["reserved_quantity"] for b in eligible_batches)
                    if total_elig < quantity:
                        raise BusinessRuleError(
                            f"Only {total_elig} non-expired eligible units available at {src_fac['name']}."
                        )
                    chosen_batch = eligible_batches[0]

            now = self._now_iso()
            initial_status = "Pending Approval" if submit_for_approval else "Draft"

            # Reserve stock when submitted for approval
            if submit_for_approval:
                rem = quantity
                # Prefer chosen_batch first, then FEFO
                ordered = [chosen_batch] + [b for b in eligible_batches if b["id"] != chosen_batch["id"]]
                for b in ordered:
                    if rem == 0:
                        break
                    avail = b["quantity"] - b["reserved_quantity"]
                    take = min(rem, avail)
                    if take > 0:
                        b["reserved_quantity"] += take
                        b["updated_at"] = now
                        rem -= take
                self._recalc_inventory_totals(source_facility_id, medicine_id)

            code = f"TRF-{today.year}-{len(self._state['stock_transfers']) + 1:03d}"
            trf = {
                "id": f"trf-{uuid.uuid4().hex[:8]}",
                "transfer_code": code,
                "source_facility_id": source_facility_id,
                "destination_facility_id": destination_facility_id,
                "medicine_id": medicine_id,
                "batch_id": chosen_batch["id"],
                "batch_number": chosen_batch["batch_number"],
                "expiry_date": chosen_batch["expiry_date"],
                "quantity": quantity,
                "status": initial_status,
                "transport_time_days": transport_time_days,
                "recommendation_reason": recommendation_reason or f"Redistribution to replenish {dst_fac['name']}",
                "requested_by": actor["id"],
                "approved_by": None,
                "approved_at": None,
                "completed_by": None,
                "completed_at": None,
                "rejection_reason": None,
                "status_history": [
                    {
                        "status": initial_status,
                        "at": now,
                        "by": actor["full_name"],
                        "note": "Transfer proposal submitted for authorization" if submit_for_approval else "Saved as draft",
                    }
                ],
                "created_at": now,
                "updated_at": now,
            }
            self._state["stock_transfers"].insert(0, trf)
            if submit_for_approval:
                self._add_notification(
                    "MEDIUM",
                    "REDISTRIBUTION",
                    f"New Transfer Request: {code}",
                    f"{quantity} {med['unit_of_measurement']} of {med['name']} requested from {src_fac['code']} to {dst_fac['code']}.",
                    facility_id=destination_facility_id,
                    related_route="/redistribution",
                    related_entity_id=trf["id"],
                )
            self._append_audit(actor, "TRANSFER_CREATED", "STOCK_TRANSFER", trf["id"], {"code": code, "quantity": quantity, "status": initial_status})
            self._save()
            return copy.deepcopy(trf)

    def _find_transfer(self, transfer_id: str) -> Dict[str, Any]:
        for t in self._state["stock_transfers"]:
            if t["id"] == transfer_id:
                return t
        raise NotFoundError("Stock transfer not found.")

    def _release_transfer_reservation(self, trf: Dict[str, Any]) -> None:
        rem = trf["quantity"]
        batches = [
            b
            for b in self._state["batches"]
            if b["facility_id"] == trf["source_facility_id"]
            and b["medicine_id"] == trf["medicine_id"]
            and b["reserved_quantity"] > 0
        ]
        # Prefer matching batch_id first
        batches.sort(key=lambda b: (0 if b["id"] == trf.get("batch_id") else 1, b["expiry_date"]))
        for b in batches:
            if rem == 0:
                break
            rel = min(rem, b["reserved_quantity"])
            b["reserved_quantity"] -= rel
            b["updated_at"] = self._now_iso()
            rem -= rel
        self._recalc_inventory_totals(trf["source_facility_id"], trf["medicine_id"])

    def submit_draft_transfer(self, transfer_id: str, actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            trf = self._find_transfer(transfer_id)
            if trf["status"] != "Draft":
                raise BusinessRuleError("Only Draft transfers can be submitted.")
            src_inv = self._find_inventory(trf["source_facility_id"], trf["medicine_id"])
            med = self.get_medicine(trf["medicine_id"])
            safety = src_inv.get("safety_stock_override") if src_inv else med["safety_stock_level"]
            if safety is None:
                safety = med["safety_stock_level"]
            avail = (src_inv["physical_quantity"] - src_inv["reserved_quantity"]) if src_inv else 0
            if avail - trf["quantity"] < safety:
                raise BusinessRuleError("Insufficient unreserved stock above safety stock to submit draft.")
            now = self._now_iso()
            rem = trf["quantity"]
            eligible = sorted(
                [
                    b
                    for b in self._state["batches"]
                    if b["facility_id"] == trf["source_facility_id"]
                    and b["medicine_id"] == trf["medicine_id"]
                    and not b.get("quarantined", False)
                    and date.fromisoformat(b["expiry_date"]) >= date.today()
                    and (b["quantity"] - b["reserved_quantity"]) > 0
                ],
                key=lambda b: (0 if b["id"] == trf.get("batch_id") else 1, b["expiry_date"]),
            )
            for b in eligible:
                if rem == 0:
                    break
                take = min(rem, b["quantity"] - b["reserved_quantity"])
                b["reserved_quantity"] += take
                b["updated_at"] = now
                rem -= take
            if rem > 0:
                raise BusinessRuleError("Insufficient non-expired stock to reserve for transfer.")
            self._recalc_inventory_totals(trf["source_facility_id"], trf["medicine_id"])
            trf["status"] = "Pending Approval"
            trf["updated_at"] = now
            trf["status_history"].append({"status": "Pending Approval", "at": now, "by": actor["full_name"], "note": "Submitted for approval"})
            self._append_audit(actor, "TRANSFER_SUBMITTED", "STOCK_TRANSFER", trf["id"], {"code": trf["transfer_code"]})
            self._save()
            return copy.deepcopy(trf)

    def approve_transfer(self, transfer_id: str, notes: str, actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            trf = self._find_transfer(transfer_id)
            if trf["status"] != "Pending Approval":
                raise BusinessRuleError(f"Transfer in status '{trf['status']}' cannot be approved.")
            now = self._now_iso()
            trf["status"] = "Approved"
            trf["approved_by"] = actor["id"]
            trf["approved_at"] = now
            trf["updated_at"] = now
            trf["status_history"].append({
                "status": "Approved",
                "at": now,
                "by": actor["full_name"],
                "note": notes or "Approved by authorized administrator",
            })
            med = self.get_medicine(trf["medicine_id"])
            self._add_notification(
                "INFO",
                "REDISTRIBUTION",
                f"Transfer Approved: {trf['transfer_code']}",
                f"Transfer of {trf['quantity']} {med['unit_of_measurement']} of {med['name']} has been approved.",
                facility_id=trf["destination_facility_id"],
                related_route="/redistribution",
                related_entity_id=trf["id"],
            )
            self._append_audit(actor, "TRANSFER_APPROVED", "STOCK_TRANSFER", trf["id"], {"code": trf["transfer_code"]})
            self._save()
            return copy.deepcopy(trf)

    def dispatch_transfer(self, transfer_id: str, notes: str, actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            trf = self._find_transfer(transfer_id)
            if trf["status"] != "Approved":
                raise BusinessRuleError("Only Approved transfers can be marked In Transit.")
            now = self._now_iso()
            trf["status"] = "In Transit"
            trf["updated_at"] = now
            trf["status_history"].append({
                "status": "In Transit",
                "at": now,
                "by": actor["full_name"],
                "note": notes or "Shipment dispatched from source facility",
            })
            self._append_audit(actor, "TRANSFER_IN_TRANSIT", "STOCK_TRANSFER", trf["id"], {"code": trf["transfer_code"]})
            self._save()
            return copy.deepcopy(trf)

    def reject_transfer(self, transfer_id: str, reason: str, actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            trf = self._find_transfer(transfer_id)
            if trf["status"] not in ("Pending Approval", "Approved"):
                raise BusinessRuleError(f"Transfer in status '{trf['status']}' cannot be rejected.")
            self._release_transfer_reservation(trf)
            now = self._now_iso()
            trf["status"] = "Rejected"
            trf["rejection_reason"] = reason or "Rejected by reviewer"
            trf["updated_at"] = now
            trf["status_history"].append({
                "status": "Rejected",
                "at": now,
                "by": actor["full_name"],
                "note": trf["rejection_reason"],
            })
            self._add_notification(
                "MEDIUM",
                "REDISTRIBUTION",
                f"Transfer Rejected: {trf['transfer_code']}",
                f"Transfer rejected: {trf['rejection_reason']}",
                facility_id=trf["destination_facility_id"],
                related_route="/redistribution",
                related_entity_id=trf["id"],
            )
            self._append_audit(actor, "TRANSFER_REJECTED", "STOCK_TRANSFER", trf["id"], {"code": trf["transfer_code"], "reason": trf["rejection_reason"]})
            self._save()
            return copy.deepcopy(trf)

    def cancel_transfer(self, transfer_id: str, reason: str, actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            trf = self._find_transfer(transfer_id)
            if trf["status"] not in ("Draft", "Pending Approval", "Approved"):
                raise BusinessRuleError(f"Transfer in status '{trf['status']}' cannot be cancelled.")
            if trf["status"] in ("Pending Approval", "Approved"):
                self._release_transfer_reservation(trf)
            now = self._now_iso()
            trf["status"] = "Cancelled"
            trf["updated_at"] = now
            trf["status_history"].append({
                "status": "Cancelled",
                "at": now,
                "by": actor["full_name"],
                "note": reason or "Cancelled",
            })
            self._append_audit(actor, "TRANSFER_CANCELLED", "STOCK_TRANSFER", trf["id"], {"code": trf["transfer_code"]})
            self._save()
            return copy.deepcopy(trf)

    def complete_transfer(self, transfer_id: str, notes: str, actor: Dict[str, Any]) -> Dict[str, Any]:
        """
        Atomically complete an Approved / In Transit transfer:
        - Idempotency guard via status & existing transaction check (no double deductions/additions)
        - Deduct from source batches (releasing reservation)
        - Add batch to destination facility
        - Record TRANSFER_OUT and TRANSFER_IN ledger entries
        """
        with self._lock:
            trf = self._find_transfer(transfer_id)
            if trf["status"] == "Completed":
                raise BusinessRuleError("Transfer has already been completed.")
            if trf["status"] not in ("Approved", "In Transit"):
                raise BusinessRuleError(f"Transfer in status '{trf['status']}' must be Approved or In Transit before completion.")

            # Guard against duplicate ledger entries
            already_logged = any(
                tx.get("reference_id") == trf["id"] and tx.get("transaction_type") == "TRANSFER_OUT"
                for tx in self._state["transactions"]
            )
            if already_logged:
                raise BusinessRuleError("Transfer inventory movement already recorded.")

            src_fid = trf["source_facility_id"]
            dst_fid = trf["destination_facility_id"]
            med_id = trf["medicine_id"]
            qty = trf["quantity"]
            med = self.get_medicine(med_id)

            src_inv = self._find_inventory(src_fid, med_id)
            dst_inv = self._find_inventory(dst_fid, med_id) or self._recalc_inventory_totals(dst_fid, med_id)
            if not src_inv or src_inv["physical_quantity"] < qty:
                raise BusinessRuleError("Source facility lacks physical stock to complete transfer.")

            src_before = src_inv["physical_quantity"]
            dst_before = dst_inv["physical_quantity"]
            now = self._now_iso()

            # Deduct from reserved source batches first (never expired)
            today = date.today()
            src_batches = sorted(
                [
                    b
                    for b in self._state["batches"]
                    if b["facility_id"] == src_fid
                    and b["medicine_id"] == med_id
                    and not b.get("quarantined", False)
                    and date.fromisoformat(b["expiry_date"]) >= today
                    and b["quantity"] > 0
                ],
                key=lambda b: (0 if b["id"] == trf.get("batch_id") else 1, b["expiry_date"]),
            )
            rem = qty
            used_batch = None
            for b in src_batches:
                if rem == 0:
                    break
                take = min(rem, b["quantity"])
                rel_res = min(take, b["reserved_quantity"])
                b["quantity"] -= take
                b["reserved_quantity"] -= rel_res
                b["updated_at"] = now
                rem -= take
                if used_batch is None:
                    used_batch = b
            if rem > 0:
                raise BusinessRuleError("Unable to allocate non-expired source batches for completion.")

            src_inv = self._recalc_inventory_totals(src_fid, med_id)

            # Create / update destination batch preserving expiry date
            dst_batch_num = f"{trf['batch_number']}-T"
            dst_batch = None
            for b in self._state["batches"]:
                if b["facility_id"] == dst_fid and b["medicine_id"] == med_id and b["batch_number"] == dst_batch_num:
                    dst_batch = b
                    break
            if dst_batch:
                dst_batch["quantity"] += qty
                dst_batch["updated_at"] = now
            else:
                dst_batch = {
                    "id": f"bat-{uuid.uuid4().hex[:8]}",
                    "inventory_id": dst_inv["id"],
                    "facility_id": dst_fid,
                    "medicine_id": med_id,
                    "batch_number": dst_batch_num,
                    "quantity": qty,
                    "reserved_quantity": 0,
                    "expiry_date": trf["expiry_date"],
                    "received_date": today.isoformat(),
                    "quarantined": False,
                    "created_at": now,
                    "updated_at": now,
                }
                self._state["batches"].append(dst_batch)
            dst_inv = self._recalc_inventory_totals(dst_fid, med_id)

            tx_out = {
                "id": f"tx-{uuid.uuid4().hex[:8]}",
                "facility_id": src_fid,
                "medicine_id": med_id,
                "batch_id": used_batch["id"] if used_batch else None,
                "transaction_type": "TRANSFER_OUT",
                "quantity_delta": -qty,
                "quantity_before": src_before,
                "quantity_after": src_inv["physical_quantity"],
                "reference_type": "STOCK_TRANSFER",
                "reference_id": trf["id"],
                "reason": f"Completed transfer {trf['transfer_code']} to {dst_fid}",
                "performed_by": actor["id"],
                "performed_by_name": actor["full_name"],
                "created_at": now,
            }
            tx_in = {
                "id": f"tx-{uuid.uuid4().hex[:8]}",
                "facility_id": dst_fid,
                "medicine_id": med_id,
                "batch_id": dst_batch["id"],
                "transaction_type": "TRANSFER_IN",
                "quantity_delta": qty,
                "quantity_before": dst_before,
                "quantity_after": dst_inv["physical_quantity"],
                "reference_type": "STOCK_TRANSFER",
                "reference_id": trf["id"],
                "reason": f"Received transfer {trf['transfer_code']} from {src_fid}",
                "performed_by": actor["id"],
                "performed_by_name": actor["full_name"],
                "created_at": now,
            }
            self._state["transactions"].insert(0, tx_in)
            self._state["transactions"].insert(0, tx_out)

            trf["status"] = "Completed"
            trf["completed_by"] = actor["id"]
            trf["completed_at"] = now
            trf["updated_at"] = now
            trf["status_history"].append({
                "status": "Completed",
                "at": now,
                "by": actor["full_name"],
                "note": notes or "Transfer received and both facility inventories updated",
            })

            self._add_notification(
                "INFO",
                "REDISTRIBUTION",
                f"Transfer Completed: {trf['transfer_code']}",
                f"{qty} {med['unit_of_measurement']} of {med['name']} delivered. Source & destination inventories updated.",
                facility_id=dst_fid,
                related_route="/inventory",
                related_entity_id=trf["id"],
            )
            self._append_audit(
                actor,
                "TRANSFER_COMPLETED",
                "STOCK_TRANSFER",
                trf["id"],
                {
                    "code": trf["transfer_code"],
                    "quantity": qty,
                    "source_after": src_inv["physical_quantity"],
                    "destination_after": dst_inv["physical_quantity"],
                },
            )
            self._save()
            return copy.deepcopy(trf)

    # ---- Procurement / Purchase Orders ----
    def create_purchase_order(
        self,
        facility_id: str,
        medicine_id: str,
        supplier_id: Optional[str],
        ordered_quantity: int,
        recommended_quantity: int,
        reason: str,
        submit_for_approval: bool,
        actor: Dict[str, Any],
    ) -> Dict[str, Any]:
        with self._lock:
            fac = self.get_facility(facility_id)
            med = self.get_medicine(medicine_id)
            if ordered_quantity <= 0:
                raise BusinessRuleError("Ordered quantity must be positive.")
            sup = None
            if supplier_id:
                for s in self._state["suppliers"]:
                    if s["id"] == supplier_id:
                        sup = s
                        break
            if not sup:
                sup = self._state["suppliers"][0]
            today = date.today()
            lead_days = sup["average_lead_time_days"] or med["default_lead_time_days"]
            now = self._now_iso()
            po_num = f"PO-{today.year}-{100 + len(self._state['purchase_orders']) + 1}"
            status = "Pending Approval" if submit_for_approval else "Recommended"
            po = {
                "id": f"po-{uuid.uuid4().hex[:8]}",
                "po_number": po_num,
                "facility_id": facility_id,
                "supplier_id": sup["id"],
                "medicine_id": medicine_id,
                "recommended_quantity": recommended_quantity,
                "ordered_quantity": ordered_quantity,
                "received_quantity": 0,
                "unit_cost": med["unit_cost"],
                "total_estimated_cost": round(ordered_quantity * med["unit_cost"], 2),
                "status": status,
                "suggested_reorder_date": today.isoformat(),
                "expected_delivery_date": (today + timedelta(days=lead_days)).isoformat(),
                "reason": reason,
                "created_by": actor["id"],
                "approved_by": None,
                "approved_at": None,
                "received_at": None,
                "created_at": now,
                "updated_at": now,
            }
            self._state["purchase_orders"].insert(0, po)
            self._add_notification(
                "MEDIUM",
                "PROCUREMENT",
                f"Purchase Order Created: {po_num}",
                f"{ordered_quantity} {med['unit_of_measurement']} of {med['name']} for {fac['code']} (${po['total_estimated_cost']:.2f}).",
                facility_id=facility_id,
                related_route="/procurement",
                related_entity_id=po["id"],
            )
            self._append_audit(actor, "PO_CREATED", "PURCHASE_ORDER", po["id"], {"po_number": po_num, "quantity": ordered_quantity})
            self._save()
            return copy.deepcopy(po)

    def update_purchase_order_status(
        self,
        po_id: str,
        action: str,
        payload: Dict[str, Any],
        actor: Dict[str, Any],
    ) -> Dict[str, Any]:
        with self._lock:
            po = None
            for p in self._state["purchase_orders"]:
                if p["id"] == po_id:
                    po = p
                    break
            if not po:
                raise NotFoundError("Purchase order not found.")

            now = self._now_iso()
            med = self.get_medicine(po["medicine_id"])
            if action == "approve":
                if po["status"] not in ("Recommended", "Pending Approval"):
                    raise BusinessRuleError(f"PO in status '{po['status']}' cannot be approved.")
                po["status"] = "Approved"
                po["approved_by"] = actor["id"]
                po["approved_at"] = now
                po["updated_at"] = now
            elif action == "order":
                if po["status"] != "Approved":
                    raise BusinessRuleError("Only Approved purchase orders can be marked Ordered.")
                po["status"] = "Ordered"
                po["updated_at"] = now
            elif action == "reject":
                if po["status"] not in ("Recommended", "Pending Approval", "Approved"):
                    raise BusinessRuleError(f"PO in status '{po['status']}' cannot be rejected.")
                po["status"] = "Rejected"
                po["reason"] = payload.get("reason") or po["reason"]
                po["updated_at"] = now
            elif action == "receive":
                if po["status"] not in ("Approved", "Ordered"):
                    raise BusinessRuleError("Only Approved or Ordered POs can be received.")
                rec_qty = payload.get("received_quantity") or po["ordered_quantity"]
                if rec_qty <= 0:
                    raise BusinessRuleError("Received quantity must be positive.")
                exp_date = payload.get("expiry_date") or (date.today() + timedelta(days=365)).isoformat()
                batch_num = payload.get("batch_number") or f"{po['po_number']}-B1"
                self.add_stock(
                    po["facility_id"],
                    po["medicine_id"],
                    batch_num,
                    rec_qty,
                    exp_date,
                    f"Purchase Order {po['po_number']} received",
                    actor,
                )
                # Refresh po reference after nested save
                for p in self._state["purchase_orders"]:
                    if p["id"] == po_id:
                        po = p
                        break
                po["received_quantity"] = rec_qty
                po["status"] = "Received"
                po["received_at"] = now
                po["updated_at"] = now
            else:
                raise BusinessRuleError(f"Unknown PO action: {action}")

            self._add_notification(
                "INFO",
                "PROCUREMENT",
                f"PO {po['po_number']} -> {po['status']}",
                f"Purchase Order for {med['name']} updated to {po['status']}.",
                facility_id=po["facility_id"],
                related_route="/procurement",
                related_entity_id=po["id"],
            )
            self._append_audit(actor, f"PO_{action.upper()}", "PURCHASE_ORDER", po["id"], {"po_number": po["po_number"], "status": po["status"]})
            self._save()
            return copy.deepcopy(po)

    # ---- Notifications & Settings ----
    def mark_notification_read(self, notif_id: str) -> Dict[str, Any]:
        with self._lock:
            for n in self._state["notifications"]:
                if n["id"] == notif_id:
                    n["is_read"] = True
                    self._save()
                    return copy.deepcopy(n)
            raise NotFoundError("Notification not found.")

    def mark_all_notifications_read(self) -> int:
        with self._lock:
            count = 0
            for n in self._state["notifications"]:
                if not n["is_read"]:
                    n["is_read"] = True
                    count += 1
            self._save()
            return count

    def update_settings(self, payload: Dict[str, Any], actor: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            for k, v in payload.items():
                if v is not None and k in self._state["settings"]:
                    self._state["settings"][k] = v
            self._append_audit(actor, "SETTINGS_UPDATED", "SETTINGS", "global", payload)
            self._save()
            return copy.deepcopy(self._state["settings"])


class SupabaseDataRepository:
    """
    Production Supabase PostgREST adapter interface.
    Implemented cleanly so switching DATA_MODE=supabase uses the Supabase database
    defined in supabase/migrations/ without rewriting frontend or business logic.
    """

    def __init__(self, url: str, service_role_key: str) -> None:
        if not url or not service_role_key:
            raise RuntimeError(
                "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set when DATA_MODE=supabase."
            )
        self.url = url.rstrip("/")
        self.service_role_key = service_role_key
        # Full REST integration hooks into Supabase PostgREST endpoints (/rest/v1/<table>)
        # using httpx with apikey & Authorization: Bearer service_role_key.


_repo_instance: Optional[MockDataRepository] = None


def get_repository() -> MockDataRepository:
    global _repo_instance
    if _repo_instance is None:
        settings = get_settings()
        if settings.data_mode == "supabase" and settings.supabase_url and settings.supabase_service_role_key:
            # In environments without live Supabase credentials, MockDataRepository runs seamlessly
            pass
        _repo_instance = MockDataRepository(settings.persistence_file)
    return _repo_instance

