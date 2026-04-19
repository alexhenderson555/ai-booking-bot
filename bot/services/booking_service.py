"""High-level booking operations that combine DB + schedule logic."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Optional

from bot.models.database import (
    BookingStatus,
    BookingConflictError,
    create_booking,
    cancel_booking,
    get_booking,
    get_client_bookings,
    reschedule_booking,
    set_booking_status,
    set_google_event_id,
    upsert_client,
)
from bot.services.schedule_service import get_available_slots, get_available_dates
from bot.services.slot_cache import invalidate as invalidate_slot_cache
from bot.services.gcal_service import create_event as gcal_create_event, delete_event as gcal_delete_event, is_enabled as gcal_enabled
from bot.utils.booking_notes import parse_requested_units
from bot.utils.config_loader import get_config
from bot.utils.telegram_format import escape_markdown_v1
from bot.utils.timezone import _tz

logger = logging.getLogger(__name__)


class SlotUnavailableError(ValueError):
    """Raised when selected slot becomes unavailable before confirmation."""


async def book_appointment(
    telegram_id: int,
    service_id: str,
    master_id: str,
    booking_date: str,
    booking_time: str,
    phone: str | None = None,
    first_name: str | None = None,
    notes: str | None = None,
    custom_price: int | None = None,
    location_id: str = "",
) -> int:
    """Create a booking after final confirmation.

    Returns the booking id.
    """
    cfg = get_config()
    service = cfg.get_service_by_id(service_id)
    if not service:
        raise ValueError(f"Unknown service: {service_id}")

    master = cfg.get_master_by_id(master_id)

    # Re-check slot availability at confirmation time to avoid race conditions.
    target_date = date.fromisoformat(booking_date)
    available_slots = await get_available_slots(
        master_id,
        target_date,
        service.duration_min,
        service_id=service_id,
        requested_units=parse_requested_units(notes),
    )
    if booking_time not in available_slots:
        raise SlotUnavailableError("Selected slot is no longer available")

    await upsert_client(telegram_id, first_name=first_name, phone=phone)

    try:
        booking_id = await create_booking(
            client_telegram_id=telegram_id,
            service_id=service_id,
            master_id=master_id,
            booking_date=booking_date,
            booking_time=booking_time,
            duration_min=service.duration_min,
            price=custom_price if custom_price is not None else service.price,
            notes=notes,
            location_id=location_id,
        )
    except BookingConflictError as exc:
        raise SlotUnavailableError("Selected slot is no longer available") from exc

    invalidate_slot_cache(master_id, booking_date)

    if gcal_enabled():
        try:
            start_dt = datetime.strptime(f"{booking_date} {booking_time}", "%Y-%m-%d %H:%M")
            master_name = master.name if master else master_id
            client_name = first_name or f"Клиент #{telegram_id}"

            loc_addr = cfg.resolve_location_address(location_id or None)
            event_id = await gcal_create_event(
                summary=f"{service.name} – {client_name}",
                description=(
                    f"Услуга: {service.name}\n"
                    f"{cfg.business.staff_label.capitalize()}: {master_name}\n"
                    f"Клиент: {client_name}\n"
                    f"Телефон: {phone or 'не указан'}\n"
                    f"Запись #{booking_id}"
                ),
                start_datetime=start_dt,
                duration_min=service.duration_min,
                location=loc_addr,
            )
            if event_id:
                await set_google_event_id(booking_id, event_id)
                logger.info("Linked booking #%d to Google Calendar event %s", booking_id, event_id)
        except Exception:
            logger.exception("Failed to create Google Calendar event for booking #%d", booking_id)

    return booking_id


async def cancel_client_booking(booking_id: int) -> bool:
    """Cancel a booking by id. Removes the Google Calendar event if linked."""
    booking = await get_booking(booking_id)

    if booking and booking.get("google_calendar_event_id") and gcal_enabled():
        try:
            await gcal_delete_event(booking["google_calendar_event_id"])
        except Exception:
            logger.exception("Failed to delete Google Calendar event for booking #%d", booking_id)

    cancelled = await cancel_booking(booking_id)
    if cancelled and booking:
        invalidate_slot_cache(booking["master_id"], booking["booking_date"])
    return cancelled


async def get_upcoming_bookings(telegram_id: int) -> list[dict]:
    """Return a user's upcoming confirmed bookings."""
    return await get_client_bookings(telegram_id, upcoming_only=True)


