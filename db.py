"""
What this file does:
Manages the database for VoiceLead.
Automatically uses Neon PostgreSQL when DATABASE_URL is configured,
and falls back to local SQLite (voicelead.db) for offline/local development.
"""

import os
import sqlite3
import datetime
from typing import Optional, Dict, Any, List

import config

DB_PATH = "voicelead.db"


def _is_postgres(db_path: Optional[str] = None) -> bool:
    """Returns True if DATABASE_URL is set and no custom SQLite path was forced."""
    db_url = getattr(config, "DATABASE_URL", "") or os.getenv("DATABASE_URL", "")
    return bool(db_url.strip()) and (db_path is None or db_path == DB_PATH)


def _get_pg_url() -> str:
    """Returns the PostgreSQL connection string normalized for psycopg2."""
    db_url = (getattr(config, "DATABASE_URL", "") or os.getenv("DATABASE_URL", "")).strip()
    if db_url.startswith("postgres://"):
        db_url = "postgresql://" + db_url[len("postgres://"):]
    return db_url


def _placeholder(is_pg: bool) -> str:
    """Returns the SQL parameter placeholder for the active database."""
    return "%s" if is_pg else "?"


def get_connection(db_path: Optional[str] = None):
    """Returns a database connection (PostgreSQL if DATABASE_URL is set, else SQLite)."""
    resolved_path = db_path or DB_PATH
    if _is_postgres(resolved_path):
        import psycopg2
        from psycopg2.extras import RealDictCursor

        return psycopg2.connect(_get_pg_url(), cursor_factory=RealDictCursor)

    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    """Initializes the database tables for leads and calls if they do not exist."""
    resolved_path = db_path or DB_PATH
    is_pg = _is_postgres(resolved_path)
    pk_col = "SERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"

    conn = get_connection(resolved_path)
    cursor = conn.cursor()

    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS leads (
            id {pk_col},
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

    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS calls (
            id {pk_col},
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


def save_lead(lead_data: Dict[str, Any], db_path: Optional[str] = None) -> int:
    """Inserts a new lead into the database and returns its row ID."""
    resolved_path = db_path or DB_PATH
    is_pg = _is_postgres(resolved_path)
    ph = _placeholder(is_pg)
    conn = get_connection(resolved_path)
    cursor = conn.cursor()

    values = (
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
    )

    placeholders = ", ".join([ph] * 10)
    returning = " RETURNING id" if is_pg else ""
    cursor.execute(
        f"""
        INSERT INTO leads (
            name, company, phone, equipment_interest, quantity,
            timeline, budget_range, language, score, label
        ) VALUES ({placeholders}){returning}
        """,
        values,
    )

    if is_pg:
        row = cursor.fetchone()
        lead_id = int(row["id"]) if row else 0
    else:
        lead_id = cursor.lastrowid or 0

    conn.commit()
    conn.close()
    return lead_id


def save_call(call_data: Dict[str, Any], db_path: Optional[str] = None) -> int:
    """Saves a call record and returns its row ID."""
    resolved_path = db_path or DB_PATH
    is_pg = _is_postgres(resolved_path)
    ph = _placeholder(is_pg)
    conn = get_connection(resolved_path)
    cursor = conn.cursor()

    values = (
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
    )

    placeholders = ", ".join([ph] * 14)
    returning = " RETURNING id" if is_pg else ""
    cursor.execute(
        f"""
        INSERT INTO calls (
            lead_id, room_name, channel, language, started_at,
            duration_seconds, transcript, summary, score, label,
            avg_stt_ms, avg_llm_ms, avg_tts_ms, status
        ) VALUES ({placeholders}){returning}
        """,
        values,
    )

    if is_pg:
        row = cursor.fetchone()
        call_id = int(row["id"]) if row else 0
    else:
        call_id = cursor.lastrowid or 0

    conn.commit()
    conn.close()
    return call_id


def list_calls(limit: int = 50, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves the most recent call records with lead information."""
    resolved_path = db_path or DB_PATH
    is_pg = _is_postgres(resolved_path)
    ph = _placeholder(is_pg)
    conn = get_connection(resolved_path)
    cursor = conn.cursor()

    cursor.execute(
        f"""
        SELECT c.*, l.name as lead_name, l.company as lead_company, l.phone as lead_phone
        FROM calls c
        LEFT JOIN leads l ON c.lead_id = l.id
        ORDER BY c.id DESC
        LIMIT {ph}
        """,
        (limit,),
    )

    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_call(call_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieves full details for a single call by its ID."""
    resolved_path = db_path or DB_PATH
    is_pg = _is_postgres(resolved_path)
    ph = _placeholder(is_pg)
    conn = get_connection(resolved_path)
    cursor = conn.cursor()

    cursor.execute(
        f"""
        SELECT c.*, l.name as lead_name, l.company as lead_company,
               l.phone as lead_phone, l.equipment_interest, l.quantity as lead_quantity,
               l.timeline as lead_timeline, l.budget_range as lead_budget
        FROM calls c
        LEFT JOIN leads l ON c.lead_id = l.id
        WHERE c.id = {ph}
        """,
        (call_id,),
    )

    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_stats(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Computes summary statistics for total calls, lead qualification, and latencies."""
    conn = get_connection(db_path)
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) AS cnt FROM calls")
    total_calls = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM calls WHERE label = 'hot'")
    hot_leads = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM calls WHERE label = 'warm'")
    warm_leads = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM calls WHERE label = 'cold'")
    cold_leads = cursor.fetchone()["cnt"]

    cursor.execute("""
        SELECT AVG(avg_stt_ms) AS avg_stt, AVG(avg_llm_ms) AS avg_llm, AVG(avg_tts_ms) AS avg_tts
        FROM calls WHERE status = 'completed'
    """)
    avg_row = cursor.fetchone()
    avg_stt = avg_row["avg_stt"]
    avg_llm = avg_row["avg_llm"]
    avg_tts = avg_row["avg_tts"]

    cursor.execute("SELECT language, COUNT(*) AS cnt FROM calls GROUP BY language")
    lang_rows = cursor.fetchall()
    languages_split = {row["language"]: row["cnt"] for row in lang_rows}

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


def delete_calls(call_ids: List[int], db_path: Optional[str] = None) -> int:
    """Deletes one or more call records and cleans up any orphaned lead rows."""
    unique_ids = list(dict.fromkeys(int(cid) for cid in call_ids))
    if not unique_ids:
        return 0

    resolved_path = db_path or DB_PATH
    is_pg = _is_postgres(resolved_path)
    ph = _placeholder(is_pg)
    placeholders = ", ".join([ph] * len(unique_ids))

    conn = get_connection(resolved_path)
    cursor = conn.cursor()

    cursor.execute(
        f"SELECT DISTINCT lead_id FROM calls WHERE id IN ({placeholders}) AND lead_id IS NOT NULL",
        tuple(unique_ids),
    )
    lead_ids = [row["lead_id"] for row in cursor.fetchall()]

    cursor.execute(f"DELETE FROM calls WHERE id IN ({placeholders})", tuple(unique_ids))
    deleted_count = cursor.rowcount or 0

    if lead_ids:
        lead_placeholders = ", ".join([ph] * len(lead_ids))
        cursor.execute(
            f"""
            DELETE FROM leads
            WHERE id IN ({lead_placeholders})
              AND NOT EXISTS (SELECT 1 FROM calls WHERE calls.lead_id = leads.id)
            """,
            tuple(lead_ids),
        )

    conn.commit()
    conn.close()
    return deleted_count


def delete_call(call_id: int, db_path: Optional[str] = None) -> bool:
    """Deletes a single call record by ID. Returns True if a row was deleted."""
    return delete_calls([call_id], db_path=db_path) > 0
