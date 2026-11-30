import re
import os
import json
from typing import Tuple, Dict, Any, Optional
import httpx
from app.config import settings
from app.models import UnderstandResponse

CATEGORY_PATTERNS: Dict[str, list[str]] = {
    "DEAD_ANIMAL": [
        r"मरा\s*हुआ", r"मरे\s*हुए", r"लाश", r"कंकाल", r"कुत्ता\s*मर", r"गाय\s*मर",
        r"सूअर\s*मर", r"बिल्ली\s*मर", r"mara\s*hua", r"mare\s*hue", r"dead\s*animal",
        r"carcass", r"dead\s*dog", r"dead\s*cow", r"mara\s*padha"
    ],
    "SEWERAGE": [
        r"सीवर", r"सीवरेज", r"गटर", r"नाली", r"नालियां", r"गंदा\s*पानी", r"ओवरफ्लो",
        r"चोक", r"बदबू", r"मैनहोल", r"sewer", r"sewerage", r"gutter", r"naali",
        r"ganda\s*paani", r"overflow", r"choke", r"manhole", r"drain"
    ],
    "GARBAGE": [
        r"कचरा", r"कचरे", r"गंदगी", r"कूड़ा", r"कूड़ेदान", r"डंप", r"ढेर", r"सफाई\s*नहीं",
        r"झाड़ू", r"kachra", r"kachre", r"gandagi", r"kooda", r"garbage", r"trash",
        r"waste", r"dustbin", r"safai", r"dump"
    ],
    "WATER_LOGGING": [
        r"जलभराव", r"पानी\s*भरा", r"पानी\s*भर\s*गया", r"बारिश\s*का\s*पानी", r"जल\s*जमाव",
        r"paani\s*bhara", r"paani\s*bhar\s*gaya", r"water\s*logging", r"waterlogging",
        r"flooding"
    ],
    "STRAY_CATTLE": [
        r"आवारा\s*पशु", r"सांड", r"आवारा\s*गाय", r"मवेशी", r"कुत्तों\s*का\s*आतंक",
        r"stray\s*cattle", r"stray\s*dog", r"stray\s*bull", r"saand", r"stray\s*animal"
    ],
    "STREET_LIGHT": [
        r"स्ट्रीट\s*लाइट", r"लाइट\s*खराब", r"बत्ती\s*गुल", r"रोड\s*लाइट", r"अंधेरा",
        r"खंभा", r"street\s*light", r"road\s*light", r"light\s*off", r"light\s*kharaab",
        r"andhera", r"bulb"
    ],
    "ROAD_REPAIR": [
        r"सड़क\s*टूटी", r"गड्ढा", r"गड्ढे", r"रोड\s*टूटी", r"डामर", r"पैचवर्क",
        r"pothole", r"potholes", r"road\s*broken", r"gaddha", r"gaddhe", r"sadak"
    ]
}

URGENCY_MAP = {
    "DEAD_ANIMAL": "CRITICAL",
    "SEWERAGE": "CRITICAL",
    "WATER_LOGGING": "URGENT",
    "GARBAGE": "URGENT",
    "STRAY_CATTLE": "NORMAL",
    "STREET_LIGHT": "NORMAL",
    "ROAD_REPAIR": "NORMAL",
    "OTHER": "NORMAL"
}

