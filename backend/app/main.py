from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import Base, engine, get_db
from app.integrations.providers import ChargePayload, get_provider
from app.models import Charge, ChargeStatus, Customer, PaymentEvent
from app.notifications import send_notification
from app.schemas import (
    ChargeCreate,
    ChargeRead,
    CustomerCreate,
    CustomerRead,
    DelinquentCustomerSummary,
    DashboardSummary,
    DeliveryChannel,
    PaymentEventRead,
    PaymentWebhook,
    SendChargeRequest,
)


app = FastAPI(title=settings.api_title)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


def _create_event(db: Session, charge_id: int, event_type: str, description: str) -> None:
    db.add(PaymentEvent(charge_id=charge_id, event_type=event_type, description=description))


def _send_charge(charge: Charge, customer: Customer, channel: DeliveryChannel) -> None:
    if channel == DeliveryChannel.none:
        return

    recipient = customer.email if channel == DeliveryChannel.email else (customer.whatsapp or customer.email)
    send_notification(
        channel=channel.value,
        recipient=recipient,
        subject="Nova cobranca disponivel",
        body=(
            f"Cobranca {charge.external_id} no valor de R$ {charge.amount} "
            f"com vencimento em {charge.due_date}. Link: {charge.payment_url}"
        ),
    )


@app.get("/health")
def healthcheck() -> dict:
    return {"status": "ok", "service": "billing-api"}


@app.post("/customers", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)):
    exists = db.scalar(select(Customer).where(Customer.email == payload.email))
    if exists:
        raise HTTPException(status_code=409, detail="Cliente com este e-mail ja existe.")

    customer = Customer(name=payload.name, email=payload.email, whatsapp=payload.whatsapp)
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


@app.get("/customers", response_model=list[CustomerRead])
def list_customers(db: Session = Depends(get_db)):
    return db.execute(select(Customer).order_by(Customer.created_at.desc())).scalars().all()


