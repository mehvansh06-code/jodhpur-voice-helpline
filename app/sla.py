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
        # SQLite timestamps might be formatted as YYYY-MM-DD HH:MM:SS or ISO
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
    """Finds open tickets past deadline and escalates them to level 1 if at level 0."""
    now_iso = current_simulated_time().isoformat()
    escalated_count = 0
    with db_session() as conn:
        cursor = conn.cursor()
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
    return escalated_count
