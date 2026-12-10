"""
==============================================================================
FILE: server.py — FastAPI Web Server & CRM API
==============================================================================
What this file does (in simple English):
Acts as the "front desk" for VoiceLead:
1. Serves the web pages:
   - `/`          -> Browser caller & phone dialer UI (web/index.html)
   - `/dashboard` -> Analytics & transcript CRM dashboard (web/dashboard.html)
2. Connects callers to the AI:
   - `POST /api/token` -> Gives browser a LiveKit room token & dispatches Asha
   - `POST /api/dial`  -> Places a real outbound phone call via Vobiz SIP
3. Manages call records in the database (PostgreSQL or SQLite):
   - `POST /api/calls`             -> Saves a finished call (protected by X-API-Key)
   - `GET /api/calls`              -> Lists recent calls for the dashboard
   - `GET /api/calls/{id}`         -> Fetches one full call + transcript
   - `DELETE /api/calls/{id}`      -> Deletes a call record
   - `POST /api/calls/bulk-delete` -> Deletes multiple selected calls
   - `GET /api/stats`              -> Returns KPI counts & average latency
==============================================================================
"""

import json
import uuid
import logging
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, Header, HTTPException, Depends, status, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx
from livekit.api import AccessToken, VideoGrants, LiveKitAPI, CreateAgentDispatchRequest

import config
import db
import make_call

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("voicelead-server")

# Step 1: Create `leads` and `calls` tables on server startup if they don't exist yet
db.init_db()

app = FastAPI(title="VoiceLead CRM & Agent Server", version="1.0.0")
security = HTTPBasic()

# Step 2: Allow browser pages to call our API endpoints smoothly (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def verify_dashboard_auth(credentials: HTTPBasicCredentials = Depends(security)):
    """Optional HTTP Basic Auth helper if you ever want to password-protect /dashboard."""
    if credentials.password != config.DASHBOARD_PASSWORD:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


# ------------------------------------------------------------------------------
# Step 3: Pydantic Request Schemas (automatically validate incoming JSON data)
# ------------------------------------------------------------------------------

class TokenRequest(BaseModel):
    language: str = Field(default="en", description="Conversation language (en or hi)")


class DialRequest(BaseModel):
    phone: str = Field(..., description="Phone number to dial (e.g. +919926189005 or 10-digit mobile)")
    language: str = Field(default="hi", description="Conversation language (en or hi)")


class LeadDetails(BaseModel):
    name: Optional[str] = ""
    company: Optional[str] = ""
    phone: Optional[str] = ""
    equipment_interest: Optional[str] = ""
    quantity: Optional[str] = ""
    timeline: Optional[str] = ""
    budget_range: Optional[str] = ""
    language: Optional[str] = "en"


class SaveCallRequest(BaseModel):
    lead: Optional[LeadDetails] = None
    room_name: Optional[str] = ""
    channel: Optional[str] = "web"
    language: Optional[str] = "en"
    duration_seconds: Optional[int] = 0
    transcript: Optional[str] = Field(default="", max_length=50000)
    summary: Optional[str] = ""
    score: Optional[int] = 0
    label: Optional[str] = "unknown"
    avg_stt_ms: Optional[float] = 0.0
    avg_llm_ms: Optional[float] = 0.0
    avg_tts_ms: Optional[float] = 0.0
    status: Optional[str] = "completed"


class BulkDeleteRequest(BaseModel):
    call_ids: List[int] = Field(..., min_length=1, description="List of call IDs to delete")


# ------------------------------------------------------------------------------
# Step 4: Health Check & Web Page Routes
# ------------------------------------------------------------------------------

@app.get("/health")
def health():
    """Simple uptime check used by Railway and Docker to confirm the server is alive."""
    return {"status": "ok"}


@app.get("/")
def get_index():
    """Serves the main caller page (Talk in Browser / Call a Phone)."""
    return FileResponse("web/index.html")


@app.get("/dashboard")
def get_dashboard():
    """Serves the marketing analytics dashboard (open without login for easy live demos)."""
    return FileResponse("web/dashboard.html")


# ------------------------------------------------------------------------------
# Step 5: Voice Session & Phone Dialing Routes
# ------------------------------------------------------------------------------