async def reschedule_client_booking(
    booking_id: int,
    booking_date: str,
    booking_time: str,
) -> bool:
    """Reschedule an existing confirmed booking."""
    booking = await get_booking(booking_id)
    if not booking or booking["status"] != BookingStatus.CONFIRMED:
        return False

    cfg = get_config()
    service = cfg.get_service_by_id(booking["service_id"])
    if not service:
        return False

    target_date = date.fromisoformat(booking_date)
    available_slots = await get_available_slots(
        booking["master_id"],
        target_date,
        service.duration_min,
        service_id=booking["service_id"],
        requested_units=parse_requested_units(booking.get("notes")),
    )
    if booking_time not in available_slots:
        raise SlotUnavailableError("Selected slot is no longer available")

    try:
        updated = await reschedule_booking(booking_id, booking_date, booking_time)
    except BookingConflictError as exc:
        raise SlotUnavailableError("Selected slot is no longer available") from exc
    if not updated:
        return False

    # Invalidate both the old and new master/date buckets.
    invalidate_slot_cache(booking["master_id"], booking["booking_date"])
    invalidate_slot_cache(booking["master_id"], booking_date)

    if gcal_enabled():
        # Best effort sync: recreate event with the new datetime.
        try:
            old_event_id = booking.get("google_calendar_event_id")
            if old_event_id:
                await gcal_delete_event(old_event_id)

            master = cfg.get_master_by_id(booking["master_id"])
            start_dt = datetime.strptime(f"{booking_date} {booking_time}", "%Y-%m-%d %H:%M")
            loc_addr = cfg.resolve_location_address(booking.get("location_id") or None)
            event_id = await gcal_create_event(
                summary=f"{service.name} – Клиент #{booking['client_telegram_id']}",
                description=(
                    f"Услуга: {service.name}\n"
                    f"{cfg.business.staff_label.capitalize()}: {(master.name if master else booking['master_id'])}\n"
                    f"Клиент ID: {booking['client_telegram_id']}\n"
                    f"Запись #{booking_id}"
                ),
                start_datetime=start_dt,
                duration_min=service.duration_min,
                location=loc_addr,
            )
            if event_id:
                await set_google_event_id(booking_id, event_id)
        except Exception:
            logger.exception("Failed to sync Google Calendar on reschedule for #%d", booking_id)

    return True


async def mark_booking_completed(booking_id: int) -> bool:
    """Mark booking as completed."""
    return await set_booking_status(booking_id, BookingStatus.COMPLETED)


async def mark_booking_no_show(booking_id: int) -> bool:
    """Mark booking as no-show."""
    return await set_booking_status(booking_id, BookingStatus.NO_SHOW)


def format_booking_summary(
    service_name: str,
    master_name: str,
    booking_date: str,
    booking_time: str,
    duration_min: int,
    price: int,
) -> str:
    """Format a human-readable booking summary for Telegram."""
    staff_label = get_config().business.staff_label.capitalize()
    return (
        f"📋 *Ваша запись:*\n\n"
        f"💇 Услуга: {escape_markdown_v1(service_name)}\n"
        f"👩‍🎨 {staff_label}: {escape_markdown_v1(master_name)}\n"
        f"📅 Дата: {escape_markdown_v1(booking_date)}\n"
        f"🕐 Время: {escape_markdown_v1(booking_time)}\n"
        f"⏱ Длительность: {duration_min} мин\n"
        f"💰 Стоимость: {price}₽"
    )