def extract_colony_hint(text: str) -> str:
    # 1. Explicit Ward Reference Check (supports Hindi and English)
    ward_match = re.search(r"((?:ward|वार्ड)\s*(?:no\.?|नंबर)?\s*\d{1,3})", text, re.IGNORECASE)
    if ward_match:
        return ward_match.group(1).strip()

    # 2. Devanagari & Roman locative patterns (... colony mein / mein ... colony)
    patterns = [
        r"(?:near|at|in|paas|mein|me|par|pe|में|पर|के\s*पास)\s+([A-Za-z0-9\u0900-\u097F\s]{2,30}?)(?:chauraha|circle|road|sector|gali|hospital|bazar|gate|mandir|nagar)?(?:\s+(?:mein|me|par|pe|में|पर|के|है|hai|$))",
        r"([A-Za-z0-9\u0900-\u097F\s]{2,25})\s+(?:mein|me|par|pe|में|पर|के\s*पास)"
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            extracted = m.group(1).strip()
            if len(extracted) >= 2 and not any(w in extracted.lower() for w in ["kachra", "naali", "paani", "safai", "bhaiya", "कचरा", "नाली", "सफाई"]):
                return extracted
    return text

class NLUEngine:
    def classify_keywords(self, text: str) -> Tuple[str, str, float]:
        text_lower = text.lower()
        matched_category = "OTHER"
        confidence = 0.50

        for cat, patterns in CATEGORY_PATTERNS.items():
            for pat in patterns:
                if re.search(pat, text_lower, re.IGNORECASE):
                    matched_category = cat
                    confidence = 0.92
                    break
            if matched_category != "OTHER":
                break

        urgency = URGENCY_MAP.get(matched_category, "NORMAL")
        return matched_category, urgency, confidence

    async def understand(self, text: str) -> UnderstandResponse:
        clean_text = text.strip()

        if settings.gemini_api_key:
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    prompt = (
                        "You are an NLU engine for Jodhpur Municipal Helpline. Analyze this citizen complaint.\n"
                        f"Complaint: \"{clean_text}\"\n"
                        "Classify into exactly one category: [DEAD_ANIMAL, SEWERAGE, GARBAGE, WATER_LOGGING, STRAY_CATTLE, STREET_LIGHT, ROAD_REPAIR, OTHER].\n"
                        "Urgency must be: CRITICAL, URGENT, or NORMAL.\n"
                        "Extract the colony or locality mentioned in Jodhpur.\n"
                        "Return strict JSON with keys: category, urgency, colony_text, summary (short Hindi/English 1 sentence)."
                    )
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={settings.gemini_api_key}"
                    resp = await client.post(
                        url,
                        json={"contents": [{"parts": [{"text": prompt}]}]},
                        headers={"Content-Type": "application/json"}
                    )
                    if resp.status_code == 200:
                        raw_json_str = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                        raw_json_str = re.sub(r"^```json\s*|\s*```$", "", raw_json_str.strip())
                        parsed = json.loads(raw_json_str)
                        cat = parsed.get("category", "OTHER")
                        if cat not in CATEGORY_PATTERNS and cat != "OTHER":
                            cat = "OTHER"
                        urg = parsed.get("urgency", "NORMAL")
                        if urg not in ("CRITICAL", "URGENT", "NORMAL"):
                            urg = "NORMAL"

                        return UnderstandResponse(
                            category=cat,
                            urgency=urg,
                            colony_text=parsed.get("colony_text", extract_colony_hint(clean_text)),
                            summary=parsed.get("summary", clean_text[:100]),
                            confidence=0.96,
                            provider="gemini"
                        )
            except Exception:
                pass

        cat, urg, conf = self.classify_keywords(clean_text)
        colony = extract_colony_hint(clean_text)

        summary_map = {
            "DEAD_ANIMAL": "मृत पशु हटाने का अनुरोध",
            "SEWERAGE": "सीवर / नाली ओवरफ्लो की समस्या",
            "GARBAGE": "कचरा व गंदगी सफाई की शिकायत",
            "WATER_LOGGING": "जलभराव निकासी की समस्या",
            "STRAY_CATTLE": "आवारा पशु नियंत्रण शिकायत",
            "STREET_LIGHT": "स्ट्रीट लाइट मरम्मत शिकायत",
            "ROAD_REPAIR": "सड़क गड्ढा मरम्मत शिकायत",
            "OTHER": "नागरिक शिकायत"
        }

        return UnderstandResponse(
            category=cat,
            urgency=urg,
            colony_text=colony,
            summary=summary_map.get(cat, "नागरिक शिकायत"),
            confidence=conf,
            provider="keyword_rules"
        )

nlu_engine = NLUEngine()
