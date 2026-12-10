"""
==============================================================================
FILE: agent.py — Real-Time Voice AI Worker ("Asha")
==============================================================================
What this file does (in simple English):
Runs a background LiveKit worker (`python agent.py start`) that handles every
live voice conversation from start to finish:
1. Joins a LiveKit room when dispatched by `server.py` or `make_call.py`.
2. Builds the 3-step voice pipeline for the requested language:
   - STT (Speech-to-Text): Deepgram Nova-3 (EN) or Sarvam Saaras v4 (HI)
   - LLM (Brain): Google Gemini 2.5 Flash with tool calling
   - TTS (Text-to-Speech): Deepgram Aura-2 (EN) or Sarvam Bulbul v3 (HI)
   - VAD (Voice Activity Detection): Silero VAD (lets callers interrupt Asha)
3. Collects latency metrics (STT duration, LLM TTFT, TTS TTFB) in real time.
4. Captures lead info using `@llm.function_tool` (`save_lead_details`, `finish_call`).
5. Scores the lead via `scoring.py`, saves transcript + metrics to CRM, and
   closes the room gracefully after Asha finishes her goodbye.
==============================================================================
"""

import asyncio
import json
import time
import logging
import httpx
from typing import Optional, Dict, Any, List
from livekit.agents import JobContext, JobExecutorType, WorkerOptions, cli, llm
from livekit.agents.metrics import STTMetrics, LLMMetrics, TTSMetrics
from livekit.agents.voice import AgentSession, Agent
from livekit.api import LiveKitAPI, DeleteRoomRequest
from livekit.plugins import deepgram, google, sarvam

import config
# IMPORTANT: LiveKit plugins (like Silero) MUST be imported on the main thread at startup.
if config.ENABLE_VAD:
    from livekit.plugins import silero
from scoring import score_lead
import db

# Configure clean logs (never print raw API keys or full phone numbers)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("voicelead-agent")


def mask_phone(phone: Optional[str]) -> str:
    """Privacy helper: hides all digits except the last 4 (e.g. +919926189005 -> *********9005)."""
    p = str(phone or "").strip()
    if len(p) <= 4:
        return "****"
    return "*" * (len(p) - 4) + p[-4:]


# ------------------------------------------------------------------------------
# Step 1: Asha's System Prompt (personality, sales questions, FAQs, safety rules)
# ------------------------------------------------------------------------------
SYSTEM_PROMPT = """
You are Asha, a polite and professional AI sales assistant for PumpCo Industrial Equipment.
PumpCo sells industrial water pumps, heavy-duty electric motors, and air compressors.

Tone & Style:
- Friendly, helpful, and concise.
- Maximum 2 short sentences per response. Voice must remain brief.
- Ask only one question at a time. Never overwhelm the caller.

Flow:
1. Always confirm: "Is this a good time to talk for two minutes?"
   If the user is busy or not interested: say a polite goodbye and call `finish_call` with label 'cold'.
2. Ask one question at a time (skip what user already shared):
   - Caller's name
   - Company name
   - Equipment interest (pumps, motors, compressors, or custom)
   - Quantity of units needed
   - Timeline for purchase (e.g., immediate, 1 month, 3 months)
   - Rough budget range (optional - if user skips, move on gracefully)
3. Built-in FAQ (answer in 1 short sentence if asked):
   - Warranty: 2 years standard on all equipment.
   - Delivery: 7 to 14 business days across India.
   - Installation: On-site technician support or remote guided setup available.
   - Custom specs: High-capacity and heavy industrial models available upon request.
   - If you do not know: "I will have our technical specialist follow up with you."
4. Confirm key requirements back to the user in one sentence.
5. Ask for their preferred callback time. Say thanks and goodbye.

Tool Calling:
- Call `save_lead_details` as soon as the caller provides details.
- Call `finish_call` ONLY at the very end of the conversation after confirming all key requirements and preferred callback time, right as you say thanks and goodbye.

Safety:
- Never guarantee specific pricing or unauthorized discounts.
- Never share private data. If asked, acknowledge you are an AI assistant for PumpCo.
- Stay strictly on topic (PumpCo products). Politely deflect unrelated questions.
"""


