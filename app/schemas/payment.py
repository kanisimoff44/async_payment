from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl

from app.domain.payment import Currency


class CreatePaymentRequest(BaseModel):
    amount: Decimal = Field(..., gt=0, decimal_places=2)
    currency: Currency
    description: str | None = Field(None, max_length=1024)
    metadata: dict[str, Any] | None = None
    webhook_url: HttpUrl | None = None


class CreatePaymentResponse(BaseModel):
    payment_id: UUID
    status: str
    created_at: datetime


class PaymentDetailResponse(BaseModel):
    id: UUID
    amount: Decimal
    currency: str
    description: str | None
    metadata: dict[str, Any] | None
    status: str
    idempotency_key: str
    webhook_url: str | None
    created_at: datetime
    processed_at: datetime | None
