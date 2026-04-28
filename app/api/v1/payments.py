from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import ApiKeyGuard, DbSession
from app.schemas.payment import CreatePaymentRequest, CreatePaymentResponse, PaymentDetailResponse
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["payments"])


@router.post("", status_code=202, response_model=CreatePaymentResponse)
async def create_payment(
    body: CreatePaymentRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    session: AsyncSession = DbSession,
    _: None = ApiKeyGuard,
) -> CreatePaymentResponse:
    """Создание платежа."""
    service = PaymentService(session)

    existing = await service.get_by_idempotency_key(idempotency_key)
    if existing:
        return CreatePaymentResponse(
            payment_id=existing.id,
            status=existing.status.value,
            created_at=existing.created_at,
        )

    payment = await service.create_payment(
        amount=body.amount,
        currency=body.currency,
        description=body.description,
        metadata=body.metadata,
        webhook_url=str(body.webhook_url) if body.webhook_url else None,
        idempotency_key=idempotency_key,
    )
    return CreatePaymentResponse(
        payment_id=payment.id,
        status=payment.status.value,
        created_at=payment.created_at,
    )


@router.get("/{payment_id}", response_model=PaymentDetailResponse)
async def get_payment(
    payment_id: UUID,
    session: AsyncSession = DbSession,
    _: None = ApiKeyGuard,
) -> PaymentDetailResponse:
    """Получение платежа."""
    service = PaymentService(session)
    payment = await service.get_payment(payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    return PaymentDetailResponse(
        id=payment.id,
        amount=payment.amount,
        currency=payment.currency.value,
        description=payment.description,
        metadata=payment.metadata,
        status=payment.status.value,
        idempotency_key=payment.idempotency_key,
        webhook_url=payment.webhook_url,
        created_at=payment.created_at,
        processed_at=payment.processed_at,
    )