@app.get("/customers/{customer_id}/history", response_model=list[ChargeRead])
def customer_payment_history(customer_id: int, db: Session = Depends(get_db)):
    customer = db.get(Customer, customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Cliente nao encontrado.")

    stmt = (
        select(Charge)
        .where(Charge.customer_id == customer_id)
        .where(Charge.status == ChargeStatus.paid.value)
        .order_by(Charge.paid_at.desc())
    )
    return db.execute(stmt).scalars().all()


@app.post("/charges", response_model=ChargeRead, status_code=status.HTTP_201_CREATED)
def create_charge(payload: ChargeCreate, db: Session = Depends(get_db)):
    customer = db.get(Customer, payload.customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Cliente nao encontrado.")

    try:
        provider = get_provider(payload.provider)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if payload.kind not in {"boleto", "pix", "payment_link"}:
        raise HTTPException(status_code=400, detail="Tipo de cobranca invalido.")

    provider_payload = ChargePayload(
        amount=payload.amount,
        due_date=payload.due_date,
        kind=payload.kind,
        customer_name=customer.name,
        customer_email=customer.email,
    )
    provider_charge = provider.create_charge(provider_payload)

    charge = Charge(
        customer_id=payload.customer_id,
        provider=payload.provider.lower(),
        kind=payload.kind,
        amount=payload.amount,
        currency=settings.default_currency,
        due_date=payload.due_date,
        status=ChargeStatus.pending.value,
        external_id=provider_charge.external_id,
        payment_url=provider_charge.payment_url,
        pix_code=provider_charge.pix_code,
        barcode=provider_charge.barcode,
    )
    db.add(charge)
    db.flush()
    _create_event(db, charge.id, "charge_created", "Cobranca criada automaticamente.")

    if payload.delivery_channel != DeliveryChannel.none:
        _send_charge(charge, customer, payload.delivery_channel)
        charge.status = ChargeStatus.sent.value
        charge.sent_at = datetime.now(timezone.utc)
        _create_event(db, charge.id, "charge_sent", f"Cobranca enviada via {payload.delivery_channel.value}.")

    db.commit()
    db.refresh(charge)
    return charge


@app.get("/charges", response_model=list[ChargeRead])
def list_charges(
    status_filter: str | None = Query(default=None, alias="status"),
    customer_id: int | None = None,
    db: Session = Depends(get_db),
):
    stmt = select(Charge).order_by(Charge.created_at.desc())
    if status_filter:
        stmt = stmt.where(Charge.status == status_filter)
    if customer_id:
        stmt = stmt.where(Charge.customer_id == customer_id)
    return db.execute(stmt).scalars().all()


@app.post("/charges/{charge_id}/send", response_model=ChargeRead)
def send_charge(charge_id: int, payload: SendChargeRequest, db: Session = Depends(get_db)):
    charge = db.get(Charge, charge_id)
    if not charge:
        raise HTTPException(status_code=404, detail="Cobranca nao encontrada.")

    customer = db.get(Customer, charge.customer_id)
    if not customer:
        raise HTTPException(status_code=404, detail="Cliente nao encontrado.")

    _send_charge(charge, customer, payload.delivery_channel)
    if payload.delivery_channel != DeliveryChannel.none:
        charge.status = ChargeStatus.sent.value
        charge.sent_at = datetime.now(timezone.utc)
        _create_event(db, charge.id, "charge_sent", f"Cobranca enviada via {payload.delivery_channel.value}.")
    else:
        _create_event(db, charge.id, "manual_send_skipped", "Envio manual solicitado sem canal de envio.")
    db.commit()
    db.refresh(charge)
    return charge


@app.post("/webhooks/payment")
def payment_webhook(payload: PaymentWebhook, db: Session = Depends(get_db)):
    charge = db.scalar(select(Charge).where(Charge.external_id == payload.external_id))
    if not charge:
        raise HTTPException(status_code=404, detail="Cobranca nao encontrada para external_id informado.")

    valid_status = {item.value for item in ChargeStatus}
    if payload.status not in valid_status:
        raise HTTPException(status_code=400, detail="Status invalido para webhook.")

    charge.status = payload.status
    if payload.status == ChargeStatus.paid.value:
        charge.paid_at = payload.paid_at or datetime.now(timezone.utc)
        _create_event(db, charge.id, "charge_paid", "Pagamento confirmado via webhook.")
    else:
        _create_event(db, charge.id, "status_update", f"Status atualizado para {payload.status}.")

    db.commit()
    return {"updated": True}


@app.get("/charges/{charge_id}/events", response_model=list[PaymentEventRead])
def list_charge_events(charge_id: int, db: Session = Depends(get_db)):
    charge = db.get(Charge, charge_id)
    if not charge:
        raise HTTPException(status_code=404, detail="Cobranca nao encontrada.")
    stmt = select(PaymentEvent).where(PaymentEvent.charge_id == charge_id).order_by(PaymentEvent.created_at.desc())
    return db.execute(stmt).scalars().all()


@app.get("/dashboard/summary", response_model=DashboardSummary)
def dashboard_summary(month: str | None = Query(default=None, description="Formato YYYY-MM"), db: Session = Depends(get_db)):
    try:
        if month:
            month_start = datetime.strptime(month, "%Y-%m").date().replace(day=1)
        else:
            month_start = date.today().replace(day=1)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Mes invalido. Use YYYY-MM.") from exc

    if month_start.month == 12:
        month_end = month_start.replace(year=month_start.year + 1, month=1)
    else:
        month_end = month_start.replace(month=month_start.month + 1)
    month_start_dt = datetime.combine(month_start, datetime.min.time())
    month_end_dt = datetime.combine(month_end, datetime.min.time())

    paid_revenue = db.scalar(
        select(func.coalesce(func.sum(Charge.amount), 0))
        .where(Charge.status == ChargeStatus.paid.value)
        .where(Charge.paid_at >= month_start_dt)
        .where(Charge.paid_at < month_end_dt)
    )

    overdue_count = db.scalar(select(func.count(Charge.id)).where(Charge.status == ChargeStatus.overdue.value))
    open_charges = db.scalar(
        select(func.count(Charge.id)).where(
            Charge.status.in_([ChargeStatus.pending.value, ChargeStatus.sent.value, ChargeStatus.overdue.value])
        )
    )
    active_customers = db.scalar(
        select(func.count(distinct(Charge.customer_id)))
        .where(Charge.created_at >= month_start_dt)
        .where(Charge.created_at < month_end_dt)
    )

    return DashboardSummary(
        month=month_start.strftime("%Y-%m"),
        monthly_revenue=paid_revenue or Decimal("0"),
        overdue_count=overdue_count or 0,
        active_customers=active_customers or 0,
        open_charges=open_charges or 0,
    )


@app.get("/dashboard/delinquent-customers", response_model=list[DelinquentCustomerSummary])
def delinquent_customers(db: Session = Depends(get_db)):
    stmt = (
        select(
            Customer.id.label("customer_id"),
            Customer.name,
            Customer.email,
            func.count(Charge.id).label("overdue_charges"),
            func.coalesce(func.sum(Charge.amount), 0).label("overdue_amount"),
        )
        .join(Charge, Charge.customer_id == Customer.id)
        .where(Charge.status == ChargeStatus.overdue.value)
        .group_by(Customer.id, Customer.name, Customer.email)
        .order_by(func.sum(Charge.amount).desc())
    )
    rows = db.execute(stmt).all()
    return [
        DelinquentCustomerSummary(
            customer_id=row.customer_id,
            name=row.name,
            email=row.email,
            overdue_charges=row.overdue_charges,
            overdue_amount=row.overdue_amount,
        )
        for row in rows
    ]
