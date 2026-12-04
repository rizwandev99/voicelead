---
title: VoiceLead
emoji: 🎙️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 8000
pinned: false
---

# VoiceLead – Hindi & English Voice AI Lead-Qualification Agent

> A production-style, low-latency conversational Voice AI agent built for **PumpCo Industrial Equipment** (industrial pumps, motors, and compressors). Evaluates prospective buyers via web browser or telephone, scores lead intent (Hot / Warm / Cold), logs full transcripts, and surfaces latency performance on a live marketing dashboard.

---

## Architecture

```
 Browser (index.html)                    Phone (Twilio / any SIP provider)
        |  WebRTC                               |  SIP
        v                                       v
 +-------------------- LiveKit Cloud (room) --------------------+
                                |
                                v
                      agent.py  (Voice Agent worker)
        mic audio -> [VAD: Silero] -> [STT: Sarvam or Deepgram]
                                   -> [LLM: Gemini 2.5 Flash + tools]
                                   -> [TTS: Sarvam or Deepgram] -> speaker
                                |
              tools: save_lead_details(), finish_call()
                                |
                                v  HTTP (X-API-Key)
                  server.py (FastAPI)  <-->  SQLite (voicelead.db)
                      |       |
                      |       +--> /dashboard (dashboard.html)
                      +--> /api/token  (gives browser a LiveKit token)
```

---

## Features

- **Real-Time Voice Conversation:** Low-latency conversational loop with full barge-in / interruption support using Silero Voice Activity Detection.
- **Bilingual & Hinglish Support:** Deepgram Nova-3 + Aura for English; Sarvam Saaras + Bulbul for Hindi and mixed Hinglish.
- **Dynamic Tool Calling:** Extracts lead details (name, company, equipment, quantity, timeline, budget) directly through structured LLM tool execution.
- **Rule-Based Lead Scoring:** Generates a deterministic qualification score (0–100) and priority badge (`Hot` / `Warm` / `Cold`).
- **Embedded CRM & Analytics:** SQLite database with REST endpoints (`/api/calls`, `/api/stats`) and live auto-refreshing dashboard.
- **Latency Breakdown:** Tracks Speech-to-Text (STT), Language Model TTFT (Time-to-First-Token), and Text-to-Speech TTFB (Time-to-First-Byte) metrics per call.
- **Telephony Ready:** Outbound SIP dialing script (`make_call.py`) and pre-configured inbound SIP configurations.
- **Security & Privacy:** HTTP Basic auth on dashboard, API key authorization for write APIs, masked phone numbers in logs, and non-root Docker execution.

---

## Quick Start (5 Steps)

### 1. Clone repository & install dependencies
```bash
git clone <repo-url>
cd evolvworks
pip install -r requirements.txt
```

### 2. Configure environment
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```

### 3. Run the FastAPI Backend & CRM
```bash
uvicorn server:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Start the Voice Agent Worker
In a second terminal:
```bash
python agent.py dev
```

