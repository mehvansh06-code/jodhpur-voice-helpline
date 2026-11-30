import pytest
from app.geo import geo_engine

def test_geo_engine_loads():
    geo_engine.load_data()
    assert len(geo_engine.ward_polygons) == 100
    assert len(geo_engine.zone_polygons) == 8
    assert len(geo_engine.colonies) >= 40

def test_resolve_by_gps_paota():
    # Coordinates in Paota
    res = geo_engine.resolve_location(lat=26.2995, lng=73.0410)
    assert res.method == "gps"
    assert res.ward_no is not None
    assert res.zone is not None
    assert not res.needs_confirmation

def test_resolve_by_colony_hindi_paota():
    res = geo_engine.resolve_location(colony_text="पावटा सी रोड पर नाली चोक है")
    assert res.ward_no is not None
    assert not res.needs_confirmation
    assert any("Paota" in c.name for c in res.candidates)

def test_resolve_by_colony_english_shastri():
    res = geo_engine.resolve_location(colony_text="Shastri Nagar sector A main road")
    assert res.ward_no is not None
    assert not res.needs_confirmation
    assert "Shastri Nagar" in res.candidates[0].name

def test_resolve_ambiguous_or_unresolved():
    res = geo_engine.resolve_location(colony_text="kuch ajeeb jagah jodhpur me")
    # Low score or unknown should ask for confirmation or be unresolved
    assert res.needs_confirmation is True
