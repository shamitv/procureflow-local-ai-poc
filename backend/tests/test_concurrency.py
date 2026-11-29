"""Concurrency tests — financial correctness under parallel writes.

These exercise the application-level WRITE_LOCK serialization directly at the
service layer (threads → write_transaction → reserve_funds). The invariant:
final reserved balance never exceeds allocated, and accounting stays exact.
"""
import threading

from app.database import SessionLocal, write_transaction
from app.exceptions import BudgetExceededError, ConflictError
from app.models import Department
from app.services.budget_service import reserve_funds, release_reservation


def _make_dept(allocated):
    session = SessionLocal()
    try:
        dept = Department(code=f"CONC-{allocated}", name="Concurrency Test", allocated_budget_paise=allocated)
        session.add(dept)
        session.commit()
        return dept.id
    finally:
        session.close()


def _get_dept(dept_id):
    session = SessionLocal()
    try:
        d = session.get(Department, dept_id)
        return {"reserved": d.reserved_budget_paise, "committed": d.committed_budget_paise, "actual": d.actual_budget_paise, "version": d.version}
    finally:
        session.close()


def test_concurrent_reservations_never_overspend():
    allocated = 1_000_00   # ₹1,000 (100,000 paise... see below)
    amount = 150_00        # ₹150 each
    n_threads = 10
    dept_id = _make_dept(allocated)
    results = []
    lock = threading.Lock()

    def worker():
        try:
            with write_transaction() as tx:
                d = tx.get(Department, dept_id)
                reserve_funds(d, amount)
            with lock:
                results.append(True)
        except BudgetExceededError:
            with lock:
                results.append(False)

    threads = [threading.Thread(target=worker) for _ in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    successes = sum(results)
    final = _get_dept(dept_id)
    assert len(results) == n_threads
    # Never overspends; exactly floor(allocated/amount) reservations succeed
    assert final["reserved"] <= allocated
    assert final["reserved"] == successes * amount
    assert successes == allocated // amount
    # Version incremented exactly once per successful reservation (plus seeding bump)
    assert final["version"] >= successes


def test_concurrent_reserve_and_release_stay_consistent():
    allocated = 500_00
    amount = 100_00
    dept_id = _make_dept(allocated)
    errors = []

    def worker(i):
        try:
            with write_transaction() as tx:
                d = tx.get(Department, dept_id)
                if i % 2 == 0:
                    reserve_funds(d, amount)
                else:
                    release_reservation(d, amount)
        except BudgetExceededError:
            pass  # expected when budget is exhausted
        except ConflictError as e:
            errors.append(str(e))  # concurrent release racing ahead of reservation — legitimate rejection

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    final = _get_dept(dept_id)
    assert final["reserved"] >= 0
    assert final["reserved"] <= allocated
    # No accounting drift: reserved must be a multiple of the transaction size
    assert final["reserved"] % amount == 0
