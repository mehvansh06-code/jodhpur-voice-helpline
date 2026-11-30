import csv
import json
import re
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any
from shapely.geometry import Point, shape
from rapidfuzz import fuzz, process

from app.config import DATA_DIR
from app.models import LocationCandidate, ResolveLocationResponse

class GeoEngine:
    def __init__(self):
        self.ward_polygons: List[Tuple[int, Any]] = []
        self.zone_polygons: List[Tuple[str, Any]] = []
        self.colonies: List[Dict[str, Any]] = []
        self.colony_lookup_strings: List[str] = []
        self.loaded: bool = False

    def load_data(self):
        if self.loaded:
            return

        # 1. Load Wards GeoJSON
        wards_file = DATA_DIR / "wards_100.geojson"
        if wards_file.exists():
            with open(wards_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for feat in data.get("features", []):
                    props = feat.get("properties", {})
                    ward_no_raw = props.get("ward_no") or props.get("Ward_No") or props.get("WARD_NO")
                    try:
                        ward_no = int(ward_no_raw)
                        geom = shape(feat.get("geometry"))
                        self.ward_polygons.append((ward_no, geom))
                    except (ValueError, TypeError):
                        continue

        # 2. Load Zones GeoJSON
        zones_file = DATA_DIR / "zones_8.geojson"
        if zones_file.exists():
            with open(zones_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for feat in data.get("features", []):
                    props = feat.get("properties", {})
                    zone_name = props.get("zone_name") or props.get("Zone_Name") or "Zone-1"
                    try:
                        geom = shape(feat.get("geometry"))
                        self.zone_polygons.append((zone_name, geom))
                    except Exception:
                        continue

        # 3. Load Colonies CSV
        colonies_file = DATA_DIR / "colonies.csv"
        if colonies_file.exists():
            with open(colonies_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    colony = {
                        "name": row["name"],
                        "aliases": [a.strip() for a in row["aliases"].split(",") if a.strip()],
                        "lat": float(row["lat"]),
                        "lng": float(row["lng"]),
                        "default_ward": int(row["default_ward"])
                    }
                    self.colonies.append(colony)
                    # Add primary name and aliases to lookup strings
                    for alias in [colony["name"]] + colony["aliases"]:
                        self.colony_lookup_strings.append(alias.lower())

        self.loaded = True

    def find_ward_by_coords(self, lat: float, lng: float) -> Tuple[Optional[int], Optional[str]]:
        self.load_data()
        pt = Point(lng, lat) # Shapely uses (x, y) = (lng, lat)

        resolved_ward: Optional[int] = None
        for ward_no, geom in self.ward_polygons:
            if geom.contains(pt):
                resolved_ward = ward_no
                break

        resolved_zone: Optional[str] = None
        for zone_name, geom in self.zone_polygons:
            if geom.contains(pt):
                resolved_zone = zone_name
                break

        if not resolved_zone and resolved_ward:
            # Fallback zone calculation if border points slightly clip
            z_idx = min(8, ((resolved_ward - 1) // 13) + 1)
            resolved_zone = f"Zone-{z_idx}"

        return resolved_ward, resolved_zone

    def clean_text(self, text: str) -> str:
        # Normalize and remove common Hindi filler words
        cleaned = text.lower()
        cleaned = re.sub(r"[,\.!?\-\(\)]", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def resolve_location(
        self,
        colony_text: Optional[str] = None,
        lat: Optional[float] = None,
        lng: Optional[float] = None
    ) -> ResolveLocationResponse:
        self.load_data()

        # Step 1: If coordinates given (GPS / Map Tap), strictly use Point-in-Polygon
        if lat is not None and lng is not None:
            ward, zone = self.find_ward_by_coords(lat, lng)
            if ward is not None:
                return ResolveLocationResponse(
                    ward_no=ward,
                    zone=zone or "Zone-1",
                    lat=lat,
                    lng=lng,
                    method="gps",
                    needs_confirmation=False,
                    candidates=[]
                )

        if not colony_text or not colony_text.strip():
            return ResolveLocationResponse(
                method="unresolved",
                needs_confirmation=True,
                candidates=[]
            )

        query = self.clean_text(colony_text)
        query_words = set(query.split())

        # Step 2: Score against colony aliases with rapidfuzz
        colony_scores: Dict[str, Tuple[Dict[str, Any], float]] = {}

        for colony in self.colonies:
            best_score = 0.0
            search_terms = [colony["name"]] + colony["aliases"]
            for term in search_terms:
                term_clean = self.clean_text(term)
                # If term is short (<= 5 chars), ensure whole-word presence or token_set_ratio
                if len(term_clean) <= 5:
                    if term_clean in query_words or term_clean in query:
                        score = 90.0
                    else:
                        score = fuzz.token_set_ratio(term_clean, query)
                else:
                    score_partial = fuzz.partial_ratio(term_clean, query)
                    score_token = fuzz.token_set_ratio(term_clean, query)
                    score = max(score_partial, score_token)

                if score > best_score:
                    best_score = score

            if best_score >= 60.0:
                colony_scores[colony["name"]] = (colony, best_score)

        matches = list(colony_scores.values())
        matches.sort(key=lambda x: x[1], reverse=True)

        if not matches:
            return ResolveLocationResponse(
                method="unresolved",
                needs_confirmation=True,
                candidates=[]
            )

        top_colony, top_score = matches[0]

        # Build candidate models
        candidates: List[LocationCandidate] = []
        for col, score in matches[:4]:
            ward, zone = self.find_ward_by_coords(col["lat"], col["lng"])
            final_ward = ward or col["default_ward"]
            candidates.append(
                LocationCandidate(
                    name=col["name"],
                    ward_no=final_ward,
                    zone=zone or f"Zone-{((final_ward - 1) // 13) + 1}",
                    lat=col["lat"],
                    lng=col["lng"],
                    score=round(score, 1)
                )
            )

        # Ambiguity / Confirmation logic:
        # 1. If top score < 75.0 -> needs confirmation
        # 2. If top 2 candidates have close scores (<= 8 pts) and different wards -> needs confirmation
        if top_score < 75.0:
            return ResolveLocationResponse(
                ward_no=candidates[0].ward_no,
                zone=candidates[0].zone,
                lat=candidates[0].lat,
                lng=candidates[0].lng,
                method="low_confidence",
                needs_confirmation=True,
                candidates=candidates[:3]
            )

        if len(candidates) > 1:
            second_cand = candidates[1]
            if abs(top_score - second_cand.score) <= 8.0 and candidates[0].ward_no != second_cand.ward_no:
                return ResolveLocationResponse(
                    ward_no=candidates[0].ward_no,
                    zone=candidates[0].zone,
                    lat=candidates[0].lat,
                    lng=candidates[0].lng,
                    method="ambiguous_candidates",
                    needs_confirmation=True,
                    candidates=candidates[:3]
                )

        # Confident match
        top_cand = candidates[0]
        return ResolveLocationResponse(
            ward_no=top_cand.ward_no,
            zone=top_cand.zone,
            lat=top_cand.lat,
            lng=top_cand.lng,
            method="colony_match",
            needs_confirmation=False,
            candidates=candidates[:3]
        )

geo_engine = GeoEngine()
