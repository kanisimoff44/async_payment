import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Enum as SAEnum, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.db.base import Base
from app.domain.payment import Currency, Payment, PaymentStatus


class PaymentORM(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        SAEnum("RUB", "USD", "EUR", name="currency_enum"), nullable=False
    )
    description: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)
    status: Mapped[str] = mapped_column(
        SAEnum("pending", "succeeded", "failed", name="payment_status_enum"),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    webhook_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    def to_domain(self) -> Payment:
        return Payment(
            id=self.id,
            amount=self.amount,
            currency=Currency(self.currency),
            description=self.description,
            metadata=self.metadata_,
            status=PaymentStatus(self.status),
            idempotency_key=self.idempotency_key,
            webhook_url=self.webhook_url,
            created_at=self.created_at,
            processed_at=self.processed_at,
        )
