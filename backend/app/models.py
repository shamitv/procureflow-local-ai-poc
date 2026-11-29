"""SQLAlchemy models — ProcureFlow schema (SQLite, integer paise for money)."""
from datetime import datetime, timezone

from sqlalchemy import (
    JSON, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# ---------------------------------------------------------------- enums as plain strings (SQLite has no ENUM)
ROLE_EMPLOYEE = "employee"
ROLE_DEPT_MANAGER = "dept_manager"
ROLE_FINANCE_APPROVER = "finance_approver"
ROLE_PROCUREMENT_OFFICER = "procurement_officer"
ROLE_ADMIN = "admin"
VALID_ROLES = {ROLE_EMPLOYEE, ROLE_DEPT_MANAGER, ROLE_FINANCE_APPROVER, ROLE_PROCUREMENT_OFFICER, ROLE_ADMIN}

REQUEST_DRAFT = "draft"
REQUEST_SUBMITTED = "submitted"
REQUEST_PENDING_FINANCE = "pending_finance"
REQUEST_FULLY_APPROVED = "fully_approved"
REQUEST_REJECTED = "rejected"
REQUEST_CANCELLED = "cancelled"
REQUEST_FULFILLED = "fulfilled"
VALID_REQUEST_STATUSES = {
    REQUEST_DRAFT, REQUEST_SUBMITTED, REQUEST_PENDING_FINANCE,
    REQUEST_FULLY_APPROVED, REQUEST_REJECTED, REQUEST_CANCELLED, REQUEST_FULFILLED,
}

PO_CREATED = "created"
PO_FULFILLED = "fulfilled"
PO_CANCELLED = "cancelled"
VALID_PO_STATUSES = {PO_CREATED, PO_FULFILLED, PO_CANCELLED}

QUOTATION_SUCCESS = "success"
QUOTATION_FAILED = "failed"
QUOTATION_TIMEOUT = "timeout"
QUOTATION_MALFORMED = "malformed"
VALID_QUOTATION_STATUSES = {QUOTATION_SUCCESS, QUOTATION_FAILED, QUOTATION_TIMEOUT, QUOTATION_MALFORMED}

AVAILABILITY_IN_STOCK = "in_stock"
AVAILABILITY_LOW_STOCK = "low_stock"
AVAILABILITY_OUT_OF_STOCK = "out_of_stock"
VALID_AVAILABILITY = {AVAILABILITY_IN_STOCK, AVAILABILITY_LOW_STOCK, AVAILABILITY_OUT_OF_STOCK}

APPROVAL_LEVEL_MANAGER = "manager"
APPROVAL_LEVEL_FINANCE = "finance"
APPROVAL_ACTION_APPROVE = "approve"
APPROVAL_ACTION_REJECT = "reject"

VENDOR_ACTIVE = "active"
VENDOR_INACTIVE = "inactive"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    is_active: Mapped[bool] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    department: Mapped["Department | None"] = relationship(back_populates="users")
    requests: Mapped[list["PurchaseRequest"]] = relationship(back_populates="requester", cascade="all, delete-orphan")

    __table_args__ = (CheckConstraint(f"role IN ('{ROLE_EMPLOYEE}','{ROLE_DEPT_MANAGER}','{ROLE_FINANCE_APPROVER}','{ROLE_PROCUREMENT_OFFICER}','{ROLE_ADMIN}')", name="ck_users_role"),)


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    allocated_budget_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reserved_budget_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    committed_budget_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    actual_budget_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    users: Mapped[list["User"]] = relationship(back_populates="department")
    requests: Mapped[list["PurchaseRequest"]] = relationship(back_populates="department")

    __table_args__ = (
        CheckConstraint("allocated_budget_paise >= 0", name="ck_departments_allocated_nonneg"),
        CheckConstraint("reserved_budget_paise >= 0", name="ck_departments_reserved_nonneg"),
        CheckConstraint("committed_budget_paise >= 0", name="ck_departments_committed_nonneg"),
        CheckConstraint("actual_budget_paise >= 0", name="ck_departments_actual_nonneg"),
        CheckConstraint("reserved_budget_paise + committed_budget_paise + actual_budget_paise <= allocated_budget_paise", name="ck_departments_balance_lte_allocated"),
    )

    @property
    def available_budget_paise(self) -> int:
        return self.allocated_budget_paise - self.reserved_budget_paise - self.committed_budget_paise - self.actual_budget_paise


class Vendor(Base):
    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False, default="general")
    contact_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    rating: Mapped[float] = mapped_column(default=3.0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=VENDOR_ACTIVE, nullable=False)
    supplier_service_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    quotations: Mapped[list["Quotation"]] = relationship(back_populates="vendor")
    purchase_orders: Mapped[list["PurchaseOrder"]] = relationship(back_populates="vendor")

    __table_args__ = (CheckConstraint(f"status IN ('{VENDOR_ACTIVE}','{VENDOR_INACTIVE}')", name="ck_vendors_status"),)


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    requester_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    subtotal_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tax_rate: Mapped[float] = mapped_column(default=0.18, nullable=False)
    tax_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default=REQUEST_DRAFT, nullable=False, index=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    requester: Mapped["User"] = relationship(back_populates="requests")
    department: Mapped["Department | None"] = relationship(back_populates="requests")
    line_items: Mapped[list["RequestLineItem"]] = relationship(back_populates="request", cascade="all, delete-orphan", order_by="RequestLineItem.sort_order")
    approvals: Mapped[list["Approval"]] = relationship(back_populates="request", cascade="all, delete-orphan", order_by="Approval.created_at")
    purchase_order: Mapped["PurchaseOrder | None"] = relationship(back_populates="request", uselist=False)

    __table_args__ = (
        CheckConstraint("subtotal_paise >= 0 AND tax_paise >= 0 AND total_paise >= 0", name="ck_requests_amounts_nonneg"),
        CheckConstraint(f"status IN ('{REQUEST_DRAFT}','{REQUEST_SUBMITTED}','{REQUEST_PENDING_FINANCE}','{REQUEST_FULLY_APPROVED}','{REQUEST_REJECTED}','{REQUEST_CANCELLED}','{REQUEST_FULFILLED}')", name="ck_requests_status"),
    )