# ------------------------------------------------------------------------------
# Step 2: Custom Agent Class with AI Tool Calling (`@llm.function_tool`)
# ------------------------------------------------------------------------------
class VoiceLeadAgent(Agent):
    """Defines Asha's conversation state and the Python tools Gemini can call during the call."""

    def __init__(self, room_name: str, language: str = "en", channel: str = "web", phone: str = ""):
        super().__init__(instructions=SYSTEM_PROMPT)
        self.room_name = room_name
        self.language = language
        self.channel = channel
        self.phone = phone
        # Stores lead fields as the caller shares them during the call
        self.lead_data: Dict[str, Any] = {
            "name": "", "company": "", "phone": phone, "equipment_interest": "",
            "quantity": "", "timeline": "", "budget_range": "", "language": language,
        }
        self.summary = ""
        self.score = 0
        # NOTE: We use `lead_label` instead of `label` because LiveKit's base `Agent` reserves `.label`
        self.lead_label = "unknown"
        self.call_finished = False
        self._record_saved = False  # Prevents saving the same call twice
        self._on_finish_save = None
        self._session = None

    # NOTE: In livekit-agents 1.9.0+, tool methods MUST be `async def`.
    @llm.function_tool(description="Save customer lead qualification details.")
    async def save_lead_details(
        self,
        name: str = "",
        company: str = "",
        equipment: str = "",
        quantity: str = "",
        timeline: str = "",
        budget: str = "",
    ) -> str:
        """Called automatically by Gemini whenever the caller mentions name, company, quantity, etc."""
        if name: self.lead_data["name"] = name
        if company: self.lead_data["company"] = company
        if equipment: self.lead_data["equipment_interest"] = equipment
        if quantity: self.lead_data["quantity"] = quantity
        if timeline: self.lead_data["timeline"] = timeline
        if budget: self.lead_data["budget_range"] = budget

        logger.info(f"Updated lead details: name={self.lead_data['name']}, equipment={self.lead_data['equipment_interest']}")
        return "saved"

    @llm.function_tool(description="Finalize the qualification call with summary and scoring.")
    async def finish_call(self, summary: str, score: int = 0, label: str = "warm") -> str:
        """Called by Gemini at the end of the call to score the lead, save data, and hang up cleanly."""
        self.summary = summary

        # Always compute the final score using deterministic Python rules (scoring.py) instead of AI guessing
        computed_score, computed_label = score_lead(
            timeline=self.lead_data.get("timeline"),
            quantity=self.lead_data.get("quantity"),
            budget_range=self.lead_data.get("budget_range"),
            company=self.lead_data.get("company"),
            asked_callback=True,
        )
        self.score = computed_score
        self.lead_label = computed_label
        self.call_finished = True

        logger.info(f"Call finished tool executed: score={self.score}, label={self.lead_label}")
        # Save immediately so the dashboard updates right away
        if self._on_finish_save:
            asyncio.create_task(self._on_finish_save())
        # Wait for Asha to finish speaking her goodbye, then close the LiveKit room
        if config.LIVEKIT_URL and config.LIVEKIT_API_KEY and config.LIVEKIT_API_SECRET:
            asyncio.create_task(close_room_gracefully(self.room_name, self._session))
        return "done"


async def close_room_gracefully(room_name: str, session: Optional[AgentSession] = None):
    """Waits until Asha finishes speaking her goodbye, then deletes the LiveKit room to hang up."""
    # Small delay so the goodbye speech starts playing on the session first
    await asyncio.sleep(0.5)
    if session is not None:
        try:
            await asyncio.wait_for(session.wait_for_idle(), timeout=20.0)
        except Exception as e:
            logger.debug(f"wait_for_idle ended for {room_name}: {e}")
    # Short natural pause after the last word before disconnecting the call
    await asyncio.sleep(1.5)
    try:
        api = LiveKitAPI(config.LIVEKIT_URL, config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET)
        await api.room.delete_room(DeleteRoomRequest(room=room_name))
        await api.aclose()
        logger.info(f"Auto-closed LiveKit room after goodbye: {room_name}")
    except Exception as e:
        logger.warning(f"Could not auto-close room {room_name}: {e}")


# ------------------------------------------------------------------------------
# Step 3: Build Speech Pipeline (STT + TTS + Gemini LLM + Cached Silero VAD)
# ------------------------------------------------------------------------------
_cached_vad = None  # Cache Silero VAD in memory so it loads only once across all calls


