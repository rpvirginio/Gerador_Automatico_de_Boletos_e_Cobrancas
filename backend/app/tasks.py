from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from app.celery_app import celery_app
from app.core.db import Base, SessionLocal, engine
from app.integrations.providers import get_provider
from app.models import Charge, ChargeStatus, Customer, PaymentEvent
from app.notifications import send_notification


def _create_event(db, charge_id: int, event_type: str, description: str) -> None:
    db.add(PaymentEvent(charge_id=charge_id, event_type=event_type, description=description))


@celery_app.task
def send_due_soon_reminders(days_before: int = 3) -> int:
    Base.metadata.create_all(bind=engine)
    target_date = date.today() + timedelta(days=days_before)
    db = SessionLocal()
    try:
        stmt = (
            select(Charge, Customer)
            .join(Customer, Customer.id == Charge.customer_id)
            .where(Charge.status.in_([ChargeStatus.pending.value, ChargeStatus.sent.value]))
            .where(Charge.due_date == target_date)
        )
        rows = db.execute(stmt).all()

        for charge, customer in rows:
            recipient = customer.whatsapp or customer.email
            channel = "whatsapp" if customer.whatsapp else "email"
            send_notification(
                channel=channel,
                recipient=recipient,
                subject="Lembrete de vencimento",
                body=f"Sua cobranca vence em {charge.due_date} no valor de R$ {charge.amount}.",
            )
            charge.last_reminder_at = datetime.now(timezone.utc)
            _create_event(db, charge.id, "due_soon_reminder", "Lembrete enviado antes do vencimento.")

        db.commit()
        return len(rows)
    finally:
        db.close()


@celery_app.task
def send_overdue_notices() -> int:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        stmt = (
            select(Charge, Customer)
            .join(Customer, Customer.id == Charge.customer_id)
            .where(Charge.status.in_([ChargeStatus.pending.value, ChargeStatus.sent.value]))
            .where(Charge.due_date < date.today())
        )
        rows = db.execute(stmt).all()
        for charge, customer in rows:
            charge.status = ChargeStatus.overdue.value
            recipient = customer.whatsapp or customer.email
            channel = "whatsapp" if customer.whatsapp else "email"
            send_notification(
                channel=channel,
                recipient=recipient,
                subject="Cobranca em atraso",
                body=f"A cobranca {charge.external_id} esta em atraso desde {charge.due_date}.",
            )
            _create_event(db, charge.id, "overdue_notice", "Aviso de atraso enviado automaticamente.")

        db.commit()
        return len(rows)
    finally:
        db.close()


@celery_app.task
def monitor_payments() -> int:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        stmt = select(Charge).where(
            Charge.status.in_(
                [ChargeStatus.pending.value, ChargeStatus.sent.value, ChargeStatus.overdue.value]
            )
        )
        charges = db.execute(stmt).scalars().all()
        updated = 0
        for charge in charges:
            provider = get_provider(charge.provider)
            status_payload = provider.get_charge_status(charge.external_id)
            if status_payload.status == ChargeStatus.paid.value and charge.status != ChargeStatus.paid.value:
                charge.status = ChargeStatus.paid.value
                charge.paid_at = status_payload.paid_at or datetime.now(timezone.utc)
                _create_event(db, charge.id, "paid_sync", "Pagamento confirmado por sincronizacao.")
                updated += 1

        db.commit()
        return updated
    finally:
        db.close()
