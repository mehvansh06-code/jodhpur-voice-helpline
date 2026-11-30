import csv
import sys
import os

project_root = r"C:\software-development\jodhpur-voice-helpline"
sys.path.insert(0, project_root)

from app.geo import geo_engine

colonies_path = os.path.join(project_root, "app", "data", "colonies.csv")
rows = []

with open(colonies_path, "r", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    fieldnames = reader.fieldnames
    for r in reader:
        lat = float(r["lat"])
        lng = float(r["lng"])
        ward, zone = geo_engine.find_ward_by_coords(lat, lng)
        geo_ward = ward if ward is not None else int(r["default_ward"])
        geo_zone = zone or "Unknown"
        print(f"{r['name']}: old_ward={r['default_ward']} -> new_ward={geo_ward} ({geo_zone})")
        r["default_ward"] = str(geo_ward)
        rows.append(r)

with open(colonies_path, "w", encoding="utf-8", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)

print("\nUpdated colonies.csv successfully!")
