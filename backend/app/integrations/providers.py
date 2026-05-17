from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import uuid4


@dataclass
class ChargePayload:
    amount: Decimal
    due_date: date
    kind: str
    customer_name: str
    customer_email: str


@dataclass
class ChargeCreationResult:
    external_id: str
    payment_url: str | None
    pix_code: str | None
    barcode: str | None


@dataclass
class ChargeStatusResult:
    status: str
    paid_at: datetime | None = None


class PaymentProvider:
    name = "base"

    def create_charge(self, payload: ChargePayload) -> ChargeCreationResult:
        raise NotImplementedError

    def get_charge_status(self, external_id: str) -> ChargeStatusResult:
        raise NotImplementedError


class MockProvider(PaymentProvider):
    def __init__(self, name: str):
        self.name = name

    def create_charge(self, payload: ChargePayload) -> ChargeCreationResult:
        external_id = f"{self.name}_{uuid4().hex[:12]}"
        payment_url = f"https://pay.mock/{self.name}/{external_id}"
        pix_code = None
        barcode = None

        if payload.kind == "pix":
            pix_code = f"000201{uuid4().hex[:20]}"
        if payload.kind == "boleto":
            barcode = f"23790{uuid4().int % 10**20:020d}"

        return ChargeCreationResult(
            external_id=external_id,
            payment_url=payment_url,
            pix_code=pix_code,
            barcode=barcode,
        )

    def get_charge_status(self, external_id: str) -> ChargeStatusResult:
        # Simulacao: use webhook para marcar como pago.
        return ChargeStatusResult(status="pending")


PROVIDERS: dict[str, PaymentProvider] = {
    "asaas": MockProvider("asaas"),
    "mercadopago": MockProvider("mercadopago"),
    "stripe": MockProvider("stripe"),
}


def get_provider(provider_name: str) -> PaymentProvider:
    provider = PROVIDERS.get(provider_name.lower())
    if not provider:
        raise ValueError(f"Provedor nao suportado: {provider_name}")
    return provider
