import sys
project_root = r"C:\software-development\jodhpur-voice-helpline"
sys.path.insert(0, project_root)
from app.geo import geo_engine
from app.seed import DEMO_TICKETS

for i, t in enumerate(DEMO_TICKETS):
    ward, zone = geo_engine.find_ward_by_coords(t["lat"], t["lng"])
    print(f"Ticket {i}: {t['colony']} -> old_ward={t['ward']}, new_ward={ward}, old_zone={t['zone']}, new_zone={zone}")
