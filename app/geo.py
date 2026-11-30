import csv
import json
import re
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any
from shapely.geometry import Point, shape
from shapely.validation import make_valid
from rapidfuzz import fuzz, process

from app.config import DATA_DIR
from app.models import LocationCandidate, ResolveLocationResponse

class GeoEngine:
    def __init__(self):
        self.ward_polygons: List[Tuple[int, Any]] = []
        self.zone_polygons: List[Tuple[str, Any]] = []
        self.colonies: List[Dict[str, Any]] = []
        self.loaded: bool = False

    def load_data(self):
        if self.loaded:
            return

        # 1. Load Wards GeoJSON with make_valid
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
                        if not geom.is_valid:
                            geom = make_valid(geom)
                        self.ward_polygons.append((ward_no, geom))
                    except (ValueError, TypeError):
                        continue

        # 2. Load Zones GeoJSON with make_valid
        zones_file = DATA_DIR / "zones_8.geojson"
        if zones_file.exists():
            with open(zones_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for feat in data.get("features", []):
                    props = feat.get("properties", {})
                    zone_name = props.get("zone_name") or props.get("Zone_Name") or "Zone-1"
                    try:
                        geom = shape(feat.get("geometry"))
                        if not geom.is_valid:
                            geom = make_valid(geom)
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

        self.loaded = True

    def find_ward_by_coords(self, lat: float, lng: float) -> Tuple[Optional[int], Optional[str]]:
        self.load_data()
        pt = Point(lng, lat)

        resolved_ward: Optional[int] = None
        for ward_no, geom in self.ward_polygons:
            if geom.covers(pt):
                resolved_ward = ward_no
                break

        resolved_zone: Optional[str] = None
        for zone_name, geom in self.zone_polygons:
            if geom.covers(pt):
                resolved_zone = zone_name
                break

        if not resolved_zone and resolved_ward:
            z_idx = min(8, ((resolved_ward - 1) // 13) + 1)
            resolved_zone = f"Zone-{z_idx}"

        return resolved_ward, resolved_zone

    def clean_text(self, text: str) -> str:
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
            else:
                return ResolveLocationResponse(
                    method="unresolved",
                    needs_confirmation=True,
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

        # Step 2: Check for explicit Ward number in speech (e.g. "ward 42", "वार्ड 14")
        ward_match = re.search(r"(?:ward|वार्ड)\s*(?:no\.?|नंबर)?\s*(\d{1,3})", query)
        if ward_match:
            try:
                explicit_ward = int(ward_match.group(1))
                if 1 <= explicit_ward <= 100:
                    zone_name = f"Zone-{min(8, ((explicit_ward - 1) // 13) + 1)}"
                    # Center coordinate estimation from ward polygon
                    rep_lat, rep_lng = 26.28, 73.02
                    for wn, geom in self.ward_polygons:
                        if wn == explicit_ward:
                            c = geom.centroid
                            rep_lat, rep_lng = c.y, c.x
                            break

                    return ResolveLocationResponse(
                        ward_no=explicit_ward,
                        zone=zone_name,
                        lat=round(rep_lat, 4),
                        lng=round(rep_lng, 4),
                        method="explicit_ward",
                        needs_confirmation=False,
                        candidates=[
                            LocationCandidate(
                                name=f"वार्ड {explicit_ward}",
                                ward_no=explicit_ward,
                                zone=zone_name,
                                lat=round(rep_lat, 4),
                                lng=round(rep_lng, 4),
                                score=100.0
                            )
                        ]
                    )
            except (ValueError, TypeError):
                pass

        # Step 3: Score against colony aliases with rapidfuzz
        colony_scores: Dict[str, Tuple[Dict[str, Any], float]] = {}

        for colony in self.colonies:
            best_score = 0.0
            search_terms = [colony["name"]] + colony["aliases"]
            for term in search_terms:
                term_clean = self.clean_text(term)

                # Whole-word match bonus
                if term_clean in query_words or term_clean == query:
                    score = 100.0
                elif len(term_clean) <= 4:
                    # Short terms require exact word match to prevent "kaga" matching "kagaz"
                    if re.search(r"\b" + re.escape(term_clean) + r"\b", query):
                        score = 95.0
                    else:
                        score = 0.0
                else:
                    # Filter out generic civic words like "sadak"
                    if term_clean in ("sadak", "road", "gali", "chowk"):
                        continue
                    score_partial = fuzz.partial_ratio(term_clean, query)
                    score_token = fuzz.token_sort_ratio(term_clean, query)
                    score = max(score_partial, score_token)

                if score > best_score:
                    best_score = score

            if best_score >= 65.0:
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

        # Ambiguity: If second candidate is within 5 points and has a DIFFERENT ward
        if len(candidates) > 1:
            second_cand = candidates[1]
            if abs(top_score - second_cand.score) <= 5.0 and candidates[0].ward_no != second_cand.ward_no:
                return ResolveLocationResponse(
                    ward_no=candidates[0].ward_no,
                    zone=candidates[0].zone,
                    lat=candidates[0].lat,
                    lng=candidates[0].lng,
                    method="ambiguous_candidates",
                    needs_confirmation=True,
                    candidates=candidates[:3]
                )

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
