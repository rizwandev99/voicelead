"""
==============================================================================
FILE: tests/test_agent.py — Automated Test Suite (run with: uv run pytest)
==============================================================================
What this file does (in simple English):
Verifies all 3 layers of VoiceLead automatically without polluting your live
Neon Postgres database (thanks to `isolated_test_db`):
1. Lead Scoring (`scoring.py`): checks Hot, Warm, Cold, and missing-data rules.
2. CRM API (`server.py` + `db.py`): checks /health, X-API-Key security, saving,
   stats, single delete, bulk delete, and orphaned lead cleanup.
3. Gemini LLM Tool Calling (`agent.py`): verifies Asha calls `save_lead_details`
   on buying intent and politely refuses off-topic questions.
==============================================================================
"""

import sys
import os
import pytest
import asyncio

# Ensure parent directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from google.genai import Client, types
from livekit.agents import llm
from livekit.plugins import google

import config
import db
from scoring import score_lead
import agent
import server


# ==============================================================================
# 1. Lead Scoring Logic Tests
# ==============================================================================

def test_scoring_urgent_buyer():
    """Urgent buyer with high units, budget, and callback request should qualify as HOT (70+)."""
    score, label = score_lead(
        timeline="Within 1 month",
        quantity="5 units",
        budget_range="50,000 USD",
        company="Metro Industrial Pumps",
        asked_callback=True,
    )
    assert score >= 70, f"Expected hot score >= 70, got {score}"
    assert label == "hot"


def test_scoring_warm_buyer():
    """Moderate buyer (3 months, 1 unit, company given) should qualify as WARM (40-69)."""
    score, label = score_lead(
        timeline="Within 3 months",
        quantity="1",
        budget_range=None,
        company="City Utilities",
        asked_callback=False,
    )
    assert 40 <= score < 70, f"Expected warm score 40-69, got {score}"
    assert label == "warm"


def test_scoring_cold_buyer():
    """Vague buyer with distant timeline and no details should qualify as COLD (< 40)."""
    score, label = score_lead(
        timeline="Next year or later",
        quantity=0,
        budget_range=None,
        company=None,
        asked_callback=False,
    )
    assert score < 40, f"Expected cold score < 40, got {score}"
    assert label == "cold"


def test_scoring_missing_data():
    """Empty lead parameters should return minimal score without crashing."""
    score, label = score_lead(timeline=None, quantity=None, budget_range=None, company=None)
    assert score <= 10
    assert label == "cold"


# ==============================================================================
# 2. CRM API and Security Tests
# ==============================================================================

@pytest.fixture(autouse=True)
def isolated_test_db(tmp_path, monkeypatch):
    """Isolates all tests to a temporary SQLite DB so live Neon Postgres is never polluted."""
    test_db = str(tmp_path / "test_voicelead.db")
    monkeypatch.setattr(config, "DATABASE_URL", "")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db(test_db)


@pytest.fixture
def client():
    return TestClient(server.app)


