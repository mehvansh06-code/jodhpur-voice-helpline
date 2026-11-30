import asyncio
import pytest
from app.models import TicketCreateRequest
from app.tickets import create_ticket, get_ticket, list_tickets, resolve_ticket, get_dashboard_stats
from app.closure import process_verification_response

def test_create_and_resolve_ticket_lifecycle():
    req = TicketCreateRequest(
        transcript="पावटा सी रोड पर नाली ओवरफ्लो हो रही है",
        category="SEWERAGE",
        urgency="CRITICAL",
        colony_text="Paota C Road",
        ward_no=42,
        zone="Zone-4",
        lat=26.2995,
        lng=73.0410,
        location_method="colony_match"
    )
    res = asyncio.run(create_ticket(req))
    assert res["ticket_no"].startswith("JOD-2026-")
    assert res["ward_no"] == 42
    ticket_id = res["id"]

    # Verify ticket exists and is open
    t = get_ticket(ticket_id)
    assert t is not None
    assert t["status"] == "OPEN"
    assert t["escalation_level"] == 0

    # Incharge marks resolved
    resolve_res = resolve_ticket(ticket_id)
    assert resolve_res["status"] == "RESOLVED_PENDING_VERIFY"

    # Citizen says NO (false closure detection)
    ver_res = process_verification_response(ticket_id, "nahi")
    assert ver_res["status"] == "REOPENED_ESCALATED"
    assert ver_res["false_closure_flag"] is True
    assert ver_res["escalation_level"] == 1

    # Verify audit events
    updated_t = get_ticket(ticket_id)
    event_types = [e["event_type"] for e in updated_t["events"]]
    assert "CREATED" in event_types
    assert "OFFICER_RESOLVED" in event_types
    assert "VERIFY_NO_REOPENED" in event_types

def test_dashboard_stats_calculation():
    stats = get_dashboard_stats()
    assert "city_stats" in stats
    assert stats["city_stats"]["total_tickets"] >= 30
    assert stats["city_stats"]["disputed_closures"] >= 4
    assert len(stats["ward_stats"]) == 100
