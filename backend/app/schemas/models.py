from typing import Literal, Optional
from pydantic import BaseModel, Field


RoleType = Literal["ADMIN", "FACILITY_MANAGER", "PROCUREMENT_OFFICER"]
FacilityType = Literal[
    "Government Hospital",
    "District Medical Centre",
    "Primary Healthcare Centre",
]
TransferStatus = Literal[
    "Draft",
    "Pending Approval",
    "Approved",
    "In Transit",
    "Completed",
    "Rejected",
    "Cancelled",
]
ProcurementStatus = Literal[
    "Recommended",
    "Pending Approval",
    "Approved",
    "Ordered",
    "Received",
    "Rejected",
]


class LoginRequest(BaseModel):
    email: str
    password: str
    remember_me: bool = False


class FacilityCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    facility_type: FacilityType
    address: str = Field(..., min_length=3)
    city: str = Field(..., min_length=2)
    state: str = Field(..., min_length=2)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    contact_phone: str = ""
    contact_email: str = ""
    manager_name: str = ""
    status: Literal["active", "inactive"] = "active"


class FacilityUpdate(BaseModel):
    name: Optional[str] = None
    facility_type: Optional[FacilityType] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    manager_name: Optional[str] = None
    status: Optional[Literal["active", "inactive"]] = None


class MedicineCreate(BaseModel):
    medicine_code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    generic_name: str = Field(..., min_length=2)
    category: str = Field(..., min_length=2)
    dosage: str = Field(..., min_length=1)
    strength: str = Field(..., min_length=1)
    unit_of_measurement: str = Field(..., min_length=1)
    manufacturer: str = Field(..., min_length=2)
    minimum_stock_level: int = Field(..., ge=0)
    safety_stock_level: int = Field(..., ge=0)
    unit_cost: float = Field(default=10.0, ge=0)
    default_lead_time_days: int = Field(default=5, ge=1)
    description: str = ""
    status: Literal["active", "inactive"] = "active"


class MedicineUpdate(BaseModel):
    name: Optional[str] = None
    generic_name: Optional[str] = None
    category: Optional[str] = None
    dosage: Optional[str] = None
    strength: Optional[str] = None
    unit_of_measurement: Optional[str] = None
    manufacturer: Optional[str] = None
    minimum_stock_level: Optional[int] = Field(default=None, ge=0)
    safety_stock_level: Optional[int] = Field(default=None, ge=0)
    unit_cost: Optional[float] = Field(default=None, ge=0)
    default_lead_time_days: Optional[int] = Field(default=None, ge=1)
    description: Optional[str] = None
    status: Optional[Literal["active", "inactive"]] = None


class StockAddRequest(BaseModel):
    facility_id: str
    medicine_id: str
    batch_number: str = Field(..., min_length=2)
    quantity: int = Field(..., gt=0)
    expiry_date: str
    reason: str = "Incoming stock received"


class StockUpdateRequest(BaseModel):
    facility_id: str
    medicine_id: str
    batch_id: Optional[str] = None
    new_physical_quantity: int = Field(..., ge=0)
    reason: str = Field(..., min_length=3)


class StockConsumeRequest(BaseModel):
    facility_id: str
    medicine_id: str
    quantity: int = Field(..., gt=0)
    consumed_date: Optional[str] = None
    notes: str = "Routine clinical consumption"


class StockAdjustRequest(BaseModel):
    facility_id: str
    medicine_id: str
    batch_id: Optional[str] = None
    quantity_delta: int
    reason: str = Field(..., min_length=3)


class TransferCreateRequest(BaseModel):
    source_facility_id: str
    destination_facility_id: str
    medicine_id: str
    quantity: int = Field(..., gt=0)
    batch_id: Optional[str] = None
    recommendation_reason: str = ""
    submit_for_approval: bool = True


class TransferActionRequest(BaseModel):
    notes: str = ""
    reason: str = ""


class ProcurementCreateRequest(BaseModel):
    facility_id: str
    medicine_id: str
    supplier_id: Optional[str] = None
    ordered_quantity: int = Field(..., gt=0)
    reason: str = "Replenishment purchase order"
    submit_for_approval: bool = True


class ProcurementActionRequest(BaseModel):
    notes: str = ""
    reason: str = ""
    received_quantity: Optional[int] = Field(default=None, gt=0)
    batch_number: Optional[str] = None
    expiry_date: Optional[str] = None


class AIExplainRequest(BaseModel):
    facility_id: str
    medicine_id: str
    question: Optional[str] = None


class WhatIfRequest(BaseModel):
    facility_id: str
    medicine_id: str
    source_facility_id: Optional[str] = None
    transfer_quantity: Optional[int] = Field(default=None, ge=0)
    procurement_quantity: Optional[int] = Field(default=None, ge=0)
    supplier_lead_time_days: Optional[int] = Field(default=None, ge=1)


class SettingsUpdateRequest(BaseModel):
    organization_name: Optional[str] = None
    default_facility_id: Optional[str] = None
    risk_critical_days: Optional[int] = Field(default=None, ge=1, le=30)
    risk_high_days: Optional[int] = Field(default=None, ge=2, le=60)
    risk_medium_days: Optional[int] = Field(default=None, ge=3, le=90)
    safety_stock_multiplier: Optional[float] = Field(default=None, ge=0.5, le=3.0)
    email_notifications_enabled: Optional[bool] = None
    critical_alerts_enabled: Optional[bool] = None
    expiry_alert_days: Optional[int] = Field(default=None, ge=7, le=180)


class UserCreateRequest(BaseModel):
    email: str
    full_name: str = Field(..., min_length=2)
    role: RoleType
    assigned_facility_id: Optional[str] = None
    password: str = Field(default="Medistock@2026", min_length=6)


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    role: Optional[RoleType] = None
    assigned_facility_id: Optional[str] = None
    status: Optional[Literal["active", "inactive"]] = None

