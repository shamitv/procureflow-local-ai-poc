"""Supplier quotation endpoints — real HTTP via PycURL against the mock supplier service.

External calls happen OUTSIDE any DB transaction; results are persisted in a short
transaction immediately afterwards so budget/state integrity is never blocked by
supplier latency or failures.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_session, write_transaction
from ..deps import get_current_user
from ..exceptions import NotFoundError, ValidationError
from ..models import Quotation, User, Vendor, ROLE_EMPLOYEE
from ..schemas import CompareIn, QuotationFetchIn, QuotationOut
from ..services.audit_service import log_action
from ..services.supplier_client import SupplierClient

router = APIRouter(prefix="/quotations", tags=["quotations"])


def _check_simulate(simulate: str) -> None:
    """Simulated-failure hooks exist for local development only; they are rejected
    unless the server was explicitly started with ENABLE_TEST_HOOKS=true."""
    if simulate != "none" and not get_settings().enable_test_hooks:
        raise ValidationError("Simulate failure hooks are disabled on this server")


@router.post("/fetch")
def fetch_quote(body: QuotationFetchIn, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    _check_simulate(body.simulate)
    vendor = session.get(Vendor, body.vendor_id)
    if vendor is None:
        raise NotFoundError("vendor", body.vendor_id)
    ref = vendor.supplier_service_ref or str(vendor.id)

    client = SupplierClient()
    result = client.fetch_quote(ref, body.item_description, body.qty, simulate=body.simulate)

    # Persist the attempt (success or failure) for audit / history
    with write_transaction() as tx:
        quote = Quotation(
            vendor_id=vendor.id,
            requested_by_user_id=current_user.id,
            request_id=body.request_id,
            item_description=body.item_description,
            amount_paise=result.data["total_paise"] if result.status == "success" and result.data else None,
            availability_status=result.data["availability"] if result.status == "success" and result.data else None,
            delivery_days=result.data["delivery_days"] if result.status == "success" and result.data else None,
            raw_response=result.raw_response,
            status=result.status,
            error_message=result.error_message,
            fetched_at=datetime.now(timezone.utc),
        )
        tx.add(quote)
        log_action(tx, current_user.id, "quotation", f"fetch_{result.status}", quote.id, {"vendor_id": vendor.id, "item": body.item_description, "qty": body.qty, "status": result.status})
        tx.flush()
        created_id = quote.id
    return QuotationOut.model_validate(session.get(Quotation, created_id))


@router.post("/compare")
def compare_quotes(body: CompareIn, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    for item in body.items:
        _check_simulate(item.simulate)
    client = SupplierClient()
    items = []
    for item in body.items:
        vendor = session.get(Vendor, item.vendor_id)
        if vendor is None:
            raise NotFoundError("vendor", item.vendor_id)
        ref = vendor.supplier_service_ref or str(vendor.id)
        result = client.fetch_quote(ref, item.item_description, item.qty, simulate=item.simulate)
        items.append({
            "vendor_id": vendor.id,
            "vendor_name": vendor.name,
            "item_description": item.item_description,
            "status": result.status,
            "amount_paise": result.data["total_paise"] if result.status == "success" and result.data else None,
            "availability": result.data["availability"] if result.status == "success" and result.data else None,
            "delivery_days": result.data["delivery_days"] if result.status == "success" and result.data else None,
            "error_message": result.error_message,
            "latency_ms": result.latency_ms,
        })
    # Persist each attempt as a quotation row (best-effort; failures included)
    with write_transaction() as tx:
        for it in items:
            quote = Quotation(
                vendor_id=it["vendor_id"],
                requested_by_user_id=current_user.id,
                item_description=it["item_description"],
                amount_paise=it["amount_paise"],
                availability_status=it["availability"],
                delivery_days=it["delivery_days"],
                status=it["status"],
                error_message=it["error_message"],
                fetched_at=datetime.now(timezone.utc),
            )
            tx.add(quote)
        log_action(tx, current_user.id, "quotation", "compare", None, {"items": len(items)})
        tx.flush()
    successful = [i for i in items if i["status"] == "success" and i["amount_paise"] is not None]
    cheapest = min(successful, key=lambda i: i["amount_paise"], default=None)
    fastest = min(successful, key=lambda i: (i["delivery_days"] or 10**9), default=None)
    return {
        "items": items,
        "best_price_vendor_id": cheapest["vendor_id"] if cheapest else None,
        "cheapest_delivery_vendor_id": fastest["vendor_id"] if fastest else None,
    }


@router.get("")
def list_quotations(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), vendor_id: int | None = None, status: str | None = None, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    q = session.query(Quotation)
    # Employees only see their own fetched quotes; other roles see everything
    if current_user.role == ROLE_EMPLOYEE:
        q = q.filter(Quotation.requested_by_user_id == current_user.id)
    if vendor_id is not None:
        q = q.filter(Quotation.vendor_id == vendor_id)
    if status is not None:
        q = q.filter(Quotation.status == status)
    total = q.count()
    items = q.order_by(Quotation.fetched_at.desc()).offset(offset).limit(limit).all()
    return {"items": [QuotationOut.model_validate(q2) for q2 in items], "total": total, "limit": limit, "offset": offset}


@router.get("/{quotation_id}")
def get_quotation(quotation_id: int, current_user: User = Depends(get_current_user), session: Session = Depends(get_session)):
    quote = session.get(Quotation, quotation_id)
    if quote is None:
        raise NotFoundError("quotation", quotation_id)
    # Employees may only read their own quotes
    if current_user.role == ROLE_EMPLOYEE and quote.requested_by_user_id != current_user.id:
        raise NotFoundError("quotation", quotation_id)
    return QuotationOut.model_validate(quote)
