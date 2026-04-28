from pydantic import BaseModel


class PaymentCreatedEvent(BaseModel):
    payment_id: str
    amount: str
    currency: str
    description: str | None
    webhook_url: str | None