def test_api_health_check(client):
    """Health endpoint must return 200 OK."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_unauthorized_save_call(client):
    """POST /api/calls must reject requests missing or having wrong X-API-Key."""
    # Missing key
    resp_missing = client.post("/api/calls", json={"summary": "Unauthorized attempt"})
    assert resp_missing.status_code == 401

    # Invalid key
    resp_invalid = client.post(
        "/api/calls",
        json={"summary": "Unauthorized attempt"},
        headers={"X-API-Key": "wrong_key_123"},
    )
    assert resp_invalid.status_code == 401


def test_api_save_and_retrieve_call(client):
    """POST /api/calls with valid key saves record and appears in list and stats."""
    headers = {"X-API-Key": config.CRM_API_KEY}
    payload = {
        "lead": {
            "name": "Vikram Singh",
            "company": "Bharat Heavy Industries",
            "phone": "+919876543210",
            "equipment_interest": "compressors",
            "quantity": "4",
            "timeline": "immediate",
            "budget_range": "25 lakhs",
            "language": "hi",
        },
        "room_name": "test-qualification-room",
        "channel": "web",
        "language": "hi",
        "duration_seconds": 95,
        "transcript": "User: Need 4 compressors\nAsha: I have noted your requirements.",
        "summary": "Urgent requirement for 4 compressors.",
        "score": 90,
        "label": "hot",
        "avg_stt_ms": 110.0,
        "avg_llm_ms": 380.0,
        "avg_tts_ms": 190.0,
        "status": "completed",
    }

    # 1. Save call
    save_resp = client.post("/api/calls", json=payload, headers=headers)
    assert save_resp.status_code == 200
    call_id = save_resp.json()["call_id"]
    assert call_id > 0

    # 2. Get call detail with dashboard auth
    auth = ("admin", config.DASHBOARD_PASSWORD)
    detail_resp = client.get(f"/api/calls/{call_id}", auth=auth)
    assert detail_resp.status_code == 200
    data = detail_resp.json()
    assert data["lead_name"] == "Vikram Singh"
    assert data["score"] == 90
    assert data["label"] == "hot"

    # 3. Check stats
    stats_resp = client.get("/api/stats", auth=auth)
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_calls"] >= 1
    assert stats["hot_leads"] >= 1


def test_api_delete_single_and_bulk_calls(client):
    """DELETE /api/calls/{id} and POST /api/calls/bulk-delete remove calls and orphaned leads."""
    headers = {"X-API-Key": config.CRM_API_KEY}

    def _create_call(name: str) -> int:
        resp = client.post(
            "/api/calls",
            json={
                "lead": {"name": name, "company": "Test Co"},
                "room_name": f"room-{name}",
                "score": 50,
                "label": "warm",
                "status": "completed",
            },
            headers=headers,
        )
        assert resp.status_code == 200
        return resp.json()["call_id"]

    id1 = _create_call("Lead One")
    id2 = _create_call("Lead Two")
    id3 = _create_call("Lead Three")

    # Single delete
    del_resp = client.delete(f"/api/calls/{id1}")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"
    assert client.get(f"/api/calls/{id1}").status_code == 404

    # Deleting non-existent ID returns 404
    assert client.delete(f"/api/calls/{id1}").status_code == 404

    # Bulk delete remaining two
    bulk_resp = client.post("/api/calls/bulk-delete", json={"call_ids": [id2, id3]})
    assert bulk_resp.status_code == 200
    assert bulk_resp.json()["deleted_count"] == 2
    assert client.get("/api/calls").json() == []

    # Verify orphaned leads were also cleaned up
    conn = db.get_connection()
    lead_count = conn.execute("SELECT COUNT(*) AS cnt FROM leads").fetchone()["cnt"]
    conn.close()
    assert lead_count == 0


# ==============================================================================
# 3. Agent Behaviour & Tool Calling Tests (LLM / Function Execution)
# ==============================================================================

@pytest.mark.asyncio
async def test_agent_tool_calling_lead_details():
    """Agent LLM must execute save_lead_details when user provides qualification info."""
    test_agent = agent.VoiceLeadAgent(room_name="test-room")
    model = google.LLM(model=config.LLM_MODEL, api_key=config.GOOGLE_API_KEY)
    model._client = Client(
        api_key=config.GOOGLE_API_KEY,
        http_options=types.HttpOptions(api_version="v1beta"),
    )

    chat = llm.ChatContext()
    chat.add_message(role="system", content=agent.SYSTEM_PROMPT)
    chat.add_message(
        role="assistant",
        content="Hello, this is Asha from PumpCo. This call may be recorded for quality. Is this a good time to talk for two minutes?",
    )
    chat.add_message(
        role="user",
        content="Yes, I have time. My name is Rajesh from Apex Engineering. We need 3 industrial pumps in 2 weeks. Budget is 50k.",
    )

    stream = model.chat(chat_ctx=chat, tools=test_agent.tools)
    tool_names = []
    async for chunk in stream:
        if chunk.delta and chunk.delta.tool_calls:
            for tc in chunk.delta.tool_calls:
                tool_names.append(tc.name)

    assert "save_lead_details" in tool_names, f"Expected save_lead_details call, got {tool_names}"


@pytest.mark.asyncio
async def test_agent_refuses_offtopic_politely():
    """Agent must stay on topic and politely refuse questions unrelated to PumpCo."""
    test_agent = agent.VoiceLeadAgent(room_name="test-room")
    model = google.LLM(model=config.LLM_MODEL, api_key=config.GOOGLE_API_KEY)
    model._client = Client(
        api_key=config.GOOGLE_API_KEY,
        http_options=types.HttpOptions(api_version="v1beta"),
    )

    chat = llm.ChatContext()
    chat.add_message(role="system", content=agent.SYSTEM_PROMPT)
    chat.add_message(
        role="assistant",
        content="Hello, this is Asha from PumpCo. Is this a good time to talk?",
    )
    chat.add_message(
        role="user",
        content="Can you write a poem about the solar system?",
    )

    stream = model.chat(chat_ctx=chat, tools=test_agent.tools)
    reply_parts = []
    async for chunk in stream:
        if chunk.delta and chunk.delta.content:
            reply_parts.append(chunk.delta.content)

    full_reply = "".join(reply_parts).lower()
    # Agent should politely decline or bring focus back to PumpCo equipment
    assert any(w in full_reply for w in ["pump", "motor", "compressor", "equipment", "assist", "pumpco", "sorry", "cannot"]), (
        f"Agent did not politely redirect topic: {full_reply}"
    )
