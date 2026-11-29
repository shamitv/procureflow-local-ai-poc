"""Pydantic schemas — request/response models. Money is accepted/returned in INR (rupees); stored internally as integer paise."""
from datetime import datetime
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Money = Decimal  # rupees at the boundary


def rupees_to_paise(amount: Decimal | float | str) -> int:
    """Convert INR to integer paise using banker's rounding (half-even) so values like
    10.999 are not silently truncated toward zero."""
    d = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    return int((d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))


def paise_to_rupees(paise: int) -> Decimal:
    return Decimal(paise) / 100


class LineItemIn(BaseModel):
    item_name: str = Field(min_length=1, max_length=300)
    sku: str | None = Field(default=None, max_length=100)
    quantity: int = Field(gt=0, le=100000)
    unit_price: Money = Field(ge=Decimal("0"))  # INR per unit

    @field_validator("item_name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("item_name cannot be blank")
        return v


class RequestCreate(BaseModel):
    """Note: no client-controlled tax rate — the server always applies settings.tax_rate_default.
    Extra fields (e.g. a legacy `tax_rate`) are silently ignored by pydantic v2 defaults."""
    title: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    lines: list[LineItemIn] = Field(min_length=1, max_length=50)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("title cannot be blank")
        return v


class RequestUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=2000)
    lines: list[LineItemIn] | None = Field(default=None, min_length=1, max_length=50)


class LineItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_name: str
    sku: str | None
    quantity: int
    unit_price_paise: int
    line_total_paise: int
    sort_order: int


class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_id: int
    approver_user_id: int
    level: str
    action: str
    comment: str | None
    created_at: datetime


class PurchaseRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    request_number: str
    requester_user_id: int
    department_id: int | None
    title: str
    description: str | None
    currency: str
    subtotal_paise: int
    tax_rate: float
    tax_paise: int
    total_paise: int
    status: str
    rejection_reason: str | None
    submitted_at: datetime | None
    version: int
    created_at: datetime
    updated_at: datetime
    line_items: list[LineItemOut] = []
    approvals: list[ApprovalOut] = []


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    department_id: int | None
    is_active: bool
    created_at: datetime


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    allocated_budget_paise: int
    reserved_budget_paise: int
    committed_budget_paise: int
    actual_budget_paise: int
    available_budget_paise: int
    utilization_pct: float
    version: int
    created_at: datetime


class VendorIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(default="general", max_length=100)
    contact_email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=500)
    rating: float = Field(default=3.0, ge=0, le=5)
    status: Literal["active", "inactive"] = "active"
    supplier_service_ref: str | None = Field(default=None, max_length=100)


class VendorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    contact_email: str | None
    phone: str | None
    address: str | None
    rating: float
    status: str
    supplier_service_ref: str | None
    created_at: datetime


class POLineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    description: str
    quantity: int
    unit_price_paise: int
    line_total_paise: int
    sort_order: int


class PurchaseOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    po_number: str
    request_id: int
    vendor_id: int
    procurement_officer_user_id: int
    subtotal_paise: int
    tax_paise: int
    total_paise: int
    status: str
    created_at: datetime
    fulfilled_at: datetime | None
    lines: list[POLineOut] = []


class QuotationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vendor_id: int
    requested_by_user_id: int | None
    request_id: int | None
    item_description: str
    amount_paise: int | None
    availability_status: str | None
    delivery_days: int | None
    raw_response: dict | None
    status: str
    error_message: str | None
    fetched_at: datetime


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=200)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ApproveRejectIn(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class RejectIn(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)


class POCreateIn(BaseModel):
    request_id: int
    vendor_id: int


class QuotationFetchIn(BaseModel):
    vendor_id: int
    item_description: str = Field(min_length=1, max_length=300)
    qty: int = Field(gt=0, le=100000)
    request_id: int | None = None
    simulate: Literal["none", "timeout", "malformed", "unavailable", "slow"] = "none"


class CompareItemIn(BaseModel):
    vendor_id: int
    item_description: str = Field(min_length=1, max_length=300)
    qty: int = Field(gt=0, le=100000)
    simulate: Literal["none", "timeout", "malformed", "unavailable", "slow"] = "none"


class CompareIn(BaseModel):
    items: list[CompareItemIn] = Field(min_length=1, max_length=20)


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict | list | None = None


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class MessageResponse(BaseModel):
    message: str
