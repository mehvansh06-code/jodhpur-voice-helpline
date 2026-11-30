import sqlite3
from typing import List, Optional, Dict, Any
from app.db import current_simulated_time, db_session
from app.sla import calculate_deadline, is_ticket_overdue, SLA_HOURS_MAP
from app.dispatch import dispatch_officer_alert
from app.models import TicketCreateRequest, DashboardStatsResponse, WardStat

def get_officer_for_ward(conn: sqlite3.Connection, ward_no: int) -> Optional[Dict[str, Any]]:
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM officers WHERE ward_no = ?", (ward_no,))
    row = cursor.fetchone()
    if row:
        return dict(row)
    # When unseeded, return None so foreign key constraint is preserved
    return None

async def create_ticket(req: TicketCreateRequest) -> Dict[str, Any]:
    now = current_simulated_time()
    now_iso = now.isoformat()
    deadline = calculate_deadline(req.category, now)
    deadline_iso = deadline.isoformat()
    sla_hours = SLA_HOURS_MAP.get(req.category, 24)

    import uuid
    with db_session() as conn:
        cursor = conn.cursor()
        temp_no = f"TEMP-{uuid.uuid4().hex[:8]}"

        officer = get_officer_for_ward(conn, req.ward_no)
        officer_id = officer["id"] if officer else None

        cursor.execute("""
            INSERT INTO tickets (
                ticket_no, created_at, category, urgency, ward_no, zone,
                colony_text, lat, lng, location_method, transcript, status,
                sla_deadline, assigned_officer_id, citizen_verified,
                verify_attempts, reopen_count, escalation_level, false_closure_flag
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, NULL, 0, 0, 0, 0)
        """, (
            temp_no, now_iso, req.category, req.urgency, req.ward_no, req.zone,
            req.colony_text, req.lat, req.lng, req.location_method, req.transcript,
            deadline_iso, officer_id
        ))
        ticket_id = cursor.lastrowid
        ticket_no = f"JOD-2026-{1000 + ticket_id}"
        cursor.execute("UPDATE tickets SET ticket_no = ? WHERE id = ?", (ticket_no, ticket_id))

        cursor.execute("""
            INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
            VALUES (?, ?, 'CITIZEN', 'CREATED', ?)
        """, (ticket_id, now_iso, f"Grievance recorded via voice: '{req.transcript[:100]}' in Ward {req.ward_no}"))

    ticket_dict = {
        "id": ticket_id,
        "ticket_no": ticket_no,
        "ward_no": req.ward_no,
        "zone": req.zone,
        "category": req.category,
        "urgency": req.urgency,
        "colony_text": req.colony_text,
        "lat": req.lat,
        "lng": req.lng,
        "transcript": req.transcript,
        "sla_hours": sla_hours
    }

    # Asynchronously dispatch officer alert (call + WhatsApp)
    fallback_officer = officer or {
        "name": "Ward Sanitation Officer",
        "phone": f"+91-00000-{req.ward_no:05d}"
    }
    await dispatch_officer_alert(ticket_dict, fallback_officer)

    spoken_confirmation = (
        f"आपकी {req.colony_text} में {req.category} की शिकायत दर्ज कर ली गई है। "
        f"टिकट नंबर {ticket_no} है। वार्ड {req.ward_no} के अधिकारी को अलर्ट भेज दिया गया है।"
    )

    return {
        "id": ticket_id,
        "ticket_no": ticket_no,
        "spoken_confirmation": spoken_confirmation,
        "ward_no": req.ward_no,
        "sla_hours": sla_hours,
        "sla_deadline": deadline_iso
    }

def get_ticket(ticket_id: int) -> Optional[Dict[str, Any]]:
    with db_session() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        row = cursor.fetchone()
        if not row:
            return None
        t = dict(row)
        t["is_overdue"] = is_ticket_overdue(t["sla_deadline"], t["status"])
        t["false_closure_flag"] = bool(t["false_closure_flag"])

        cursor.execute("SELECT * FROM ticket_events WHERE ticket_id = ? ORDER BY timestamp ASC", (ticket_id,))
        t["events"] = [dict(e) for e in cursor.fetchall()]
        return t

def list_tickets(
    ward_no: Optional[int] = None,
    status: Optional[str] = None,
    escalation_level: Optional[int] = None
) -> List[Dict[str, Any]]:
    with db_session() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM tickets WHERE 1=1"
        params = []
        if ward_no:
            query += " AND ward_no = ?"
            params.append(ward_no)
        if status:
            query += " AND status = ?"
            params.append(status)
        if escalation_level is not None:
            query += " AND escalation_level = ?"
            params.append(escalation_level)

        query += " ORDER BY id DESC"
        cursor.execute(query, params)
        rows = cursor.fetchall()
        result = []
        for r in rows:
            t = dict(r)
            t["is_overdue"] = is_ticket_overdue(t["sla_deadline"], t["status"])
            t["false_closure_flag"] = bool(t["false_closure_flag"])
            result.append(t)
        return result

