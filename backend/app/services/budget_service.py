"""Budget arithmetic — the financial core of ProcureFlow.

All functions must be called inside a write_transaction() block so that
budget mutations are atomic with the business change they describe.
Amounts are integer paise. Available balance = allocated - reserved - committed - actual.
"""
from ..exceptions import BudgetExceededError, ConflictError, ValidationError
from ..models import Department


def available_balance(department: Department) -> int:
    return department.available_budget_paise


def reserve_funds(department: Department, amount_paise: int) -> None:
    if amount_paise <= 0:
        raise ValidationError("reservation amount must be positive")
    available = department.available_budget_paise
    if available < amount_paise:
        raise BudgetExceededError(available=available, requested=amount_paise)
    department.reserved_budget_paise += amount_paise
    department.version += 1


def release_reservation(department: Department, amount_paise: int) -> None:
    if amount_paise <= 0:
        raise ValidationError("release amount must be positive")
    if department.reserved_budget_paise < amount_paise:
        raise ConflictError("cannot release more than reserved")
    department.reserved_budget_paise -= amount_paise
    department.version += 1


def commit_reservation(department: Department, amount_paise: int) -> None:
    """Convert reserved funds into committed expenditure (PO creation)."""
    if amount_paise <= 0:
        raise ValidationError("commit amount must be positive")
    if department.reserved_budget_paise < amount_paise:
        raise ConflictError("cannot commit more than reserved")
    department.reserved_budget_paise -= amount_paise
    department.committed_budget_paise += amount_paise
    department.version += 1


def actualize_commitment(department: Department, amount_paise: int) -> None:
    """Convert committed expenditure into actual expenditure (PO fulfillment)."""
    if amount_paise <= 0:
        raise ValidationError("actualization amount must be positive")
    if department.committed_budget_paise < amount_paise:
        raise ConflictError("cannot actualize more than committed")
    department.committed_budget_paise -= amount_paise
    department.actual_budget_paise += amount_paise
    department.version += 1


def utilization_pct(department: Department) -> float:
    if department.allocated_budget_paise <= 0:
        return 0.0
    used = department.reserved_budget_paise + department.committed_budget_paise + department.actual_budget_paise
    return round(100.0 * used / department.allocated_budget_paise, 2)