@app.post("/api/token")
async def create_token(body: TokenRequest):
    """Creates a fresh LiveKit room token for the browser and dispatches Asha into that room."""
    lang = body.language if body.language in ("en", "hi") else config.DEFAULT_LANGUAGE
    room_name = f"voicelead-{uuid.uuid4().hex[:8]}"
    participant_identity = f"lead-{uuid.uuid4().hex[:6]}"

    # 1. Create a signed JWT token allowing the browser user to join ONLY this room
    token = (
        AccessToken(config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET)
        .with_identity(participant_identity)
        .with_name("Caller")
        .with_grants(VideoGrants(room_join=True, room=room_name))
        .to_jwt()
    )

    # 2. Tell LiveKit Cloud to send `voicelead-agent` into the same room with language metadata
    try:
        api = LiveKitAPI(config.LIVEKIT_URL, config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET)
        meta = json.dumps({"language": lang, "channel": "web"})
        req = CreateAgentDispatchRequest(agent_name=config.AGENT_NAME, room=room_name, metadata=meta)
        await api.agent_dispatch.create_dispatch(req)
        await api.aclose()
        logger.info(f"Dispatched agent to room: {room_name} with lang={lang}")
    except Exception as e:
        logger.error(f"Error dispatching agent to LiveKit: {e}")

    return {
        "url": config.LIVEKIT_URL,
        "token": token,
        "room": room_name,
        "language": lang,
    }


@app.post("/api/dial")
async def dial_phone_endpoint(body: DialRequest):
    """Places an outbound SIP phone call via LiveKit + Vobiz and connects Asha."""
    try:
        return await make_call.dial_outbound(body.phone, body.language)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))
    except Exception as e:
        logger.error(f"Error placing outbound call: {e}")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Call failed: {e}")


# ------------------------------------------------------------------------------
# Step 6: CRM Database Read / Write / Delete Endpoints
# ------------------------------------------------------------------------------

@app.post("/api/calls")
async def save_call_endpoint(payload: SaveCallRequest, x_api_key: Optional[str] = Header(None)):
    """Saves a completed call's lead details, transcript, and metrics. Requires X-API-Key."""
    if x_api_key != config.CRM_API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")

    # Save the lead row first so we get a `lead_id` to link to the call
    lead_data = payload.lead.model_dump() if payload.lead else {}
    lead_data["score"] = payload.score
    lead_data["label"] = payload.label
    lead_data["language"] = payload.language

    lead_id = db.save_lead(lead_data)

    # Save the call row linked to `lead_id`
    call_dict = payload.model_dump()
    call_dict["lead_id"] = lead_id
    call_id = db.save_call(call_dict)

    # Optional: forward the call record to an external CRM webhook (e.g. HubSpot/Zapier)
    if config.CRM_WEBHOOK_URL:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                await client.post(config.CRM_WEBHOOK_URL, json=call_dict)
        except Exception as err:
            logger.warning(f"Failed to post to external webhook: {err}")

    return {"status": "saved", "call_id": call_id, "lead_id": lead_id}


@app.get("/api/calls")
def list_calls_endpoint(limit: int = 50):
    """Returns the most recent calls for the dashboard table."""
    return db.list_calls(limit=limit)


@app.get("/api/calls/{call_id}")
def get_call_endpoint(call_id: int):
    """Returns full lead details, summary, latencies, and transcript for one call."""
    record = db.get_call(call_id)
    if not record:
        raise HTTPException(status_code=404, detail="Call record not found")
    return record


@app.delete("/api/calls/{call_id}")
def delete_call_endpoint(call_id: int):
    """Deletes one call record (and removes its lead row if no other calls use it)."""
    deleted = db.delete_call(call_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Call record not found")
    return {"status": "deleted", "call_id": call_id}


@app.post("/api/calls/bulk-delete")
def bulk_delete_calls_endpoint(body: BulkDeleteRequest):
    """Deletes multiple selected call records at once from the dashboard."""
    deleted_count = db.delete_calls(body.call_ids)
    return {"status": "deleted", "deleted_count": deleted_count}


@app.get("/api/stats")
def get_stats_endpoint():
    """Returns top-level KPI metrics (total calls, hot leads, avg latency, EN/HI count)."""
    return db.get_stats()
