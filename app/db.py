import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator
from app.config import settings

def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

@contextmanager
def db_session() -> Generator[sqlite3.Connection, None, None]:
    conn = get_db_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    Path(settings.db_path).parent.mkdir(parents=True, exist_ok=True)
    with db_session() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS officers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            designation TEXT NOT NULL,
            ward_no INTEGER NOT NULL,
            zone TEXT NOT NULL,
            phone TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS colonies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            aliases TEXT NOT NULL,
            lat REAL NOT NULL,
            lng REAL NOT NULL,
            default_ward INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_no TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP NOT NULL,
            category TEXT NOT NULL,
            urgency TEXT NOT NULL,
            ward_no INTEGER NOT NULL,
            zone TEXT NOT NULL,
            colony_text TEXT NOT NULL,
            lat REAL,
            lng REAL,
            location_method TEXT NOT NULL DEFAULT 'colony_match',
            transcript TEXT NOT NULL,
            language TEXT NOT NULL DEFAULT 'hi',
            audio_path TEXT,
            status TEXT NOT NULL DEFAULT 'OPEN',
            sla_deadline TIMESTAMP NOT NULL,
            assigned_officer_id INTEGER,
            resolved_at TIMESTAMP,
            citizen_verified TEXT, -- null, 'yes', 'no', 'no_response'
            verify_attempts INTEGER NOT NULL DEFAULT 0,
            reopen_count INTEGER NOT NULL DEFAULT 0,
            escalation_level INTEGER NOT NULL DEFAULT 0,
            false_closure_flag INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (assigned_officer_id) REFERENCES officers (id)
        );

        CREATE TABLE IF NOT EXISTS ticket_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            actor TEXT NOT NULL, -- 'CITIZEN', 'INCHARGE', 'SYSTEM', 'MAYOR'
            event_type TEXT NOT NULL,
            notes TEXT NOT NULL,
            FOREIGN KEY (ticket_id) REFERENCES tickets (id)
        );

        CREATE TABLE IF NOT EXISTS dispatch_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id INTEGER NOT NULL,
            channel TEXT NOT NULL, -- 'PHONE_CALL', 'WHATSAPP'
            recipient TEXT NOT NULL,
            payload_preview TEXT NOT NULL,
            status TEXT NOT NULL, -- 'SIMULATED', 'SENT', 'FAILED', 'BLOCKED_NOT_ALLOWLISTED'
            timestamp TIMESTAMP NOT NULL,
            FOREIGN KEY (ticket_id) REFERENCES tickets (id)
        );

        CREATE INDEX IF NOT EXISTS idx_tickets_ward_status ON tickets(ward_no, status);
        CREATE INDEX IF NOT EXISTS idx_tickets_sla ON tickets(sla_deadline, status);
        CREATE INDEX IF NOT EXISTS idx_events_ticket ON ticket_events(ticket_id);
        """)

def current_simulated_time() -> datetime:
    """Returns the current UTC time + any simulation clock offset."""
    now = datetime.now(timezone.utc)
    if settings.simulated_clock_offset_hours != 0:
        from datetime import timedelta
        now += timedelta(hours=settings.simulated_clock_offset_hours)
    return now