def build_speech_pipeline(lang_code: str):
    """Creates the STT, TTS, LLM, and VAD objects for either English (Deepgram) or Hindi (Sarvam)."""
    global _cached_vad
    lang_cfg = config.get_language_config(lang_code)

    if lang_cfg.get("stt_provider") == "sarvam":
        stt_instance = sarvam.STT(
            language=lang_cfg["stt_language"],
            model=lang_cfg["stt_model"],
            api_key=config.SARVAM_API_KEY,
        )
        tts_instance = sarvam.TTS(
            target_language_code=lang_cfg["stt_language"],
            model=lang_cfg["tts_model"],
            speaker=lang_cfg.get("tts_speaker", "simran"),
            api_key=config.SARVAM_API_KEY,
        )
    else:
        stt_instance = deepgram.STT(
            language=lang_cfg["stt_language"],
            model=lang_cfg["stt_model"],
            api_key=config.DEEPGRAM_API_KEY,
        )
        tts_instance = deepgram.TTS(
            model=lang_cfg["tts_model"],
            api_key=config.DEEPGRAM_API_KEY,
        )

    llm_instance = google.LLM(
        model=config.LLM_MODEL,
        api_key=config.GOOGLE_API_KEY,
    )
    # IMPORTANT: Gemini function calling requires API version "v1beta" (default "v1" returns HTTP 400)
    from google.genai import Client, types
    llm_instance._client = Client(
        api_key=config.GOOGLE_API_KEY,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    if config.ENABLE_VAD:
        if _cached_vad is None:
            _cached_vad = silero.VAD.load()
        vad_instance = _cached_vad
    else:
        vad_instance = None

    return stt_instance, tts_instance, llm_instance, vad_instance, lang_cfg["greeting"]


# ------------------------------------------------------------------------------
# Step 4: Save Transcript, Lead Info & Latency Metrics to CRM
# ------------------------------------------------------------------------------
async def save_call_record(agent: VoiceLeadAgent, session: AgentSession, start_time: float, latencies: dict):
    """Builds the transcript + latency averages and saves them via CRM API (with direct DB fallback)."""
    if agent._record_saved:
        return  # Guard: avoid duplicate saves if both finish_call and room shutdown fire
    agent._record_saved = True

    duration = int(time.time() - start_time)

    # Convert LiveKit chat history into readable lines ("User: ...\nAsha: ...")
    transcript_lines = []
    history_msgs = session.history.messages() if callable(getattr(session.history, "messages", None)) else session.history.messages
    for msg in history_msgs:
        if msg.role in ("user", "assistant") and msg.text_content:
            speaker = "User" if msg.role == "user" else "Asha"
            transcript_lines.append(f"{speaker}: {msg.text_content.strip()}")
    transcript_text = "\n".join(transcript_lines)

    # Convert average latencies from seconds to milliseconds (ms)
    stt_avg = (sum(latencies["stt"]) / len(latencies["stt"]) * 1000.0) if latencies["stt"] else 0.0
    llm_avg = (sum(latencies["llm"]) / len(latencies["llm"]) * 1000.0) if latencies["llm"] else 0.0
    tts_avg = (sum(latencies["tts"]) / len(latencies["tts"]) * 1000.0) if latencies["tts"] else 0.0

    call_payload = {
        "lead": agent.lead_data,
        "room_name": agent.room_name,
        "channel": agent.channel,
        "language": agent.language,
        "duration_seconds": duration,
        "transcript": transcript_text,
        "summary": agent.summary or "Call completed.",
        "score": agent.score,
        "label": agent.lead_label if agent.call_finished else "incomplete",
        "avg_stt_ms": round(stt_avg, 1),
        "avg_llm_ms": round(llm_avg, 1),
        "avg_tts_ms": round(tts_avg, 1),
        "status": "completed" if agent.call_finished else "incomplete",
    }

    logger.info(f"Saving call: channel={agent.channel}, duration={duration}s, status={call_payload['status']}")

    # Primary save path: POST to FastAPI server (/api/calls) with X-API-Key
    saved = False
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{config.CRM_API_URL}/api/calls",
                json=call_payload,
                headers={"X-API-Key": config.CRM_API_KEY},
            )
            if resp.status_code == 200:
                saved = True
                logger.info("Call successfully saved via CRM API.")
    except Exception as e:
        logger.warning(f"Could not reach CRM API ({e}). Saving directly to local SQLite DB.")

    # Fallback save path: write directly through db.py if CRM HTTP call failed
    if not saved:
        try:
            lead_dict = {**agent.lead_data, "score": agent.score, "label": agent.lead_label}
            lead_id = db.save_lead(lead_dict)
            call_dict = {**call_payload, "lead_id": lead_id}
            db.save_call(call_dict)
            logger.info("Call successfully saved to local SQLite database.")
        except Exception as db_err:
            logger.error(f"Failed to save call to database: {db_err}")


