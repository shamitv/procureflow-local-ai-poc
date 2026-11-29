"""Mock supplier service — simulates external vendor APIs.

Real HTTP target for the main ProcureFlow app (called via PycURL). Deterministic
pseudo-random pricing seeded by vendor+item so comparisons are stable across refreshes.
Failure simulation hooks (query param ?simulate= or header X-Simulate):
  timeout     → sleep beyond client timeout then return 200 (client must time out gracefully)
  malformed   → return HTTP 200 with invalid JSON body / schema-violating payload
  unavailable → return HTTP 503 immediately
  slow        → sleep just under/over threshold to exercise retry logic
"""
import hashlib
import json
import random
import time
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI(title="ProcureFlow Mock Supplier Service", version="1.0.0")

TAX_RATE = 0.18
AVAILABILITY_POOL = ["in_stock", "low_stock", "out_of_stock"]

# Deterministic vendor catalog — simulates a real supplier's product range
VENDOR_CATALOG = {
    "vendor-001": {"base_price_paise": 7_500_00, "name": "TechSource India"},
    "vendor-002": {"base_price_paise": 4_200_00, "name": "OfficeMart Supplies"},
    "vendor-003": {"base_price_paise": 9_800_00, "name": "Global Logistics Co"},
    "vendor-004": {"base_price_paise": 3_100_00, "name": "PrintPro Services"},
    "vendor-005": {"base_price_paise": 6_400_00, "name": "CloudHost Solutions"},
}
DEFAULT_BASE_PRICE_PAISE = 5_000_00


def _seed(*parts) -> int:
    h = hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:16], 16)


class QuoteOut(BaseModel):
    vendor_id: str
    item_sku: str
    unit_price_paise: int
    tax_rate: float
    total_paise: int
    availability: str
    delivery_days: int
    valid_until: str
    currency: str = "INR"


@app.get("/health")
def health():
    return {"status": "healthy", "service": "mock-supplier", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/quotes/{vendor_ref}")
def get_quote(vendor_ref: str, item: str = Query(..., min_length=1), qty: int = Query(1, gt=0, le=100000), simulate: str | None = Query(default=None), request: Request = None):
    sim = simulate or (request.headers.get("x-simulate") if request else None) or "none"
    if sim == "timeout":
        time.sleep(10)  # longer than the client's total timeout — client must abort gracefully
        return JSONResponse(status_code=200, content={"error": "should never be reached by a well-behaved client"})
    if sim == "unavailable":
        return JSONResponse(status_code=503, content={"detail": "supplier service unavailable"})
    if sim == "slow":
        time.sleep(4.5)  # under the client's total timeout but slow enough to show latency
    if sim == "malformed":
        return JSONResponse(status_code=200, content={"not_a_quote": True, "garbage": [1, 2, 3]})

    vendor = VENDOR_CATALOG.get(vendor_ref, {"base_price_paise": DEFAULT_BASE_PRICE_PAISE, "name": f"Vendor {vendor_ref}"})
    seed = _seed(vendor_ref, item, qty)
    rng = random.Random(seed)
    base = vendor["base_price_paise"]
    # Deterministic price variation ±20% by item+qty
    unit_price = int(base * rng.uniform(0.80, 1.20))
    availability = AVAILABILITY_POOL[seed % len(AVAILABILITY_POOL)]
    delivery_days = rng.randint(3, 21)
    total = unit_price * qty + int(unit_price * qty * TAX_RATE)
    valid_until = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
    return QuoteOut(
        vendor_id=vendor_ref,
        item_sku=item,
        unit_price_paise=unit_price,
        tax_rate=TAX_RATE,
        total_paise=total,
        availability=availability,
        delivery_days=delivery_days,
        valid_until=valid_until,
        currency="INR",
    )


@app.post("/compare")
async def compare(request: Request):
    sim = request.headers.get("x-simulate") or "none"
    if sim == "unavailable":
        return JSONResponse(status_code=503, content={"detail": "supplier service unavailable"})
    if sim == "malformed":
        return JSONResponse(status_code=200, content={"not_a_compare": True})
    try:
        data = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"detail": "invalid JSON payload"})
    items = data.get("items", []) if isinstance(data, dict) else []
    quotes = []
    for it in items:
        vendor_ref = str(it.get("vendor_id", "unknown"))
        item_sku = str(it.get("item_description", "unknown"))
        qty = int(it.get("qty", 1))
        seed = _seed(vendor_ref, item_sku, qty)
        rng = random.Random(seed)
        base = VENDOR_CATALOG.get(vendor_ref, {"base_price_paise": DEFAULT_BASE_PRICE_PAISE})["base_price_paise"]
        unit_price = int(base * rng.uniform(0.80, 1.20))
        availability = AVAILABILITY_POOL[seed % len(AVAILABILITY_POOL)]
        delivery_days = rng.randint(3, 21)
        total = unit_price * qty + int(unit_price * qty * TAX_RATE)
        quotes.append({
            "vendor_id": vendor_ref,
            "item_sku": item_sku,
            "unit_price_paise": unit_price,
            "total_paise": total,
            "availability": availability,
            "delivery_days": delivery_days,
            "currency": "INR",
        })
    successful = [q for q in quotes if q["availability"] != "out_of_stock"]
    best_price = min(successful, key=lambda q: q["total_paise"], default=None)
    fastest = min(successful, key=lambda q: q["delivery_days"], default=None)
    return {
        "items": items,
        "quotes": quotes,
        "best_price_vendor_id": best_price["vendor_id"] if best_price else None,
        "cheapest_delivery_vendor_id": fastest["vendor_id"] if fastest else None,
    }


if __name__ == "__main__":
    import os
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("MOCK_SUPPLIER_PORT", "8102")))
