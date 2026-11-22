"""
What this file does:
Manages the SQLite database for VoiceLead using Python's built-in sqlite3.
Provides clean helper functions to store leads, log call records,
and query call history and performance metrics using safe parameterized queries.
"""

import sqlite3
import datetime
from typing import Optional, Dict, Any, List

DB_PATH = "voicelead.db"


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Returns a database connection with row factory enabled."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str = DB_PATH) -> None:
    """Initializes the database tables for leads and calls if they do not exist."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            company TEXT,
            phone TEXT,
            equipment_interest TEXT,
            quantity TEXT,
            timeline TEXT,
            budget_range TEXT,
            language TEXT DEFAULT 'en',
            score INTEGER DEFAULT 0,
            label TEXT DEFAULT 'unknown',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER,
            room_name TEXT,
            channel TEXT DEFAULT 'web',
            language TEXT DEFAULT 'en',
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            duration_seconds INTEGER DEFAULT 0,
            transcript TEXT,
            summary TEXT,
            score INTEGER DEFAULT 0,
            label TEXT DEFAULT 'unknown',
            avg_stt_ms REAL DEFAULT 0.0,
            avg_llm_ms REAL DEFAULT 0.0,
            avg_tts_ms REAL DEFAULT 0.0,
            status TEXT DEFAULT 'completed',
            FOREIGN KEY(lead_id) REFERENCES leads(id)
        )
    """)

    conn.commit()
    conn.close()


def save_lead(lead_data: Dict[str, Any], db_path: str = DB_PATH) -> int:
    """Inserts a new lead into the database and returns its row ID."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO leads (
            name, company, phone, equipment_interest, quantity,
            timeline, budget_range, language, score, label
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        lead_data.get("name"),
        lead_data.get("company"),
        lead_data.get("phone"),
        lead_data.get("equipment_interest"),
        str(lead_data.get("quantity") or ""),
        lead_data.get("timeline"),
        lead_data.get("budget_range"),
        lead_data.get("language", "en"),
        int(lead_data.get("score") or 0),
        lead_data.get("label", "unknown"),
    ))

    lead_id = cursor.lastrowid or 0
    conn.commit()
    conn.close()
    return lead_id


def save_call(call_data: Dict[str, Any], db_path: str = DB_PATH) -> int:
    """Saves a call record and returns its row ID."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO calls (
            lead_id, room_name, channel, language, started_at,
            duration_seconds, transcript, summary, score, label,
            avg_stt_ms, avg_llm_ms, avg_tts_ms, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        call_data.get("lead_id"),
        call_data.get("room_name"),
        call_data.get("channel", "web"),
        call_data.get("language", "en"),
        call_data.get("started_at") or datetime.datetime.now(datetime.timezone.utc).isoformat(),
        int(call_data.get("duration_seconds") or 0),
        call_data.get("transcript", ""),
        call_data.get("summary", ""),
        int(call_data.get("score") or 0),
        call_data.get("label", "unknown"),
        float(call_data.get("avg_stt_ms") or 0.0),
        float(call_data.get("avg_llm_ms") or 0.0),
        float(call_data.get("avg_tts_ms") or 0.0),
        call_data.get("status", "completed"),
    ))

    call_id = cursor.lastrowid or 0
    conn.commit()
    conn.close()
    return call_id


def list_calls(limit: int = 50, db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    """Retrieves the most recent call records with lead information."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT c.*, l.name as lead_name, l.company as lead_company, l.phone as lead_phone
        FROM calls c
        LEFT JOIN leads l ON c.lead_id = l.id
        ORDER BY c.id DESC
        LIMIT ?
    """, (limit,))

    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_call(call_id: int, db_path: str = DB_PATH) -> Optional[Dict[str, Any]]:
    """Retrieves full details for a single call by its ID."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT c.*, l.name as lead_name, l.company as lead_company,
               l.phone as lead_phone, l.equipment_interest, l.quantity as lead_quantity,
               l.timeline as lead_timeline, l.budget_range as lead_budget
        FROM calls c
        LEFT JOIN leads l ON c.lead_id = l.id
        WHERE c.id = ?
    """, (call_id,))

    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_stats(db_path: str = DB_PATH) -> Dict[str, Any]:
    """Computes summary statistics for total calls, lead qualification, and latencies."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM calls")
    total_calls = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM calls WHERE label = 'hot'")
    hot_leads = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM calls WHERE label = 'warm'")
    warm_leads = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM calls WHERE label = 'cold'")
    cold_leads = cursor.fetchone()[0]

    cursor.execute("""
        SELECT AVG(avg_stt_ms), AVG(avg_llm_ms), AVG(avg_tts_ms)
        FROM calls WHERE status = 'completed'
    """)
    avg_stt, avg_llm, avg_tts = cursor.fetchone()

    cursor.execute("SELECT language, COUNT(*) FROM calls GROUP BY language")
    lang_rows = cursor.fetchall()
    languages_split = {row[0]: row[1] for row in lang_rows}

    conn.close()

    avg_total_delay = ((avg_stt or 0.0) + (avg_llm or 0.0) + (avg_tts or 0.0))

    return {
        "total_calls": total_calls,
        "hot_leads": hot_leads,
        "warm_leads": warm_leads,
        "cold_leads": cold_leads,
        "avg_stt_ms": round(avg_stt or 0.0, 1),
        "avg_llm_ms": round(avg_llm or 0.0, 1),
        "avg_tts_ms": round(avg_tts or 0.0, 1),
        "avg_total_ms": round(avg_total_delay, 1),
        "languages": languages_split,
    }
