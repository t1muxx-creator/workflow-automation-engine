import enum


class ItemStatus(str, enum.Enum):
    RECEIVED = "received"
    PROCESSING = "processing"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    DELIVERING = "delivering"
    REJECTED = "rejected"
    DELIVERED = "delivered"
    FAILED = "failed"

class DeliveryStatus(str, enum.Enum):
    SUCCESS = "success"
    FAILED = "failed"