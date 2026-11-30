import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, Query, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings, BASE_DIR
from app.db import init_db
from app.seed import seed_database
from app.models import (
    UnderstandRequest, ResolveLocationRequest, TicketCreateRequest,
    VerifyResponseRequest, FastForwardRequest
)
from app.voice import voice_engine
from app.nlu import nlu_engine
from app.geo import geo_engine
from app.tickets import (
    create_ticket, get_ticket, list_tickets, resolve_ticket, get_dashboard_stats
)
from app.closure import generate_verify_prompt, process_verification_response
from app.sla import sweep_overdue_tickets
from app.dispatch import subscribe_dispatch_events, unsubscribe_dispatch_events

STATIC_DIR = BASE_DIR / "app" / "static"
_WARDS_GEOJSON_CACHE = None

async def _periodic_sla_sweep():
    while True:
        try:
            await asyncio.sleep(60)
            sweep_overdue_tickets()
        except asyncio.CancelledError:
            break
        except Exception:
            pass

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB and run idempotent seed
    init_db()
    if settings.seed_demo:
        seed_database()
    geo_engine.load_data()
    sweep_task = asyncio.create_task(_periodic_sla_sweep())
    yield
    sweep_task.cancel()
    try:
        await sweep_task
    except asyncio.CancelledError:
        pass

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan
)

# Mount static files
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "db": "connected",
        "mode": "Simulated (Keyless)" if settings.is_keyless else "Live Gateway",
        "app_version": settings.app_version,
        "keys_configured": {
            "sarvam": bool(settings.sarvam_api_key),
            "gemini": bool(settings.gemini_api_key),
            "twilio": bool(settings.twilio_account_sid),
            "whatsapp": bool(settings.whatsapp_api_token)
        }
    }

@app.get("/api/config")
def get_client_config():
    return {
        "app_name": settings.app_name,
        "is_keyless": settings.is_keyless,
        "mode": "Simulated (Keyless)" if settings.is_keyless else "Live Gateway",
        "sarvam_enabled": bool(settings.sarvam_api_key),
        "twilio_enabled": bool(settings.twilio_account_sid),
        "whatsapp_enabled": bool(settings.whatsapp_api_token)
    }

# Voice & NLU routes
@app.post("/api/voice/transcribe")
async def transcribe(file: UploadFile = File(...)):
    audio_bytes = await file.read()
    res = await voice_engine.transcribe_audio(audio_bytes, file.filename)
    return res

@app.post("/api/voice/understand")
async def understand(req: UnderstandRequest):
    return await nlu_engine.understand(req.text)

# Geo Resolution
@app.get("/api/geo/wards-geojson")
def get_wards_geojson():
    global _WARDS_GEOJSON_CACHE
    if _WARDS_GEOJSON_CACHE is None:
        wards_path = BASE_DIR / "app" / "data" / "wards_100.geojson"
        if not wards_path.exists():
            raise HTTPException(status_code=404, detail="Wards GeoJSON not found")
        import json
        _WARDS_GEOJSON_CACHE = json.loads(wards_path.read_text(encoding="utf-8"))
    return JSONResponse(content=_WARDS_GEOJSON_CACHE)

@app.post("/api/geo/resolve-location")
def resolve_location(req: ResolveLocationRequest):
    return geo_engine.resolve_location(
        colony_text=req.colony_text,
        lat=req.lat,
        lng=req.lng
    )

# Ticket Lifecycle
@app.post("/api/tickets")
async def api_create_ticket(req: TicketCreateRequest):
    return await create_ticket(req)

@app.get("/api/tickets")
def api_list_tickets(
    ward_no: int = Query(None),
    status: str = Query(None),
    escalation_level: int = Query(None)
):
    return list_tickets(ward_no=ward_no, status=status, escalation_level=escalation_level)

@app.get("/api/tickets/{ticket_id}")
def api_get_ticket(ticket_id: int):
    t = get_ticket(ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return t

@app.post("/api/tickets/{ticket_id}/resolve")
def api_resolve_ticket(ticket_id: int):
    try:
        return resolve_ticket(ticket_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/tickets/{ticket_id}/verify-prompt")
def api_get_verify_prompt(ticket_id: int):
    t = get_ticket(ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return generate_verify_prompt(t)

@app.post("/api/tickets/{ticket_id}/verify-response")
def api_verify_response(ticket_id: int, req: VerifyResponseRequest):
    try:
        return process_verification_response(ticket_id, req.answer)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

# Dispatch Real-Time SSE
@app.get("/api/dispatch/events")
async def dispatch_events():
    queue = subscribe_dispatch_events()
    async def event_generator():
        try:
            while True:
                try:
                    data = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {data}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        except (asyncio.CancelledError, GeneratorExit):
            pass
        finally:
            unsubscribe_dispatch_events(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"}
    )

# Admin & Dashboard
@app.post("/api/admin/fast-forward")
def fast_forward_time(req: FastForwardRequest):
    settings.simulated_clock_offset_hours += req.hours
    escalated = sweep_overdue_tickets()
    return {
        "simulated_clock_offset_hours": settings.simulated_clock_offset_hours,
        "hours_advanced": req.hours,
        "tickets_escalated": escalated,
        "message": f"Time advanced by {req.hours}h. {escalated} overdue tickets escalated."
    }

@app.get("/api/dashboard/stats")
def api_dashboard_stats():
    return get_dashboard_stats()

# HTML Pages
@app.get("/", response_class=HTMLResponse)
def page_citizen():
    idx_path = STATIC_DIR / "index.html"
    return HTMLResponse(content=idx_path.read_text(encoding="utf-8"))

@app.get("/incharge", response_class=HTMLResponse)
def page_incharge():
    inc_path = STATIC_DIR / "incharge.html"
    return HTMLResponse(content=inc_path.read_text(encoding="utf-8"))

@app.get("/dashboard", response_class=HTMLResponse)
def page_dashboard():
    dash_path = STATIC_DIR / "dashboard.html"
    return HTMLResponse(content=dash_path.read_text(encoding="utf-8"))