class RequestLineItem(Base):
    __tablename__ = "request_line_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    item_name: Mapped[str] = mapped_column(String(300), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(100), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    request: Mapped["PurchaseRequest"] = relationship(back_populates="line_items")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_line_items_quantity_positive"),
        CheckConstraint("unit_price_paise >= 0 AND line_total_paise >= 0", name="ck_line_items_amounts_nonneg"),
    )


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    approver_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    level: Mapped[str] = mapped_column(String(20), nullable=False)   # manager | finance
    action: Mapped[str] = mapped_column(String(20), nullable=False)   # approve | reject
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    request: Mapped["PurchaseRequest"] = relationship(back_populates="approvals")
    approver: Mapped["User"] = relationship()

    __table_args__ = (
        CheckConstraint(f"level IN ('{APPROVAL_LEVEL_MANAGER}','{APPROVAL_LEVEL_FINANCE}')", name="ck_approvals_level"),
        CheckConstraint(f"action IN ('{APPROVAL_ACTION_APPROVE}','{APPROVAL_ACTION_REJECT}')", name="ck_approvals_action"),
    )


class Quotation(Base):
    __tablename__ = "quotations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id"), nullable=False, index=True)
    requested_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    request_id: Mapped[int | None] = mapped_column(ForeignKey("purchase_requests.id"), nullable=True, index=True)
    item_description: Mapped[str] = mapped_column(String(300), nullable=False)
    amount_paise: Mapped[int | None] = mapped_column(Integer, nullable=True)
    availability_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    delivery_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    raw_response: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default=QUOTATION_SUCCESS, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    vendor: Mapped["Vendor"] = relationship(back_populates="quotations")

    __table_args__ = (CheckConstraint(f"status IN ('{QUOTATION_SUCCESS}','{QUOTATION_FAILED}','{QUOTATION_TIMEOUT}','{QUOTATION_MALFORMED}')", name="ck_quotations_status"),)


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    po_number: Mapped[str] = mapped_column(String(30), unique=True, nullable=False, index=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("purchase_requests.id"), unique=True, nullable=False, index=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id"), nullable=False, index=True)
    procurement_officer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    subtotal_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tax_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_paise: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default=PO_CREATED, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    fulfilled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    request: Mapped["PurchaseRequest"] = relationship(back_populates="purchase_order")
    vendor: Mapped["Vendor"] = relationship(back_populates="purchase_orders")
    procurement_officer: Mapped["User"] = relationship()
    lines: Mapped[list["POLine"]] = relationship(back_populates="po", cascade="all, delete-orphan", order_by="POLine.sort_order")

    __table_args__ = (
        CheckConstraint("subtotal_paise >= 0 AND tax_paise >= 0 AND total_paise >= 0", name="ck_pos_amounts_nonneg"),
        CheckConstraint(f"status IN ('{PO_CREATED}','{PO_FULFILLED}','{PO_CANCELLED}')", name="ck_pos_status"),
    )


class POLine(Base):
    __tablename__ = "po_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    po_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    line_total_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    po: Mapped["PurchaseOrder"] = relationship(back_populates="lines")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_po_lines_quantity_positive"),
        CheckConstraint("unit_price_paise >= 0 AND line_total_paise >= 0", name="ck_po_lines_amounts_nonneg"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)

    actor: Mapped["User | None"] = relationship()


Index("ix_requests_status_dept", PurchaseRequest.status, PurchaseRequest.department_id)
Index("ix_audit_entity", AuditLog.entity_type, AuditLog.entity_id)
