from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field

class TranscribeResponse(BaseModel):
    text: str
    provider: str
    language: str = "hi"

class UnderstandRequest(BaseModel):
    text: str

class UnderstandResponse(BaseModel):
    category: str
    urgency: str
    colony_text: str
    summary: str
    confidence: float
    provider: str

class LocationCandidate(BaseModel):
    name: str
    ward_no: int
    zone: str
    lat: float
    lng: float
    score: float

class ResolveLocationRequest(BaseModel):
    colony_text: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None

class ResolveLocationResponse(BaseModel):
    ward_no: Optional[int] = None
    zone: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    method: str = "unknown"
    needs_confirmation: bool = False
    candidates: List[LocationCandidate] = []

class TicketCreateRequest(BaseModel):
    transcript: str
    category: str
    urgency: str
    colony_text: str
    ward_no: int
    zone: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    location_method: str = "colony_match"
    audio_path: Optional[str] = None

class TicketEventModel(BaseModel):
    id: int
    ticket_id: int
    timestamp: str
    actor: str
    event_type: str
    notes: str

class TicketResponse(BaseModel):
    id: int
    ticket_no: str
    created_at: str
    category: str
    urgency: str
    ward_no: int
    zone: str
    colony_text: str
    lat: Optional[float]
    lng: Optional[float]
    location_method: str
    transcript: str
    status: str
    sla_deadline: str
    is_overdue: bool
    citizen_verified: Optional[str]
    verify_attempts: int
    reopen_count: int
    escalation_level: int
    false_closure_flag: bool
    assigned_officer_id: Optional[int] = None
    events: List[TicketEventModel] = []

class VerifyPromptResponse(BaseModel):
    ticket_no: str
    category: str
    colony_text: str
    hindi_prompt: str
    english_prompt: str

class VerifyResponseRequest(BaseModel):
    answer: str # "yes" or "no"

class FastForwardRequest(BaseModel):
    hours: int = 6

class WardStat(BaseModel):
    ward_no: int
    zone: str
    total: int
    open: int
    overdue: int
    verified_closed: int
    disputed: int
    unverified: int
    escalation_count: int

class DashboardStatsResponse(BaseModel):
    city_stats: dict
    ward_stats: List[WardStat]
    simulated_clock_offset_hours: float

class HealthResponse(BaseModel):
    status: str
    db: str
    mode: str
    app_version: str
    keys_configured: dict
