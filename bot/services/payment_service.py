"""Онлайн-оплата депозита через YooKassa (опционально, ключи в .env)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from bot.models.database import (
    get_booking,
    mark_booking_payment_refunded,
    set_booking_payment_pending,
)
from bot.settings import settings
from bot.utils.config_loader import get_config

logger = logging.getLogger(__name__)


def yookassa_configured() -> bool:
    return bool(settings.yookassa_shop_id.strip() and settings.yookassa_secret_key.strip())


async def create_yookassa_payment_url(
    booking_id: int,
    amount_rub: int,
    description: str,
) -> tuple[str, str] | None:
    """Создать платёж и вернуть (payment_id, confirmation_url) или None если провайдер не настроен."""
    if not yookassa_configured():
        return None
    if amount_rub < 1:
        return None

    return_url = (settings.yookassa_return_url or "").strip() or "https://yookassa.ru"

    def _sync_create() -> tuple[str, str]:
        from yookassa import Configuration, Payment

        Configuration.account_id = settings.yookassa_shop_id.strip()
        Configuration.secret_key = settings.yookassa_secret_key.strip()

        payment: Any = Payment.create(
            {
                "amount": {"value": f"{amount_rub:.2f}", "currency": "RUB"},
                "confirmation": {"type": "redirect", "return_url": return_url},
                "capture": True,
                "description": description[:128],
                "metadata": {"booking_id": str(booking_id)},
            }
        )
        pid = str(payment.id)
        url = ""
        if payment.confirmation and getattr(payment.confirmation, "confirmation_url", None):
            url = str(payment.confirmation.confirmation_url)
        elif isinstance(payment.confirmation, dict):
            url = str(payment.confirmation.get("confirmation_url") or "")
        if not url:
            raise RuntimeError("YooKassa: empty confirmation_url")
        return pid, url

    try:
        payment_id, url = await asyncio.to_thread(_sync_create)
    except Exception:
        logger.exception("YooKassa Payment.create failed for booking #%s", booking_id)
        return None

    amount_kopeks = int(amount_rub * 100)
    await set_booking_payment_pending(
        booking_id,
        provider="yookassa",
        external_id=payment_id,
        amount_kopeks=amount_kopeks,
    )
    return payment_id, url


async def fetch_yookassa_payment(payment_id: str) -> Any | None:
    if not yookassa_configured():
        return None

    def _sync() -> Any:
        from yookassa import Configuration, Payment

        Configuration.account_id = settings.yookassa_shop_id.strip()
        Configuration.secret_key = settings.yookassa_secret_key.strip()
        return Payment.find_one(payment_id)

    try:
        return await asyncio.to_thread(_sync)
    except Exception:
        logger.exception("YooKassa Payment.find_one(%s)", payment_id)
        return None


async def try_refund_deposit_on_cancel(booking_id: int) -> str | None:
    """Если в конфиге задан процент возврата и депозит был оплачен — создать refund в YooKassa.

    Возвращает короткую строку для показа клиенту или None.
    """
    cfg = get_config()
    pct = int(cfg.business.deposit_refund_percent_on_cancel or 0)
    if pct <= 0 or not yookassa_configured():
        return None

    booking = await get_booking(booking_id)
    if not booking:
        return None
    if str(booking.get("payment_status") or "") != "succeeded":
        return None
    pay_id = (booking.get("payment_external_id") or "").strip()
    if not pay_id:
        return None

    kopeks = int(booking.get("payment_amount_kopeks") or 0)
    if kopeks <= 0:
        return None
    refund_kopeks = int(kopeks * pct / 100)
    if refund_kopeks < 1:
        return None
    refund_rub = refund_kopeks / 100.0

    def _sync_refund() -> Any:
        from yookassa import Configuration, Refund

        Configuration.account_id = settings.yookassa_shop_id.strip()
        Configuration.secret_key = settings.yookassa_secret_key.strip()
        return Refund.create(
            {
                "payment_id": pay_id,
                "amount": {"value": f"{refund_rub:.2f}", "currency": "RUB"},
            }
        )

    try:
        await asyncio.to_thread(_sync_refund)
    except Exception:
        logger.exception("YooKassa Refund.create failed for booking #%s", booking_id)
        return " Депозит: возврат в процессе — администратор свяжется с вами."

    await mark_booking_payment_refunded(booking_id)
    if pct >= 100:
        return " Депозит возвращён на карту (полностью)."
    return f" Возвращено {pct}% депозита на карту."
