from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any

from bot.utils.config_loader import get_config

logger = logging.getLogger(__name__)


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_services",
            "description": "Get the full list of salon services with IDs, names, prices, durations, and categories.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_masters_for_service",
            "description": "Get available specialists who can perform a given service.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {"type": "string", "description": "Service ID, e.g. 'lash_extension', 'women_haircut'"},
                },
                "required": ["service_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_available_slots",
            "description": "Check available time slots for a specific master on a specific date. Returns list of free start times.",
            "parameters": {
                "type": "object",
                "properties": {
                    "master_id": {"type": "string", "description": "Master ID, e.g. 'anna', 'elena'"},
                    "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                    "service_id": {"type": "string", "description": "Service ID to check duration for"},
                },
                "required": ["master_id", "date", "service_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_booking",
            "description": (
                "Two-phase booking. Call ONCE with confirmed=false to get a summary — "
                "show it to the user and ask them to confirm. Only after the user replies "
                "affirmatively (e.g. 'да', 'подтверждаю'), call again with EXACTLY the same "
                "parameters plus confirmed=true to actually create the booking."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {"type": "string", "description": "Service ID"},
                    "master_id": {"type": "string", "description": "Master ID"},
                    "date": {"type": "string", "description": "Booking date YYYY-MM-DD"},
                    "time": {"type": "string", "description": "Booking start time HH:MM"},
                    "client_phone": {"type": "string", "description": "Client phone number for confirmation"},
                    "client_name": {"type": "string", "description": "Client display name"},
                    "confirmed": {
                        "type": "boolean",
                        "description": (
                            "Set to true ONLY after the user has explicitly confirmed the "
                            "summary shown to them. Default false — in which case the tool "
                            "returns a preview summary without booking."
                        ),
                    },
                },
                "required": ["service_id", "master_id", "date", "time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_bookings",
            "description": "Get the user's upcoming confirmed bookings.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_booking",
            "description": "Cancel a user's booking by booking ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "booking_id": {"type": "integer", "description": "The booking ID number to cancel"},
                },
                "required": ["booking_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_available_dates",
            "description": "Get dates when a specific master is working in the next N days. Call this BEFORE check_available_slots to know which dates to check.",
            "parameters": {
                "type": "object",
                "properties": {
                    "master_id": {"type": "string", "description": "Master ID, e.g. 'anna', 'room_a'"},
                    "days_ahead": {"type": "integer", "description": "Number of days to look ahead (default 14, max 30)"},
                },
                "required": ["master_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reschedule_booking",
            "description": "Reschedule an existing confirmed booking to a new date and time. Only for the user's own bookings.",
            "parameters": {
                "type": "object",
                "properties": {
                    "booking_id": {"type": "integer", "description": "Booking ID to reschedule"},
                    "new_date": {"type": "string", "description": "New date YYYY-MM-DD"},
                    "new_time": {"type": "string", "description": "New time HH:MM"},
                },
                "required": ["booking_id", "new_date", "new_time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_last_booking",
            "description": "Get the user's last completed or confirmed booking for repeat booking ('как в прошлый раз'). Returns service, master, and details of the most recent visit.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_to_waitlist",
            "description": "Add user to waitlist when no slots are available. They will be notified when a slot opens up.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {"type": "string", "description": "Service ID"},
                    "master_id": {"type": "string", "description": "Master ID"},
                    "preferred_date": {"type": "string", "description": "Preferred date YYYY-MM-DD (optional, null for any date)"},
                },
                "required": ["service_id", "master_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_waitlist",
            "description": "Get user's current waitlist entries.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]


async def _execute_tool_call(name: str, args: dict[str, Any], telegram_id: int) -> str:
    """Execute a tool call and return the result as a JSON string."""
    cfg = get_config()

    try:
        if name == "get_services":
            services = [
                {"id": s.id, "name": s.name, "price": s.price,
                 "duration_min": s.duration_min, "category": s.category}
                for s in cfg.services
            ]
            return json.dumps(services, ensure_ascii=False)

        elif name == "get_masters_for_service":
            service_id = args["service_id"]
            masters = cfg.get_masters_for_service(service_id)
            if not masters:
                return json.dumps({"error": f"No specialists found for service '{service_id}'. Check service_id."}, ensure_ascii=False)
            result = [{"id": m.id, "name": m.name, "specializations": m.specializations} for m in masters]
            return json.dumps(result, ensure_ascii=False)

        elif name == "check_available_slots":
            from bot.services.schedule_service import get_available_slots
            master_id = args["master_id"]
            date_str = args["date"]
            service_id = args["service_id"]
            service = cfg.get_service_by_id(service_id)
            if not service:
                return json.dumps({"error": f"Unknown service_id '{service_id}'"}, ensure_ascii=False)
            target_date = date.fromisoformat(date_str)
            slots = await get_available_slots(master_id, target_date, service.duration_min)
            if not slots:
                return json.dumps({"available_slots": [], "message": "No free slots on this date."}, ensure_ascii=False)
            return json.dumps({"available_slots": slots}, ensure_ascii=False)

        elif name == "create_booking":
            from bot.services.booking_service import book_appointment
            from bot.services.schedule_service import get_available_slots

            service = cfg.get_service_by_id(args["service_id"])
            if not service:
                return json.dumps(
                    {"error": f"Unknown service_id '{args['service_id']}'"},
                    ensure_ascii=False,
                )
            master = cfg.get_master_by_id(args["master_id"])
            if not master:
                return json.dumps(
                    {"error": f"Unknown master_id '{args['master_id']}'"},
                    ensure_ascii=False,
                )

            confirmed = bool(args.get("confirmed", False))
            if not confirmed:
                # Two-phase commit: verify slot is still free and return a
                # preview summary for the LLM to show to the user. No booking
                # happens on this call.
                try:
                    target_date = date.fromisoformat(args["date"])
                except ValueError:
                    return json.dumps(
                        {"error": f"Invalid date '{args['date']}', expected YYYY-MM-DD"},
                        ensure_ascii=False,
                    )
                free_slots = await get_available_slots(
                    args["master_id"], target_date, service.duration_min
                )
                if args["time"] not in free_slots:
                    return json.dumps(
                        {
                            "status": "slot_unavailable",
                            "message": (
                                "Выбранное время уже занято. Покажи клиенту ближайшие "
                                "свободные слоты и предложи выбрать другое."
                            ),
                            "available_slots": free_slots[:6],
                        },
                        ensure_ascii=False,
                    )
                return json.dumps(
                    {
                        "status": "confirmation_required",
                        "summary": {
                            "service": service.name,
                            "master": master.name,
                            "date": args["date"],
                            "time": args["time"],
                            "duration_min": service.duration_min,
                            "price": service.price,
                        },
                        "next_step": (
                            "Покажи клиенту сводку и спроси подтверждение. Только после "
                            "явного «да/подтверждаю» вызови create_booking ещё раз с теми "
                            "же параметрами и confirmed=true."
                        ),
                    },
                    ensure_ascii=False,
                )

            booking_id = await book_appointment(
                telegram_id=telegram_id,
                service_id=args["service_id"],
                master_id=args["master_id"],
                booking_date=args["date"],
                booking_time=args["time"],
                phone=args.get("client_phone"),
                first_name=args.get("client_name"),
            )
            return json.dumps({
                "success": True,
                "booking_id": booking_id,
                "service": service.name,
                "master": master.name,
                "date": args["date"],
                "time": args["time"],
                "duration_min": service.duration_min,
                "price": service.price,
            }, ensure_ascii=False)

        elif name == "get_my_bookings":
            from bot.services.booking_service import get_upcoming_bookings
            bookings = await get_upcoming_bookings(telegram_id)
            if not bookings:
                return json.dumps({"bookings": [], "message": "No upcoming bookings."}, ensure_ascii=False)
            result = []
            for b in bookings:
                service = cfg.get_service_by_id(b["service_id"])
                master = cfg.get_master_by_id(b["master_id"])
                result.append({
                    "id": b["id"],
                    "service": service.name if service else b["service_id"],
                    "master": master.name if master else b["master_id"],
                    "date": b["booking_date"],
                    "time": b["booking_time"],
                    "price": b["price"],
                })
            return json.dumps({"bookings": result}, ensure_ascii=False)

        elif name == "cancel_booking":
            from bot.models.database import get_booking
            from bot.services.booking_service import cancel_client_booking
            booking = await get_booking(args["booking_id"])
            if not booking:
                return json.dumps({"error": "Booking not found"}, ensure_ascii=False)
            if booking["client_telegram_id"] != telegram_id:
                return json.dumps({"error": "This booking does not belong to you"}, ensure_ascii=False)
            success = await cancel_client_booking(args["booking_id"])
            return json.dumps({"success": success, "booking_id": args["booking_id"]}, ensure_ascii=False)

        elif name == "get_available_dates":
            from bot.services.schedule_service import get_available_dates
            master_id = args["master_id"]
            days = min(args.get("days_ahead", 14), 30)
            dates = get_available_dates(master_id, days_ahead=days)
            if not dates:
                master = cfg.get_master_by_id(master_id)
                m_name = master.name if master else master_id
                return json.dumps(
                    {"dates": [], "message": f"No working days for {m_name} in the next {days} days."},
                    ensure_ascii=False,
                )
            return json.dumps({"dates": [d.isoformat() for d in dates]}, ensure_ascii=False)

        elif name == "reschedule_booking":
            from bot.models.database import get_booking
            from bot.services.booking_service import reschedule_client_booking, SlotUnavailableError
            booking = await get_booking(args["booking_id"])
            if not booking:
                return json.dumps({"error": "Booking not found"}, ensure_ascii=False)
            if booking["client_telegram_id"] != telegram_id:
                return json.dumps({"error": "This booking does not belong to you"}, ensure_ascii=False)
            try:
                updated = await reschedule_client_booking(
                    args["booking_id"], args["new_date"], args["new_time"]
                )
            except SlotUnavailableError:
                return json.dumps({"error": "Selected slot is no longer available"}, ensure_ascii=False)
            if not updated:
                return json.dumps({"error": "Could not reschedule — booking may not be active"}, ensure_ascii=False)
            return json.dumps({
                "success": True,
                "booking_id": args["booking_id"],
                "new_date": args["new_date"],
                "new_time": args["new_time"],
            }, ensure_ascii=False)

        elif name == "get_last_booking":
            from bot.models.database import get_last_completed_booking
            booking = await get_last_completed_booking(telegram_id)
            if not booking:
                return json.dumps({
                    "last_booking": None,
                    "message": "No previous bookings found. This is your first visit!"
                }, ensure_ascii=False)
            service = cfg.get_service_by_id(booking["service_id"])
            master = cfg.get_master_by_id(booking["master_id"])
            return json.dumps({
                "last_booking": {
                    "service_id": booking["service_id"],
                    "service_name": service.name if service else booking["service_id"],
                    "master_id": booking["master_id"],
                    "master_name": master.name if master else booking["master_id"],
                    "date": booking["booking_date"],
                    "time": booking["booking_time"],
                    "price": booking["price"],
                },
                "message": "Found your last booking. You can rebook the same service with the same master."
            }, ensure_ascii=False)

        elif name == "add_to_waitlist":
            from bot.models.database import add_to_waitlist
            service_id = args["service_id"]
            master_id = args["master_id"]
            preferred_date = args.get("preferred_date")
            service = cfg.get_service_by_id(service_id)
            master = cfg.get_master_by_id(master_id)
            if not service:
                return json.dumps({"error": f"Unknown service '{service_id}'"}, ensure_ascii=False)
            if not master:
                return json.dumps({"error": f"Unknown master '{master_id}'"}, ensure_ascii=False)
            waitlist_id = await add_to_waitlist(
                telegram_id, service_id, master_id, preferred_date
            )
            return json.dumps({
                "success": True,
                "waitlist_id": waitlist_id,
                "service": service.name,
                "master": master.name,
                "preferred_date": preferred_date,
                "message": f"You've been added to the waitlist for {service.name} with {master.name}. We'll notify you when a slot opens up!"
            }, ensure_ascii=False)

        elif name == "get_my_waitlist":
            from bot.models.database import get_client_waitlist
            entries = await get_client_waitlist(telegram_id)
            if not entries:
                return json.dumps({"waitlist": [], "message": "You're not on any waitlists."}, ensure_ascii=False)
            result = []
            for e in entries:
                service = cfg.get_service_by_id(e["service_id"])
                master = cfg.get_master_by_id(e["master_id"])
                result.append({
                    "id": e["id"],
                    "service": service.name if service else e["service_id"],
                    "master": master.name if master else e["master_id"],
                    "preferred_date": e.get("preferred_date"),
                    "created_at": e["created_at"],
                })
            return json.dumps({"waitlist": result}, ensure_ascii=False)

        else:
            return json.dumps({"error": f"Unknown tool: {name}"})

    except Exception as e:
        logger.exception("Tool call %s failed", name)
        return json.dumps({"error": str(e)}, ensure_ascii=False)
