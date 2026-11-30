import csv
from datetime import timedelta
from app.config import DATA_DIR
from app.db import current_simulated_time, db_session, init_db
from app.sla import SLA_HOURS_MAP

DEMO_TICKETS = [
    # 2 Active tickets ready for immediate live demo
    {"cat": "SEWERAGE", "urg": "CRITICAL", "ward": 83, "zone": "Zone-6", "colony": "Paota C Road", "lat": 26.2995, "lng": 73.0410, "text": "पावटा सी रोड पर नाली चोक होकर गंदा पानी मुख्य सड़क पर बह रहा है", "status": "OPEN", "hours_ago": 1, "esc": 0, "ver": None, "fc": 0},
    {"cat": "DEAD_ANIMAL", "urg": "CRITICAL", "ward": 40, "zone": "Zone-7", "colony": "Shastri Nagar", "lat": 26.2730, "lng": 73.0110, "text": "शास्त्री नगर सेक्टर ए में सड़क किनारे एक मृत श्वान पड़ा है तुरंत उठवाएं", "status": "OPEN", "hours_ago": 2, "esc": 0, "ver": None, "fc": 0},

    # 4 Disputed Closures (False Closures where citizen said NO)
    {"cat": "GARBAGE", "urg": "URGENT", "ward": 57, "zone": "Zone-7", "colony": "Sardarpura", "lat": 26.2780, "lng": 73.0180, "text": "गोल बिल्डिंग के पास कचरे का डंप नहीं उठाया गया", "status": "REOPENED_ESCALATED", "hours_ago": 30, "esc": 2, "ver": "no", "fc": 1},
    {"cat": "SEWERAGE", "urg": "CRITICAL", "ward": 75, "zone": "Zone-6", "colony": "Ratanada", "lat": 26.2760, "lng": 73.0370, "text": "भाटी चौराहे के पास सीवर ओवरफ्लो हो रहा है", "status": "REOPENED_ESCALATED", "hours_ago": 12, "esc": 2, "ver": "no", "fc": 1},
    {"cat": "ROAD_REPAIR", "urg": "NORMAL", "ward": 12, "zone": "Zone-2", "colony": "Pal Road", "lat": 26.2480, "lng": 72.9890, "text": "पाल बालाजी के पास गहरा गड्ढा है ठेकेदार ने मिट्टी डालकर छोड़ दिया", "status": "REOPENED_ESCALATED", "hours_ago": 180, "esc": 2, "ver": "no", "fc": 1},
    {"cat": "WATER_LOGGING", "urg": "URGENT", "ward": 71, "zone": "Zone-8", "colony": "Jalori Gate", "lat": 26.2870, "lng": 73.0190, "text": "जालोरी गेट पर पानी भरा हुआ है निकासी बंद है", "status": "REOPENED_ESCALATED", "hours_ago": 36, "esc": 1, "ver": "no", "fc": 1},

    # 6 Overdue Tickets (Breached SLA)
    {"cat": "DEAD_ANIMAL", "urg": "CRITICAL", "ward": 5, "zone": "Zone-1", "colony": "Soorsagar", "lat": 26.3050, "lng": 72.9850, "text": "सूरसागर बड़ा रामद्वारा के पास मृत पशु", "status": "OPEN", "hours_ago": 10, "esc": 1, "ver": None, "fc": 0},
    {"cat": "SEWERAGE", "urg": "CRITICAL", "ward": 88, "zone": "Zone-6", "colony": "Mahamandir", "lat": 26.3090, "lng": 73.0420, "text": "महामंदिर स्टेशन रोड पर सीवर जाम", "status": "OPEN", "hours_ago": 14, "esc": 1, "ver": None, "fc": 0},
    {"cat": "GARBAGE", "urg": "URGENT", "ward": 37, "zone": "Zone-2", "colony": "Pratap Nagar", "lat": 26.2750, "lng": 72.9900, "text": "प्रतापनगर चौराहे के पास 3 दिन से कचरा नहीं उठा", "status": "OPEN", "hours_ago": 35, "esc": 1, "ver": None, "fc": 0},
    {"cat": "WATER_LOGGING", "urg": "URGENT", "ward": 40, "zone": "Zone-7", "colony": "Masuria", "lat": 26.2750, "lng": 73.0030, "text": "मसूरिया बाबा रामदेव मंदिर के पास पानी भरा हुआ है", "status": "OPEN", "hours_ago": 40, "esc": 1, "ver": None, "fc": 0},
    {"cat": "STREET_LIGHT", "urg": "NORMAL", "ward": 11, "zone": "Zone-2", "colony": "Basni", "lat": 26.2300, "lng": 73.0050, "text": "बासनी फेज 2 में 4 खंभों की स्ट्रीट लाइट बंद है", "status": "OPEN", "hours_ago": 60, "esc": 1, "ver": None, "fc": 0},
    {"cat": "ROAD_REPAIR", "urg": "NORMAL", "ward": 14, "zone": "Zone-2", "colony": "Chopasni Housing Board", "lat": 26.2620, "lng": 72.9750, "text": "चौपासनी 12 सेक्टर में मुख्य सड़क धंस गई है", "status": "OPEN", "hours_ago": 200, "esc": 1, "ver": None, "fc": 0},

    # 2 Unverified Closures (Waiting for citizen response)
    {"cat": "GARBAGE", "urg": "URGENT", "ward": 50, "zone": "Zone-3", "colony": "Kudi Bhagtasni", "lat": 26.2050, "lng": 73.0300, "text": "कुड़ी हाउसिंग बोर्ड सेक्टर 4 में कचरा पेटी खाली करवाएं", "status": "RESOLVED_PENDING_VERIFY", "hours_ago": 8, "esc": 0, "ver": None, "fc": 0},
    {"cat": "STREET_LIGHT", "urg": "NORMAL", "ward": 100, "zone": "Zone-5", "colony": "Mandore", "lat": 26.3530, "lng": 73.0420, "text": "मंडोर बाग के सामने लाइट खराब थी", "status": "RESOLVED_PENDING_VERIFY", "hours_ago": 15, "esc": 0, "ver": None, "fc": 0},

    # 16 Verified Closed & Standard Tickets
    {"cat": "GARBAGE", "urg": "URGENT", "ward": 98, "zone": "Zone-5", "colony": "Lal Sagar", "lat": 26.3420, "lng": 73.0510, "text": "लाल सागर रोड पर सफाई", "status": "CLOSED_VERIFIED", "hours_ago": 20, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "DEAD_ANIMAL", "urg": "CRITICAL", "ward": 97, "zone": "Zone-5", "colony": "Chainpura", "lat": 26.3210, "lng": 73.0480, "text": "चैनपुरा में मृत पशु हटवाया गया", "status": "CLOSED_VERIFIED", "hours_ago": 18, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "STREET_LIGHT", "urg": "NORMAL", "ward": 3, "zone": "Zone-1", "colony": "Navchowkiya", "lat": 26.2990, "lng": 73.0150, "text": "नवचौकिया में बल्ब बदला गया", "status": "CLOSED_VERIFIED", "hours_ago": 25, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "SEWERAGE", "urg": "CRITICAL", "ward": 28, "zone": "Zone-1", "colony": "Kabir Nagar", "lat": 26.2960, "lng": 72.9980, "text": "कबीर नगर नाली की सफाई पूरी", "status": "CLOSED_VERIFIED", "hours_ago": 16, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "GARBAGE", "urg": "URGENT", "ward": 40, "zone": "Zone-7", "colony": "MDM Hospital Area", "lat": 26.2710, "lng": 73.0080, "text": "एमडीएम अस्पताल के सामने सफाई", "status": "CLOSED_VERIFIED", "hours_ago": 10, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "STRAY_CATTLE", "urg": "NORMAL", "ward": 33, "zone": "Zone-1", "colony": "UIT Colony", "lat": 26.2820, "lng": 72.9950, "text": "यूआईटी कॉलोनी से आवारा सांड गौशाला भेजा", "status": "CLOSED_VERIFIED", "hours_ago": 30, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "ROAD_REPAIR", "urg": "NORMAL", "ward": 40, "zone": "Zone-7", "colony": "12th Road", "lat": 26.2720, "lng": 73.0010, "text": "बारहवीं रोड सर्किल पैचवर्क कार्य", "status": "CLOSED_VERIFIED", "hours_ago": 50, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "SEWERAGE", "urg": "CRITICAL", "ward": 72, "zone": "Zone-6", "colony": "Sojati Gate", "lat": 26.2910, "lng": 73.0240, "text": "सोजती गेट नई सड़क नाली सफाई", "status": "CLOSED_VERIFIED", "hours_ago": 12, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "WATER_LOGGING", "urg": "URGENT", "ward": 64, "zone": "Zone-8", "colony": "Ghantaghar", "lat": 26.2950, "lng": 73.0240, "text": "घंटाघर बाजार में पानी की निकासी", "status": "CLOSED_VERIFIED", "hours_ago": 22, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "STREET_LIGHT", "urg": "NORMAL", "ward": 83, "zone": "Zone-6", "colony": "Rai Ka Bagh", "lat": 26.2960, "lng": 73.0390, "text": "राईकाबाग स्टेशन लाइट ठीक", "status": "CLOSED_VERIFIED", "hours_ago": 35, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "GARBAGE", "urg": "URGENT", "ward": 77, "zone": "Zone-6", "colony": "Shikargarh", "lat": 26.2650, "lng": 73.0850, "text": "शिकारगढ़ मिनी मार्केट सफाई", "status": "CLOSED_VERIFIED", "hours_ago": 15, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "SEWERAGE", "urg": "CRITICAL", "ward": 89, "zone": "Zone-6", "colony": "BJS Colony", "lat": 26.3070, "lng": 73.0560, "text": "बीजेएस कॉलोनी नाली सफाई", "status": "CLOSED_VERIFIED", "hours_ago": 9, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "GARBAGE", "urg": "URGENT", "ward": 38, "zone": "Zone-2", "colony": "Kamla Nehru Nagar", "lat": 26.2690, "lng": 72.9940, "text": "केएनएन पार्क सफाई", "status": "CLOSED_VERIFIED", "hours_ago": 14, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "WATER_LOGGING", "urg": "URGENT", "ward": 51, "zone": "Zone-4", "colony": "Jhalamand", "lat": 26.2250, "lng": 73.0550, "text": "झालामंड सर्किल नाला सफाई", "status": "CLOSED_VERIFIED", "hours_ago": 20, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "ROAD_REPAIR", "urg": "NORMAL", "ward": 85, "zone": "Zone-7", "colony": "Vivek Vihar", "lat": 26.2200, "lng": 73.0200, "text": "विवेक विहार सेक्टर 3 रोड मरम्मत", "status": "CLOSED_VERIFIED", "hours_ago": 40, "esc": 0, "ver": "yes", "fc": 0},
    {"cat": "DEAD_ANIMAL", "urg": "CRITICAL", "ward": 95, "zone": "Zone-8", "colony": "Boranada", "lat": 26.2500, "lng": 72.9600, "text": "बोरानाडा रीको क्षेत्र मृत पशु निस्तारण", "status": "CLOSED_VERIFIED", "hours_ago": 11, "esc": 0, "ver": "yes", "fc": 0}
]

