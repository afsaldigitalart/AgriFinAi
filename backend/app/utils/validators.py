"""Server-side validation and parsing helpers."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Optional


class ValidationError(ValueError):
    """Raised when incoming request data fails validation."""

    def __init__(self, message: str, field: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.field = field


def clean_str(value: Any, field: str, required: bool = False, max_len: int = 255) -> Optional[str]:
    if value is None:
        if required:
            raise ValidationError(f"{field} is required", field)
        return None
    text = str(value).strip()
    if not text:
        if required:
            raise ValidationError(f"{field} is required", field)
        return None
    if len(text) > max_len:
        raise ValidationError(f"{field} exceeds maximum length of {max_len}", field)
    return text


def parse_decimal(
    value: Any,
    field: str,
    required: bool = True,
    positive: bool = False,
    non_negative: bool = False,
) -> Optional[Decimal]:
    if value is None or str(value).strip() == "":
        if required:
            raise ValidationError(f"{field} is required", field)
        return None
    try:
        num = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValidationError(f"{field} must be a valid number", field)
    if num.is_nan() or num.is_infinite():
        raise ValidationError(f"{field} must be a finite number", field)
    if positive and num <= 0:
        raise ValidationError(f"{field} must be greater than zero", field)
    if non_negative and num < 0:
        raise ValidationError(f"{field} cannot be negative", field)
    return num


def parse_coord(value: Any, field: str, is_lat: bool) -> Optional[Decimal]:
    num = parse_decimal(value, field, required=False)
    if num is None:
        return None
    limit = Decimal("90") if is_lat else Decimal("180")
    if num < -limit or num > limit:
        raise ValidationError(f"{field} out of valid range", field)
    return num.quantize(Decimal("0.000001"))


def parse_date(value: Any, field: str, required: bool = False) -> Optional[date]:
    if value is None or str(value).strip() == "":
        if required:
            raise ValidationError(f"{field} is required", field)
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        raise ValidationError(f"{field} must be in YYYY-MM-DD format", field)


def parse_pagination(args, default_per_page: int = 12, max_per_page: int = 50) -> tuple[int, int]:
    try:
        page = max(1, int(args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = int(args.get("per_page", default_per_page))
        per_page = max(1, min(per_page, max_per_page))
    except (TypeError, ValueError):
        per_page = default_per_page
    return page, per_page
