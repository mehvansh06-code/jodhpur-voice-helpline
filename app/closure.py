from typing import Tuple, Dict, Any, Optional
from app.db import current_simulated_time, db_session
from app.models import VerifyPromptResponse
from app.dispatch import broadcast_event

CATEGORY_HINDI_NAMES = {
    "DEAD_ANIMAL": "मृत पशु हटाने",
    "SEWERAGE": "सीवर / नाली ओवरफ्लो सफाई",
    "GARBAGE": "कचरा उठाने व सफाई",
    "WATER_LOGGING": "जलभराव निकासी",
    "STRAY_CATTLE": "आवारा पशु नियंत्रण",
    "STREET_LIGHT": "स्ट्रीट लाइट मरम्मत",
    "ROAD_REPAIR": "सड़क गड्ढा मरम्मत",
    "OTHER": "शिकायत निवारण"
}

def generate_verify_prompt(ticket: Dict[str, Any]) -> VerifyPromptResponse:
    category = ticket.get("category", "OTHER")
    colony = ticket.get("colony_text", "आपके क्षेत्र")
    ticket_no = ticket.get("ticket_no", "")
    cat_hi = CATEGORY_HINDI_NAMES.get(category, "शिकायत निवारण")

    hindi = f"नमस्ते, नगर निगम जोधपुर। क्या {colony} में {cat_hi} का कार्य वास्तव में पूरा हो चुका है? यदि हाँ तो 'हाँ' कहें, यदि कार्य नहीं हुआ तो 'नहीं' कहें।"
    english = f"Namaste from Jodhpur Municipal Corporation. Has the {category.lower().replace('_', ' ')} issue at {colony} actually been resolved? Say Yes to confirm or No to dispute."

    return VerifyPromptResponse(
        ticket_no=ticket_no,
        category=category,
        colony_text=colony,
        hindi_prompt=hindi,
        english_prompt=english
    )

def process_verification_response(ticket_id: int, answer: str) -> Dict[str, Any]:
    norm_answer = answer.strip().lower()
    now_iso = current_simulated_time().isoformat()

    yes_phrases = {
        "yes", "haan", "ha", "done", "sahi", "1", "true", "completed", "resolved",
        "हाँ", "हां", "जी हाँ", "जी हां", "हो गया", "काम हो गया", "ठीक है", "हाँ जी", "हां जी"
    }
    no_phrases = {
        "no", "nahi", "nahin", "na", "incomplete", "false", "2", "not done", "pending",
        "नहीं", "नही", "जी नहीं", "जी नही", "काम नहीं हुआ", "नहीं हुआ", "झूठ", "कुछ नहीं हुआ", "काम नहीं हुआ है"
    }

    is_yes = norm_answer in yes_phrases or any(p in norm_answer for p in ["हाँ", "हां", "ho gaya", "done"])
    is_no = norm_answer in no_phrases or any(p in norm_answer for p in ["नहीं", "नही", "nahi", "nahin", "not done", "incomplete"])

    # Anti-fraud priority: if any dispute or negation is voiced, enforce dispute
    if is_no:
        is_yes = False

    with db_session() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        ticket = cursor.fetchone()
        if not ticket:
            raise ValueError(f"Ticket {ticket_id} not found")

        current_status = ticket["status"]
        # Enforce state transition: verification can only happen when status is RESOLVED_PENDING_VERIFY
        if current_status == "CLOSED_VERIFIED":
            return {
                "ticket_id": ticket_id,
                "status": "CLOSED_VERIFIED",
                "citizen_verified": "yes",
                "message": "यह शिकायत पहले से ही नागरिक सत्यापन के बाद बंद की जा चुकी है।"
            }

        if current_status != "RESOLVED_PENDING_VERIFY":
            return {
                "ticket_id": ticket_id,
                "status": current_status,
                "citizen_verified": ticket["citizen_verified"],
                "message": f"सत्यापन केवल उन शिकायतों पर मान्य है जिन्हें अधिकारी द्वारा 'समाधान' मार्क किया गया हो (वर्तमान स्थिति: {current_status})।"
            }

        current_esc = ticket["escalation_level"]
        reopen_cnt = ticket["reopen_count"]

        if is_yes:
            cursor.execute("""
                UPDATE tickets
                SET status = 'CLOSED_VERIFIED',
                    citizen_verified = 'yes'
                WHERE id = ?
            """, (ticket_id,))
            cursor.execute("""
                INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
                VALUES (?, ?, 'CITIZEN', 'VERIFY_YES_CLOSED', 'Citizen answered YES. Work closure verified by citizen voice confirmation.')
            """, (ticket_id, now_iso))
            broadcast_event("TICKET_VERIFIED_CLOSED", {
                "ticket_id": ticket_id,
                "ticket_no": ticket["ticket_no"],
                "ward_no": ticket["ward_no"]
            })
            return {
                "ticket_id": ticket_id,
                "status": "CLOSED_VERIFIED",
                "citizen_verified": "yes",
                "message": "शिकायत का सफल समाधान नागरिक द्वारा सत्यापित किया गया।"
            }

        elif is_no:
            new_esc = min(2, current_esc + 1)
            new_reopen = reopen_cnt + 1
            cursor.execute("""
                UPDATE tickets
                SET status = 'REOPENED_ESCALATED',
                    citizen_verified = 'no',
                    false_closure_flag = 1,
                    reopen_count = ?,
                    escalation_level = ?
                WHERE id = ?
            """, (new_reopen, new_esc, ticket_id))
            cursor.execute("""
                INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
                VALUES (?, ?, 'CITIZEN', 'VERIFY_NO_REOPENED', ?)
            """, (ticket_id, now_iso, f"FALSE CLOSURE DETECTED: Citizen answered NO. Reopened and escalated to Level {new_esc} (Mayor/Commissioner)."))
            broadcast_event("FALSE_CLOSURE_ALERT", {
                "ticket_id": ticket_id,
                "ticket_no": ticket["ticket_no"],
                "ward_no": ticket["ward_no"],
                "escalation_level": new_esc
            })
            return {
                "ticket_id": ticket_id,
                "status": "REOPENED_ESCALATED",
                "citizen_verified": "no",
                "false_closure_flag": True,
                "escalation_level": new_esc,
                "message": "नागरिक ने समाधान को अस्वीकार किया। शिकायत पुनः खोली गई और उच्च अधिकारी / मेयर डैशबोर्ड को एस्केलेट की गई।"
            }
        else:
            cursor.execute("""
                UPDATE tickets
                SET verify_attempts = verify_attempts + 1
                WHERE id = ?
            """, (ticket_id,))
            return {
                "ticket_id": ticket_id,
                "status": ticket["status"],
                "citizen_verified": "unclear",
                "message": "कृपया 'हाँ' या 'नहीं' में स्पष्ट उत्तर दें।"
            }
