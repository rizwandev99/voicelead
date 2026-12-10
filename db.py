"""
==============================================================================
FILE: db.py — Dual-Mode Database Layer (Neon Postgres + Local SQLite)
==============================================================================
What this file does (in simple English):
Stores and reads two connected tables:
1. `leads` — Who the caller is (name, company, phone, equipment, budget, score).
2. `calls` — What happened on the call (transcript, summary, duration, latency).

Smart Dual-Mode Design:
- If `DATABASE_URL` is set (production on Railway), it connects to Neon PostgreSQL.
- If `DATABASE_URL` is empty (local laptop or pytest), it uses a local file
  called `voicelead.db` (SQLite) automatically — no extra setup needed!
==============================================================================
"""

import os
import sqlite3
import datetime
from typing import Optional, Dict, Any, List

import config

DB_PATH = "voicelead.db"


def _is_postgres(db_path: Optional[str] = None) -> bool:
    """Checks if we should use Neon Postgres (True) or local SQLite (False)."""
    db_url = getattr(config, "DATABASE_URL", "") or os.getenv("DATABASE_URL", "")
    # If tests pass a custom temp file path, stay on SQLite so live Postgres is never touched
    return bool(db_url.strip()) and (db_path is None or db_path == DB_PATH)


def _get_pg_url() -> str:
    """Normalizes 'postgres://' to 'postgresql://' because psycopg2 expects 'postgresql://'."""
    db_url = (getattr(config, "DATABASE_URL", "") or os.getenv("DATABASE_URL", "")).strip()
    if db_url.startswith("postgres://"):
        db_url = "postgresql://" + db_url[len("postgres://"):]
    return db_url


def _placeholder(is_pg: bool) -> str:
    """SQLite uses '?' for safe query parameters; Postgres uses '%s'. This prevents SQL injection."""
    return "%s" if is_pg else "?"


def get_connection(db_path: Optional[str] = None):
    """Opens a database connection where rows behave like Python dictionaries (row['column'])."""
    resolved_path = db_path or DB_PATH
    if _is_postgres(resolved_path):
        import psycopg2
        from psycopg2.extras import RealDictCursor

        return psycopg2.connect(_get_pg_url(), cursor_factory=RealDictCursor)

    conn = sqlite3.connect(resolved_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    """Creates the `leads` and `calls` tables on startup if they do not exist yet."""
    resolved_path = db_path or DB_PATH
    is_pg = _is_postgres(resolved_path)
    # Postgres auto-increment column uses SERIAL; SQLite uses INTEGER PRIMARY KEY AUTOINCREMENT
    pk_col = "SERIAL PRIMARY KEY" if is_pg else "INTEGER PRIMARY KEY AUTOINCREMENT"

    conn = get_connection(resolved_path)
    cursor = conn.cursor()

    # Table 1: Caller / Lead details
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

    # Table 2: Individual call records linked to a lead via `lead_id`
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
    """Inserts a new lead row and returns its generated integer ID."""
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
    # Postgres returns the new ID via RETURNING id; SQLite gives it via cursor.lastrowid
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
    """Inserts a new call record (linked to lead_id) and returns its generated integer ID."""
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
    """Fetches the newest calls joined with basic lead info (name, company, phone) for the dashboard table."""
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
    """Fetches one full call record + all lead fields (used when clicking a row on the dashboard)."""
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
    """Calculates the 4 top KPI cards on the dashboard: counts, hot/warm/cold, average latencies, and language split."""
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

    # Average STT, LLM, and TTS latency across completed calls
    cursor.execute("""
        SELECT AVG(avg_stt_ms) AS avg_stt, AVG(avg_llm_ms) AS avg_llm, AVG(avg_tts_ms) AS avg_tts
        FROM calls WHERE status = 'completed'
    """)
    avg_row = cursor.fetchone()
    avg_stt = avg_row["avg_stt"]
    avg_llm = avg_row["avg_llm"]
    avg_tts = avg_row["avg_tts"]

    # Count how many calls were English vs Hindi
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
    """Deletes selected call records and cleans up any lead rows that no longer belong to any call."""
    unique_ids = list(dict.fromkeys(int(cid) for cid in call_ids))
    if not unique_ids:
        return 0

    resolved_path = db_path or DB_PATH
    is_pg = _is_postgres(resolved_path)
    ph = _placeholder(is_pg)
    placeholders = ", ".join([ph] * len(unique_ids))

    conn = get_connection(resolved_path)
    cursor = conn.cursor()

    # Step 1: Remember which lead IDs were linked to these calls before deleting
    cursor.execute(
        f"SELECT DISTINCT lead_id FROM calls WHERE id IN ({placeholders}) AND lead_id IS NOT NULL",
        tuple(unique_ids),
    )
    lead_ids = [row["lead_id"] for row in cursor.fetchall()]

    # Step 2: Delete the calls
    cursor.execute(f"DELETE FROM calls WHERE id IN ({placeholders})", tuple(unique_ids))
    deleted_count = cursor.rowcount or 0

    # Step 3: Delete orphaned leads (leads that have zero remaining calls)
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
    """Shortcut to delete a single call by ID. Returns True if deleted."""
    return delete_calls([call_id], db_path=db_path) > 0
