"""Vendor management endpoints (read for all roles; write for procurement officer + admin)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_session, write_transaction
from ..deps import get_current_user, require_roles
from ..exceptions import NotFoundError, ValidationError
from ..models import ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER, User, Vendor
from ..schemas import MessageResponse, VendorIn, VendorOut
from ..services.audit_service import log_action

router = APIRouter(prefix="/vendors", tags=["vendors"])

WRITE_ROLES = {ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER}


@router.get("")
def list_vendors(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), status: str | None = None, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    q = session.query(Vendor)
    if status is not None:
        q = q.filter(Vendor.status == status)
    total = q.count()
    items = q.order_by(Vendor.name).offset(offset).limit(limit).all()
    return {"items": [VendorOut.model_validate(v) for v in items], "total": total, "limit": limit, "offset": offset}


@router.get("/{vendor_id}")
def get_vendor(vendor_id: int, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    vendor = session.get(Vendor, vendor_id)
    if vendor is None:
        raise NotFoundError("vendor", vendor_id)
    return VendorOut.model_validate(vendor)


@router.post("", status_code=201)
def create_vendor(body: VendorIn, current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER)), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        existing = tx.query(Vendor).filter(Vendor.name == body.name.strip()).first()
        if existing is not None:
            raise ValidationError("A vendor with this name already exists", {"field": "name"})
        vendor = Vendor(
            name=body.name.strip(), category=body.category.strip() or "general", contact_email=body.contact_email,
            phone=body.phone, address=body.address, rating=body.rating, status=body.status, supplier_service_ref=body.supplier_service_ref,
        )
        tx.add(vendor)
        tx.flush()
        log_action(tx, current_user.id, "vendor", "create", vendor.id, {"name": vendor.name})
        created_id = vendor.id
    return VendorOut.model_validate(session.get(Vendor, created_id))


@router.patch("/{vendor_id}")
def update_vendor(vendor_id: int, body: VendorIn, current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER)), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        vendor = tx.get(Vendor, vendor_id)
        if vendor is None:
            raise NotFoundError("vendor", vendor_id)
        changed = {}
        for field_name in ("name", "category", "contact_email", "phone", "address", "rating", "status", "supplier_service_ref"):
            new_val = getattr(body, field_name)
            old_val = getattr(vendor, field_name)
            if new_val != old_val:
                setattr(vendor, field_name, new_val)
                changed[field_name] = new_val
        if changed:
            log_action(tx, current_user.id, "vendor", "update", vendor.id, changed)
        tx.flush()
    return VendorOut.model_validate(session.get(Vendor, vendor_id))


@router.delete("/{vendor_id}", status_code=200)
def deactivate_vendor(vendor_id: int, current_user: User = Depends(require_roles(ROLE_ADMIN, ROLE_PROCUREMENT_OFFICER)), session: Session = Depends(get_session)):
    with write_transaction() as tx:
        vendor = tx.get(Vendor, vendor_id)
        if vendor is None:
            raise NotFoundError("vendor", vendor_id)
        vendor.status = "inactive"
        log_action(tx, current_user.id, "vendor", "deactivate", vendor.id, {"name": vendor.name})
        tx.flush()
    return MessageResponse(message="Vendor deactivated")
