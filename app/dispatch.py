import asyncio
import json
import logging
from typing import Dict, Any, List, Optional
import httpx
from app.config import settings
from app.db import current_simulated_time, db_session

logger = logging.getLogger("dispatch")

# In-memory SSE subscriber queues for real-time Incharge notifications
dispatch_subscribers: List[asyncio.Queue] = []

def subscribe_dispatch_events() -> asyncio.Queue:
    q = asyncio.Queue()
    dispatch_subscribers.append(q)
    return q

def unsubscribe_dispatch_events(q: asyncio.Queue):
    if q in dispatch_subscribers:
        dispatch_subscribers.remove(q)

async def broadcast_dispatch_event(event_type: str, data: Dict[str, Any]):
    payload = json.dumps({"event": event_type, "data": data})
    for q in list(dispatch_subscribers):
        try:
            await q.put(payload)
        except Exception:
            pass

async def dispatch_officer_alert(ticket: Dict[str, Any], officer: Dict[str, Any]):
    """Triggers both voice call and WhatsApp dispatch (simulated or live)."""
    now_iso = current_simulated_time().isoformat()
    ticket_id = ticket["id"]
    officer_phone = officer.get("phone", "+91-00000-00000")
    officer_name = officer.get("name", "Ward Incharge")

    call_spoken_text = (
        f"Nagar Nigam Jodhpur Alert. Ward {ticket['ward_no']} mein {ticket['colony_text']} par "
        f"{ticket['category']} ki samasya darj hui hai. Urgency: {ticket['urgency']}. "
        f"Acknowledge karne ke liye 1 dabayein."
    )

    whatsapp_text = (
        f"🚨 *NAGAR NIGAM DISPATCH - WARD {ticket['ward_no']}*\n"
        f"📋 *Ticket:* #{ticket['ticket_no']} | *Category:* {ticket['category']}\n"
        f"📍 *Location:* {ticket['colony_text']}\n"
        f"⚠️ *Urgency:* {ticket['urgency']} | *SLA:* {ticket.get('sla_hours', 24)}h\n"
        f"🎙️ *Citizen Audio:* {ticket.get('transcript', '')}\n"
        f"🗺️ *Map:* https://maps.google.com/?q={ticket.get('lat', 26.29)},{ticket.get('lng', 73.04)}\n"
        f"Action: Mark 'Resolved' once cleared."
    )

    # 1. Dispatch Voice Call
    call_status = "SIMULATED"
    if settings.twilio_account_sid and settings.twilio_auth_token:
        if not settings.dispatch_allowlist or officer_phone in settings.dispatch_allowlist:
            try:
                # Live Twilio outbound call
                async with httpx.AsyncClient(timeout=4.0) as client:
                    tw_url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.twilio_account_sid}/Calls.json"
                    twiml = f"<Response><Say language='hi-IN'>{call_spoken_text}</Say></Response>"
                    resp = await client.post(
                        tw_url,
                        data={
                            "To": officer_phone,
                            "From": settings.twilio_phone_number,
                            "Twiml": twiml
                        },
                        auth=(settings.twilio_account_sid, settings.twilio_auth_token)
                    )
                    if resp.status_code in (200, 201):
                        call_status = "SENT"
                    else:
                        call_status = "FAILED"
            except Exception as e:
                logger.error(f"Twilio call failed: {e}")
                call_status = "FAILED"
        else:
            call_status = "BLOCKED_NOT_ALLOWLISTED"

    # 2. Dispatch WhatsApp Alert
    wa_status = "SIMULATED"
    if settings.whatsapp_api_token and settings.whatsapp_phone_number_id:
        if not settings.dispatch_allowlist or officer_phone in settings.dispatch_allowlist:
            try:
                # Live Meta WhatsApp Cloud API
                async with httpx.AsyncClient(timeout=4.0) as client:
                    wa_url = f"https://graph.facebook.com/v20.0/{settings.whatsapp_phone_number_id}/messages"
                    resp = await client.post(
                        wa_url,
                        json={
                            "messaging_product": "whatsapp",
                            "to": officer_phone.replace("+", ""),
                            "type": "text",
                            "text": {"body": whatsapp_text}
                        },
                        headers={"Authorization": f"Bearer {settings.whatsapp_api_token}"}
                    )
                    if resp.status_code in (200, 201):
                        wa_status = "SENT"
                    else:
                        wa_status = "FAILED"
            except Exception as e:
                logger.error(f"WhatsApp dispatch failed: {e}")
                wa_status = "FAILED"
        else:
            wa_status = "BLOCKED_NOT_ALLOWLISTED"

    # Log to dispatch_logs in DB
    with db_session() as conn:
        conn.execute("""
            INSERT INTO dispatch_logs (ticket_id, channel, recipient, payload_preview, status, timestamp)
            VALUES (?, 'PHONE_CALL', ?, ?, ?, ?)
        """, (ticket_id, officer_phone, call_spoken_text, call_status, now_iso))
        conn.execute("""
            INSERT INTO dispatch_logs (ticket_id, channel, recipient, payload_preview, status, timestamp)
            VALUES (?, 'WHATSAPP', ?, ?, ?, ?)
        """, (ticket_id, officer_phone, whatsapp_text, wa_status, now_iso))
        conn.execute("""
            INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
            VALUES (?, ?, 'SYSTEM', 'DISPATCH_CALL_SIM', ?)
        """, (ticket_id, now_iso, f"Officer alert call dispatched to {officer_name} ({officer_phone}) [Status: {call_status}]"))
        conn.execute("""
            INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
            VALUES (?, ?, 'SYSTEM', 'DISPATCH_WHATSAPP_SIM', ?)
        """, (ticket_id, now_iso, f"WhatsApp dispatch alert dispatched to {officer_phone} [Status: {wa_status}]"))

    # Broadcast event to Incharge UI via SSE
    await broadcast_dispatch_event("NEW_TICKET_ALERT", {
        "ticket_id": ticket_id,
        "ticket_no": ticket["ticket_no"],
        "ward_no": ticket["ward_no"],
        "officer_name": officer_name,
        "officer_phone": officer_phone,
        "category": ticket["category"],
        "colony_text": ticket["colony_text"],
        "urgency": ticket["urgency"],
        "call_spoken_text": call_spoken_text,
        "whatsapp_preview": whatsapp_text,
        "call_status": call_status,
        "wa_status": wa_status,
        "created_at": now_iso
    })
