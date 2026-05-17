from datetime import date, datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class DeliveryChannel(str, Enum):
    email = "email"
    whatsapp = "whatsapp"
    none = "none"


class CustomerCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    whatsapp: str | None = None


class CustomerRead(BaseModel):
    id: int
    name: str
    email: EmailStr
    whatsapp: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChargeCreate(BaseModel):
    customer_id: int
    provider: str = Field(description="asaas | mercadopago | stripe")
    kind: str = Field(description="boleto | pix | payment_link")
    amount: Decimal = Field(gt=0)
    due_date: date
    delivery_channel: DeliveryChannel = DeliveryChannel.email


class ChargeRead(BaseModel):
    id: int
    customer_id: int
    provider: str
    kind: str
    amount: Decimal
    currency: str
    due_date: date
    status: str
    external_id: str
    payment_url: str | None
    pix_code: str | None
    barcode: str | None
    sent_at: datetime | None
    paid_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SendChargeRequest(BaseModel):
    delivery_channel: DeliveryChannel = DeliveryChannel.email


class PaymentWebhook(BaseModel):
    external_id: str
    status: str
    paid_at: datetime | None = None


class PaymentEventRead(BaseModel):
    id: int
    charge_id: int
    event_type: str
    description: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DashboardSummary(BaseModel):
    month: str
    monthly_revenue: Decimal
    overdue_count: int
    active_customers: int
    open_charges: int


class DelinquentCustomerSummary(BaseModel):
    customer_id: int
    name: str
    email: EmailStr
    overdue_charges: int
    overdue_amount: Decimal
