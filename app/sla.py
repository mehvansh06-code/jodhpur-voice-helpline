from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List
from app.db import current_simulated_time, db_session

SLA_HOURS_MAP: Dict[str, int] = {
    "DEAD_ANIMAL": 6,
    "SEWERAGE": 6,
    "GARBAGE": 24,
    "WATER_LOGGING": 24,
    "STRAY_CATTLE": 24,
    "STREET_LIGHT": 48,
    "ROAD_REPAIR": 168,
    "OTHER": 48
}

def calculate_deadline(category: str, start_time: datetime = None) -> datetime:
    if start_time is None:
        start_time = current_simulated_time()
    hours = SLA_HOURS_MAP.get(category, 48)
    return start_time + timedelta(hours=hours)

def is_ticket_overdue(sla_deadline_iso: str, status: str) -> bool:
    if status in ("CLOSED_VERIFIED", "REOPENED_ESCALATED"):
        return False
    try:
        dt_str = sla_deadline_iso.replace("Z", "+00:00")
        if "T" not in dt_str and " " in dt_str:
            dt_str = dt_str.replace(" ", "T")
        deadline = datetime.fromisoformat(dt_str)
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        return current_simulated_time() > deadline
    except Exception:
        return False

def sweep_overdue_tickets() -> int:
    """
    1. Finds open tickets past deadline and escalates them.
    2. Finds pending verifications unresolved after 24h and marks citizen_verified = 'no_response'.
    """
    now = current_simulated_time()
    now_iso = now.isoformat()
    escalated_count = 0

    with db_session() as conn:
        cursor = conn.cursor()

        # 1. Escalate breached SLA tickets
        cursor.execute("""
            SELECT id, escalation_level FROM tickets
            WHERE status IN ('OPEN', 'ASSIGNED')
            AND sla_deadline < ?
            AND escalation_level = 0
        """, (now_iso,))
        rows = cursor.fetchall()
        for r in rows:
            t_id = r["id"]
            cursor.execute("""
                UPDATE tickets
                SET escalation_level = 1
                WHERE id = ?
            """, (t_id,))
            cursor.execute("""
                INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
                VALUES (?, ?, 'SYSTEM', 'SLA_BREACHED', 'SLA deadline exceeded. Automated escalation to Zone Officer (Level 1).')
            """, (t_id, now_iso))
            escalated_count += 1

        # 2. Mark unanswered verification callbacks after 24h as 'no_response' (Unverified Closure)
        verify_cutoff = (now - timedelta(hours=24)).isoformat()
        cursor.execute("""
            SELECT id FROM tickets
            WHERE status = 'RESOLVED_PENDING_VERIFY'
            AND resolved_at < ?
            AND (citizen_verified IS NULL OR citizen_verified = 'unclear')
        """, (verify_cutoff,))
        unverified_rows = cursor.fetchall()
        for r in unverified_rows:
            t_id = r["id"]
            cursor.execute("""
                UPDATE tickets
                SET citizen_verified = 'no_response',
                    verify_attempts = 2
                WHERE id = ?
            """, (t_id,))
            cursor.execute("""
                INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
                VALUES (?, ?, 'SYSTEM', 'VERIFY_NO_RESPONSE', 'Citizen verification callback window expired (2 attempts). Ticket flagged UNVERIFIED CLOSURE.')
            """, (t_id, now_iso))

    return escalated_count