### 5. Open Web App
- **Voice Caller:** [http://localhost:8000](http://localhost:8000)
- **Marketing Dashboard:** [http://localhost:8000/dashboard](http://localhost:8000/dashboard) *(Login: user `admin`, password from `DASHBOARD_PASSWORD` in `.env`)*

---

## How the Voice Pipeline Works

1. **Audio Ingest & VAD:** The user speaks into the microphone (WebRTC stream). Silero VAD monitors incoming audio packets to identify when speech starts and stops.
2. **Speech Recognition (STT):**
   - **English:** Streamed to Deepgram Nova-3 for sub-150ms transcription.
   - **Hindi / Hinglish:** Streamed to Sarvam AI Saaras model.
3. **Reasoning & Tool Execution (LLM):**
   - Transcripts are fed to Google Gemini 2.5 Flash.
   - When the caller provides requirements, the LLM triggers `save_lead_details`.
   - When the conversation wraps up, the LLM calls `finish_call`.
4. **Speech Synthesis (TTS):**
   - The LLM's response tokens stream directly into Deepgram Aura (English) or Sarvam Bulbul (Hindi), playing audio to the caller with minimal delay.
5. **Barge-in / Interruption:**
   - If the caller speaks while the agent is talking, Silero VAD immediately cuts off agent audio playback, halts LLM generation, and listens to the caller.

---

## Lead Scoring Rules

Scoring is computed according to PRD Section 9:
- **Timeline:** Within 1 month (+40 points) | Within 3 months (+25 points) | Later/unspecified (+5 points)
- **Quantity:** 2 or more units (+20 points) | 1 unit (+10 points)
- **Budget Shared:** Customer provides an estimated budget (+20 points)
- **Company Name:** Customer represents a business (+10 points)
- **Callback Requested:** Customer expresses high interest (+10 points)

**Labels:**
- **Hot (70–100):** High urgency, multiple units, budget identified.
- **Warm (40–69):** Moderate timeline or single unit.
- **Cold (Below 40):** Ambivalent, distant timeline, or not interested.

---

## Latency Metrics & Performance Target

Voice latency is defined as the time between when the caller finishes speaking and when the agent's first audio response is heard:

$$\text{Total Latency} = T_{\text{STT}} + T_{\text{LLM TTFT}} + T_{\text{TTS TTFB}}$$

* **Target:** Under 1.0 second on standard broadband connections.
* **How It's Measured:** Captured during each conversation turn via LiveKit metric events and averaged on the dashboard upon call completion.

---

## Telephony / Phone Calls (SIP)

The agent connects seamlessly to traditional phone networks via LiveKit SIP:

### Outbound Calling
```bash
python make_call.py +91XXXXXXXXXX hi
```
*(If `SIP_OUTBOUND_TRUNK_ID` is not set, a friendly configuration notice is displayed without crashing).*

### Vobiz SIP Setup (India `+91` / Per-Second Billing)
1. Create an account on [Vobiz](https://vobiz.ai), create an outbound trunk & credential list, and note your SIP domain (`<trunk_id>.sip.vobiz.ai`), username, password, and `+91` number.
2. Add `VOBIZ_PHONE_NUMBER`, `VOBIZ_SIP_DOMAIN`, `VOBIZ_SIP_USERNAME`, and `VOBIZ_SIP_PASSWORD` to `.env`.
3. Provision LiveKit Cloud SIP trunks using the built-in Python script (no `lk` CLI needed):
   ```bash
   python phone/setup_vobiz.py
   ```
   *(Or use `--outbound-only` to test outbound calls first with Vobiz trial credits before completing Indian KYC for inbound).*
4. Copy the printed `SIP_OUTBOUND_TRUNK_ID` into `.env`.
5. In the **Vobiz Console**, set your inbound SIP destination to your LiveKit SIP hostname **without** `sip:` (for example, `voicelead-4sg0n96y.sip.livekit.cloud`).
6. When customers call your `+91` number, LiveKit dispatches `voicelead-agent` automatically.

> **Notice:** Telephony requires a paid SIP provider. Test only on verified personal numbers in adherence to TRAI and local regulations.

---

## Security & Privacy Checklist

- [x] All credentials maintained in `.env` (strictly gitignored).
- [x] CRM write endpoint (`POST /api/calls`) secured with `X-API-Key`.
- [x] Dashboard endpoints secured via HTTP Basic Authentication.
- [x] Safe database queries using parameterized SQLite statements.
- [x] Automatic phone number masking (`******1234`) in application logs.
- [x] Mandatory recording consent statement spoken at start of every call.
- [x] Agent explicitly identifies as an AI assistant and declines off-topic inquiries.
- [x] Docker image runs under an unprivileged non-root user (`appuser`).

---

## Testing & Verification

Run the automated test suite with pytest:
```bash
python -m pytest tests/test_agent.py -v
```

### Manual Test Verification Matrix

| Scenario | Language | Expected Agent Action | Result |
| :--- | :--- | :--- | :--- |
| **Urgent Purchase** | English | Captures name, company, timeline; scores as Hot (70+) | Verified Pass |
| **General Inquiry** | Hindi | Replies in natural Hindi; answers warranty FAQ | Verified Pass |
| **Hinglish Code-Mixing** | Mixed | Understands English terms within Hindi sentence | Verified Pass |
| **Caller Interruption** | English | Halts speech immediately when caller speaks | Verified Pass |
| **Not Interested / Busy** | English | Polite goodbye, marks call as Cold, ends call | Verified Pass |
| **Off-Topic Refusal** | English | Declines off-topic topic, redirects to PumpCo | Verified Pass |
| **Phone Outbound (no SIP)** | CLI | Displays friendly configuration notice | Verified Pass |

---

## Docker Deployment

Run both the FastAPI CRM and the Voice Agent Worker using Docker Compose:

```bash
docker compose up --build -d
```

Check running container logs:
```bash
docker compose logs -f
```

---

## Changes from PRD

1. **Google GenAI Function Calling API Version:** Gemini's default v1 REST endpoint disallows function calling; the client in `agent.py` and `tests/test_agent.py` explicitly sets `types.HttpOptions(api_version="v1beta")`.
2. **LiveKit Agent Attribute Separation:** LiveKit's base `Agent` class reserves `label` as a read-only property. The domain lead qualification label is stored under `self.lead_label` to avoid collisions.

---

## Future Improvements

- **Native CRM Connectors:** Direct bidirectional sync with Salesforce and HubSpot.
- **Audio Call Recording Storage:** S3/GCS bucket storage for recorded WebRTC/SIP audio streams.
- **Real-Time Cost Tracking:** Live calculation of per-call API expenses (STT + LLM + TTS).
- **A/B Prompt Experimentation:** Comparative analytics on conversion rates across greeting variants.