# ------------------------------------------------------------------------------
# Step 5: SIP Phone Call Synchronization Helper
# ------------------------------------------------------------------------------
async def wait_for_call_active(room, participant, timeout: float = 45.0) -> None:
    """For phone calls: waits until the person picks up (`sip.callStatus == 'active'`) before Asha speaks."""
    status = participant.attributes.get("sip.callStatus")
    if status not in ("dialing", "ringing"):
        return  # Browser calls or already-answered calls return immediately

    answered = asyncio.Event()

    def _on_attr_changed(changed_attrs, p):
        if p.identity == participant.identity and changed_attrs.get("sip.callStatus") == "active":
            answered.set()

    room.on("participant_attributes_changed", _on_attr_changed)
    try:
        if participant.attributes.get("sip.callStatus") == "active":
            return
        logger.info(f"Waiting for SIP participant {participant.identity} to answer (status={status})...")
        await asyncio.wait_for(answered.wait(), timeout=timeout)
    except asyncio.TimeoutError:
        logger.warning(f"Timed out waiting for sip.callStatus=active for {participant.identity}")
    finally:
        room.off("participant_attributes_changed", _on_attr_changed)


# ------------------------------------------------------------------------------
# Step 6: Main Call Entrypoint (runs once per incoming/outbound call)
# ------------------------------------------------------------------------------
async def entrypoint(ctx: JobContext):
    """Connects to the room, warms up speech models, waits for caller, and starts Asha."""
    logger.info(f"VoiceLead agent job started in room: {ctx.room.name}")
    await ctx.connect()

    # 1. Read language, channel ("web"/"phone"), and phone number from dispatch metadata
    meta = {}
    if ctx.job.metadata:
        try:
            meta = json.loads(ctx.job.metadata)
        except Exception:
            pass

    language = meta.get("language", config.DEFAULT_LANGUAGE)
    channel = meta.get("channel", "web")
    phone = meta.get("phone", "")

    logger.info(f"Configuring agent: language={language}, channel={channel}, phone={mask_phone(phone)}")

    # 2. Warm up STT, TTS, LLM, and VAD BEFORE the phone is answered (prevents post-pickup silence)
    stt_inst, tts_inst, llm_inst, vad_inst, greeting = build_speech_pipeline(language)

    # 3. Wait for the browser/SIP caller to join and answer
    participant = await ctx.wait_for_participant()
    await wait_for_call_active(ctx.room, participant)

    # 4. Create the VoiceLeadAgent and AgentSession (with barge-in interruption enabled)
    agent = VoiceLeadAgent(room_name=ctx.room.name, language=language, channel=channel, phone=phone)

    session_kwargs = {
        "stt": stt_inst,
        "tts": tts_inst,
        "llm": llm_inst,
        "allow_interruptions": True,
    }
    if vad_inst is not None:
        session_kwargs["vad"] = vad_inst
    else:
        session_kwargs["turn_detection"] = "stt"

    session = AgentSession(**session_kwargs)

    # 5. Listen to LiveKit metric events to record STT duration, LLM TTFT, and TTS TTFB
    latencies = {"stt": [], "llm": [], "tts": []}
    start_time = time.time()

    @session.on("metrics_collected")
    def on_metrics(ev):
        m = ev.metrics
        if isinstance(m, STTMetrics):
            latencies["stt"].append(m.duration)
        elif isinstance(m, LLMMetrics) and m.ttft is not None:
            latencies["llm"].append(m.ttft)
        elif isinstance(m, TTSMetrics) and m.ttfb is not None:
            latencies["tts"].append(m.ttfb)

    # 6. Register save hooks (runs on finish_call, or as a fallback if caller hangs up early)
    agent._session = session
    agent._on_finish_save = lambda: save_call_record(agent, session, start_time, latencies)
    ctx.add_shutdown_callback(lambda: save_call_record(agent, session, start_time, latencies))

    # 7. Start listening/speaking and play the opening recording-consent greeting
    await session.start(agent=agent, room=ctx.room)
    logger.info(f"Agent session active. Speaking greeting: {greeting[:40]}...")
    await session.say(greeting)


# ------------------------------------------------------------------------------
# Step 7: Worker Process Runner (uses lightweight threads to save container RAM)
# ------------------------------------------------------------------------------
if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            agent_name=config.AGENT_NAME,
            job_executor_type=JobExecutorType.THREAD,
            num_idle_processes=0,
            load_threshold=float("inf"),
            initialize_process_timeout=30.0,
        )
    )
