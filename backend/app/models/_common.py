from datetime import datetime, timezone


def utcnow() -> datetime:
    """Naive UTC timestamp (MySQL DATETIME has no timezone)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Status vocabularies shared by models, services and validation.
ROLES = ("farmer", "buyer", "admin")
PRODUCT_STATUSES = ("available", "sold_out", "inactive", "removed")
QUALITY_GRADES = ("A", "B", "C")
ENQUIRY_STATUSES = ("pending", "accepted", "rejected", "cancelled")
ORDER_STATUSES = (
    "pending", "accepted", "rejected", "processing",
    "ready_for_pickup", "completed", "cancelled",
)
TRANSPORT_REQUEST_STATUSES = ("open", "grouped", "cancelled", "completed")
TRANSPORT_GROUP_STATUSES = ("open", "confirmed", "closed", "cancelled")
PARTICIPATION_STATUSES = ("joined", "confirmed", "left")


def check_in(column: str, values) -> str:
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"
