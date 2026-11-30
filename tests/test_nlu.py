import asyncio
import pytest
from app.nlu import nlu_engine

def test_nlu_dead_animal_hindi():
    res = asyncio.run(nlu_engine.understand("पावटा चौराहे के पास एक गाय मरी हुई पड़ी है बदबू आ रही है"))
    assert res.category == "DEAD_ANIMAL"
    assert res.urgency == "CRITICAL"

def test_nlu_sewerage_hinglish():
    res = asyncio.run(nlu_engine.understand("Shastri Nagar me naali overflow ho rahi hai pura gutter ka paani bahar aa raha hai"))
    assert res.category == "SEWERAGE"
    assert res.urgency == "CRITICAL"

def test_nlu_garbage_hindi():
    res = asyncio.run(nlu_engine.understand("सरदारपुरा बी रोड पर कचरे का बड़ा ढेर लगा है सफाई नहीं हुई"))
    assert res.category == "GARBAGE"
    assert res.urgency == "URGENT"

def test_nlu_water_logging():
    res = asyncio.run(nlu_engine.understand("बारिश के बाद जालोरी गेट पर भारी जलभराव हो गया है"))
    assert res.category == "WATER_LOGGING"
    assert res.urgency == "URGENT"

def test_nlu_street_light():
    res = asyncio.run(nlu_engine.understand("रातानाडा सर्किट हाउस के सामने स्ट्रीट लाइट खराब है अंधेरा रहता है"))
    assert res.category == "STREET_LIGHT"
    assert res.urgency == "NORMAL"

def test_nlu_road_repair():
    res = asyncio.run(nlu_engine.understand("पाल रोड पर गहरा गड्ढा है सड़क टूटी हुई है"))
    assert res.category == "ROAD_REPAIR"
    assert res.urgency == "NORMAL"

def test_nlu_stray_cattle():
    res = asyncio.run(nlu_engine.understand("चौपासनी हाउसिंग बोर्ड में आवारा सांड घूम रहे हैं खतरा है"))
    assert res.category == "STRAY_CATTLE"
    assert res.urgency == "NORMAL"
