"""Delivery rate resolution service preserving historical rate immutability."""

from datetime import date
from decimal import Decimal
from typing import Optional

from flask import current_app

from app.extensions import db
from app.models import DeliveryRate
from app.utils.money import to_decimal


def get_applicable_rate(partner_id: Optional[int], as_of_date: date) -> Decimal:
    """Resolve the active rate for a partner on a specific date.

    Precedence:
    1. Latest partner-specific rate with effective_from <= as_of_date
    2. Latest global default rate (partner_id IS NULL) with effective_from <= as_of_date
    3. Configured DEFAULT_DELIVERY_RATE fallback from .env
    """
    if partner_id is not None:
        partner_rate = (
            db.session.query(DeliveryRate)
            .filter(
                DeliveryRate.partner_id == partner_id,
                DeliveryRate.effective_from <= as_of_date,
            )
            .order_by(DeliveryRate.effective_from.desc(), DeliveryRate.id.desc())
            .first()
        )
        if partner_rate is not None:
            return to_decimal(partner_rate.rate_amount)

    default_rate = (
        db.session.query(DeliveryRate)
        .filter(
            DeliveryRate.partner_id.is_(None),
            DeliveryRate.effective_from <= as_of_date,
        )
        .order_by(DeliveryRate.effective_from.desc(), DeliveryRate.id.desc())
        .first()
    )
    if default_rate is not None:
        return to_decimal(default_rate.rate_amount)

    return to_decimal(current_app.config.get("DEFAULT_DELIVERY_RATE", "30.00"))
