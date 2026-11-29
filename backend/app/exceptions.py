"""Application-level exceptions mapped to consistent error envelopes."""
from typing import Any


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


class NotFoundError(AppError):
    def __init__(self, entity: str = "resource", ident: Any = None):
        super().__init__(404, "not_found", f"{entity} not found" + (f": {ident}" if ident is not None else ""))


class ValidationError(AppError):
    def __init__(self, message: str, details: Any = None):
        super().__init__(422, "validation_error", message, details)


class ConflictError(AppError):
    def __init__(self, message: str, details: Any = None):
        super().__init__(409, "conflict", message, details)


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission to perform this action", code: str = "forbidden"):
        super().__init__(403, code, message)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required"):
        super().__init__(401, "unauthorized", message)


class BudgetExceededError(ConflictError):
    def __init__(self, available: int, requested: int):
        super().__init__(
            f"Insufficient budget: only {available/100:.2f} INR available, requested {requested/100:.2f} INR",
            {"available_paise": available, "requested_paise": requested},
        )
        self.code = "budget_exceeded"


class WorkflowTransitionError(ConflictError):
    def __init__(self, message: str, details: Any = None):
        super().__init__(message, details)
        self.code = "invalid_transition"


class SelfApprovalError(ForbiddenError):
    def __init__(self):
        super().__init__("You cannot approve your own request", code="self_approval")


class SupplierError(AppError):
    def __init__(self, message: str, status_code: int = 502, details: Any = None):
        super().__init__(status_code, "supplier_error", message, details)


class RateLimitError(AppError):
    def __init__(self, message: str = "Too many attempts — please slow down and try again later"):
        super().__init__(429, "rate_limited", message)