def seed_database():
    init_db()
    with db_session() as conn:
        cursor = conn.cursor()

        # 1. Seed Officers
        cursor.execute("SELECT COUNT(*) as cnt FROM officers")
        if cursor.fetchone()["cnt"] == 0:
            officers_file = DATA_DIR / "officers.csv"
            if officers_file.exists():
                with open(officers_file, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for r in reader:
                        cursor.execute("""
                            INSERT INTO officers (name, designation, ward_no, zone, phone)
                            VALUES (?, ?, ?, ?, ?)
                        """, (r["name"], r["designation"], int(r["ward_no"]), r["zone"], r["phone"]))

        # 2. Seed Colonies
        cursor.execute("SELECT COUNT(*) as cnt FROM colonies")
        if cursor.fetchone()["cnt"] == 0:
            colonies_file = DATA_DIR / "colonies.csv"
            if colonies_file.exists():
                with open(colonies_file, "r", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for r in reader:
                        cursor.execute("""
                            INSERT INTO colonies (name, aliases, lat, lng, default_ward)
                            VALUES (?, ?, ?, ?, ?)
                        """, (r["name"], r["aliases"], float(r["lat"]), float(r["lng"]), int(r["default_ward"])))

        # 3. Seed Tickets (Idempotent: only if tickets table empty)
        cursor.execute("SELECT COUNT(*) as cnt FROM tickets")
        if cursor.fetchone()["cnt"] == 0:
            now = current_simulated_time()
            for idx, item in enumerate(DEMO_TICKETS, start=1):
                ticket_no = f"JOD-2026-{1000 + idx}"
                created_at = (now - timedelta(hours=item["hours_ago"])).isoformat()
                sla_hrs = SLA_HOURS_MAP.get(item["cat"], 24)
                deadline = (now - timedelta(hours=item["hours_ago"]) + timedelta(hours=sla_hrs)).isoformat()
                resolved_at = created_at if item["status"] in ("CLOSED_VERIFIED", "RESOLVED_PENDING_VERIFY") else None

                cursor.execute("""
                    INSERT INTO tickets (
                        ticket_no, created_at, category, urgency, ward_no, zone,
                        colony_text, lat, lng, location_method, transcript, status,
                        sla_deadline, assigned_officer_id, resolved_at, citizen_verified,
                        verify_attempts, reopen_count, escalation_level, false_closure_flag
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'colony_match', ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                """, (
                    ticket_no, created_at, item["cat"], item["urg"], item["ward"], item["zone"],
                    item["colony"], item["lat"], item["lng"], item["text"], item["status"],
                    deadline, item["ward"], resolved_at, item["ver"],
                    1 if item["fc"] else 0, item["esc"], item["fc"]
                ))
                t_id = cursor.lastrowid

                # Add baseline creation event
                cursor.execute("""
                    INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
                    VALUES (?, ?, 'CITIZEN', 'CREATED', ?)
                """, (t_id, created_at, f"Grievance recorded: {item['text']}"))

                if item["fc"]:
                    cursor.execute("""
                        INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
                        VALUES (?, ?, 'CITIZEN', 'VERIFY_NO_REOPENED', 'FALSE CLOSURE DETECTED: Citizen answered NO. Reopened and escalated to Mayor dashboard.')
                    """, (t_id, (now - timedelta(hours=item["hours_ago"] // 2)).isoformat()))
                elif item["status"] == "CLOSED_VERIFIED":
                    cursor.execute("""
                        INSERT INTO ticket_events (ticket_id, timestamp, actor, event_type, notes)
                        VALUES (?, ?, 'CITIZEN', 'VERIFY_YES_CLOSED', 'Citizen answered YES. Verified resolved.')
                    """, (t_id, (now - timedelta(hours=item["hours_ago"] // 3)).isoformat()))

if __name__ == "__main__":
    seed_database()
    print("Database initialized and seeded successfully.")