def resolve_ticket(ticket_id: int, actor: str = "INCHARGE") -> Dict[str, Any]:
    now_iso = current_simulated_time().isoformat()
    with db_session() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        ticket = cursor.fetchone()
        if not ticket:
            raise ValueError(f"Ticket {ticket_id} not found")

        current_status = ticket["status"]
        if current_status == "CLOSED_VERIFIED":
            return {
                "ticket_id": ticket_id,
                "status": "CLOSED_VERIFIED",
                "message": "यह शिकायत पहले से ही नागरिक द्वारा सत्यापित बंद है।"
            }

        if current_status not in ("OPEN", "ASSIGNED", "REOPENED_ESCALATED"):
            return {
                "ticket_id": ticket_id,
                "status": current_status,
                "message": f"इस शिकायत की वर्तमान स्थिति '{current_status}' है। इसे पुनः समाधान मार्क नहीं किया जा सकता।"
            }

        cursor.execute("""
            UPDATE tickets
            SET status = 'RESOLVED_PENDING_VERIFY',
                resolved_at = ?
            WHERE id = ?
        """, (now_iso, ticket_id))

        cursor.execute("""
            INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
            VALUES (?, ?, ?, 'OFFICER_RESOLVED', 'Field officer marked task resolved. Triggering citizen verification call loop.')
        """, (ticket_id, now_iso, actor))

    return {
        "ticket_id": ticket_id,
        "status": "RESOLVED_PENDING_VERIFY",
        "resolved_at": now_iso,
        "message": "कार्य समाधान दर्ज किया गया। नागरिक सत्यापन कॉल शुरू की जा रही है।"
    }

def get_dashboard_stats() -> Dict[str, Any]:
    with db_session() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM tickets")
        tickets = cursor.fetchall()

        total = len(tickets)
        open_cnt = 0
        overdue_cnt = 0
        verified_closed_cnt = 0
        disputed_cnt = 0
        unverified_cnt = 0

        ward_map: Dict[int, Dict[str, Any]] = {}
        for w in range(1, 101):
            z_idx = min(8, ((w - 1) // 13) + 1)
            ward_map[w] = {
                "ward_no": w,
                "zone": f"Zone-{z_idx}",
                "total": 0,
                "open": 0,
                "overdue": 0,
                "verified_closed": 0,
                "disputed": 0,
                "unverified": 0,
                "escalation_count": 0
            }

        for t in tickets:
            w = t["ward_no"]
            if w not in ward_map:
                ward_map[w] = {"ward_no": w, "zone": t["zone"], "total": 0, "open": 0, "overdue": 0, "verified_closed": 0, "disputed": 0, "unverified": 0, "escalation_count": 0}

            ward_map[w]["total"] += 1
            if t["escalation_level"] > 0:
                ward_map[w]["escalation_count"] += 1

            status = t["status"]
            overdue = is_ticket_overdue(t["sla_deadline"], status)

            if status in ("OPEN", "ASSIGNED"):
                open_cnt += 1
                ward_map[w]["open"] += 1
                if overdue:
                    overdue_cnt += 1
                    ward_map[w]["overdue"] += 1
            elif status == "CLOSED_VERIFIED":
                verified_closed_cnt += 1
                ward_map[w]["verified_closed"] += 1
            elif status == "REOPENED_ESCALATED" or t["false_closure_flag"]:
                disputed_cnt += 1
                ward_map[w]["disputed"] += 1
            elif status == "RESOLVED_PENDING_VERIFY":
                unverified_cnt += 1
                ward_map[w]["unverified"] += 1

        verified_closure_rate = round((verified_closed_cnt / total * 100) if total > 0 else 0.0, 1)
        disputed_closure_rate = round((disputed_cnt / total * 100) if total > 0 else 0.0, 1)

        city_stats = {
            "total_tickets": total,
            "open_tickets": open_cnt,
            "overdue_tickets": overdue_cnt,
            "verified_closed": verified_closed_cnt,
            "disputed_closures": disputed_cnt,
            "unverified_closures": unverified_cnt,
            "verified_closure_rate": verified_closure_rate,
            "disputed_closure_rate": disputed_closure_rate
        }

        from app.config import settings
        return {
            "city_stats": city_stats,
            "ward_stats": list(ward_map.values()),
            "simulated_clock_offset_hours": settings.simulated_clock_offset_hours
        }
