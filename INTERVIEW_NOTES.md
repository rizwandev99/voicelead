# VoiceLead: Interview Preparation & Engineering Cheat-Sheet

This document provides a concise, high-impact guide for explaining the architecture, design choices, trade-offs, and technical solutions implemented in **VoiceLead** during technical and portfolio interviews.

---

## 1. Requirement-to-Code Mapping

| Job Requirement | Where It Is In VoiceLead | Technical Highlight |
| :--- | :--- | :--- |
| **ASR, NLP/NLU, Conversational AI** | `agent.py`, `config.py` | Multi-language STT (Deepgram Nova-3 + Sarvam Saaras) + Gemini 2.5 Flash with tool calling |
| **Python & Real-Time Media** | `agent.py`, `server.py` | LiveKit Agents Python SDK, WebRTC streaming, asyncio concurrency |
| **API & CRM Integration** | `server.py`, `db.py` | FastAPI REST endpoints, Pydantic validation, Neon Postgres / SQLite CRM |
| **Latency Tracking & Optimization** | `agent.py`, `web/dashboard.html` | Real-time metric events for STT, LLM TTFT, and TTS TTFB; streaming audio pipeline |
| **Barge-in / Voice Activity Detection** | `agent.py` | Silero local VAD + native LiveKit turn-detection and interruption handling |
| **Security & Privacy** | `server.py`, `agent.py` | API key auth (`X-API-Key`), phone number masking, consent greeting |
| **Production DevOps** | `Dockerfile`, `start.sh` | Single-container setup, non-root user security, memory tuning |

---

## 2. Key Interview Questions & Crisp Answers

### 1. Why LiveKit instead of managed platforms like Vapi or Retell?
* **Control vs. Convenience:** Managed platforms (Vapi, Retell) wrap telephony and voice pipelines as a black box with high markup costs per minute. LiveKit gives open-source control over the transport layer (WebRTC + SIP), allowing us to swap individual STT, LLM, or TTS providers dynamically per language and host on our own infrastructure without vendor lock-in.

### 2. Why different speech providers for Hindi vs. English?
* **Domain Specificity:** Deepgram's Nova-3 model offers ultra-low latency (~100–150ms) and high accuracy for English and global accents. However, Indic languages require phonetic nuance and code-mixing (Hinglish) comprehension that localized models handle significantly better. Sarvam AI's Saaras (STT) and Bulbul (TTS) are purpose-trained on Indian linguistic datasets.

### 3. How do you reduce voice latency, and what are the three parts?
* **Latency Formula:** Total Voice Latency = $T_{STT}$ (Audio to text transcription) + $T_{LLM}$ (Time-to-first-token TTFT) + $T_{TTS}$ (Time-to-first-audio-byte TTFB).
* **Optimization Strategies:**
  1. *Streaming:* Process audio in real-time chunks instead of waiting for sentence boundaries.
  2. *Model Sizing:* Use high-speed instruction-tuned models (`gemini-2.5-flash`).
  3. *Short Replies:* Instruct the agent prompt to output maximum 2 concise sentences.
  4. *Edge Colocation:* Deploy agents in regions close to the telephony or client endpoints (e.g., India/Mumbai).

### 4. How does interruption (barge-in) work?
* An integrated Voice Activity Detection model (Silero VAD) runs client-side or server-side. The instant user vocal energy exceeds threshold during agent playback, the session immediately triggers an audio cut-off event, cancels downstream LLM/TTS generation, and clears the playback queue.

### 5. Why use structured tool calling instead of parsing raw LLM text?
* Tool calling produces strictly typed JSON schemas with guaranteed parameter contracts. Parsing raw strings via regex or custom NLP is fragile, breaks on phrasing variations, and risks corrupting CRM data.

### 6. How do you evaluate voice agent performance in production?
* **Core Metrics:**
  - *Word Error Rate (WER)* on ASR.
  - *Task Completion Rate:* Percentage of calls where `finish_call` executes with valid lead details.
  - *First Token Latency (P50, P90, P99).*
  - *Interruption Frequency:* Measures whether the agent speaks over users or pauses appropriately.

### 7. How are accents, bad audio, and silence handled?
* Deepgram Nova-3 is robust against background noise.
* Silero VAD filters non-speech audio (coughs, taps, background hum).
* The agent prompt enforces a re-prompt flow if the user remains silent or responds with ambivalence.

### 8. How is caller consent and privacy safeguarded?
* Every conversation begins with an explicit recording consent statement.
* Phone numbers are strictly masked (`******1234`) in application logs.
* Database operations use parameterized SQL queries preventing injection, and the CRM write endpoint (`POST /api/calls`) is protected by `X-API-Key`.

### 9. How would you integrate HubSpot or Salesforce?
* `server.py` already structures every finished call into a validated Pydantic payload (`SaveCallRequest`) in `POST /api/calls`. To integrate HubSpot or Salesforce in production, we can publish that structured payload to a message broker (e.g., AWS SQS or RabbitMQ) or trigger HubSpot/Salesforce REST API calls (with OAuth tokens) right after `db.save_call()`.

### 10. How would you scale to 1,000 calls a day, and what are the unit costs?
* **Scalability:** The architecture is decoupled:
  - LiveKit Cloud handles distributed WebRTC SFU routing.
  - The voice worker runs in Docker containers orchestrated via Kubernetes / ECS, scaling horizontally with room demand.
* **Cost Model (per minute):**
  - STT: Deepgram ~$0.0043/min.
  - LLM: Gemini 2.5 Flash ~$0.001/min.
  - TTS: Deepgram/Sarvam ~$0.015/min.
  - Telephony SIP (if used): ~$0.013/min.
  - *Total Cost:* Under $0.035 to $0.05 per conversation minute.

---

## 3. Real Problems Solved During Development

1. **Google GenAI Function Calling API Version:**
   * *Problem:* Calling Gemini LLM with function declarations on Google GenAI default endpoint returned `400 Bad Request: Function calling is not enabled for api version v1. Use api version v1beta instead`.
   * *Solution:* Initialized `Client(http_options=types.HttpOptions(api_version='v1beta'))` directly on the LLM client instance to route tool-calling queries to Gemini's v1beta interface.

2. **LiveKit Agent Property Conflicts:**
   * *Problem:* Attempting to set `self.label` on the custom agent threw `AttributeError: property 'label' of 'VoiceLeadAgent' object has no setter` because the base LiveKit `Agent` reserves `label` as a read-only property.
   * *Solution:* Isolated lead qualification metadata into `self.lead_label` and `self.lead_data`, maintaining complete separation between internal framework properties and domain models.

3. **Multi-turn Lead Capture Verification:**
   * *Problem:* Testing voice agents without actual browser mics can lead to slow manual feedback loops.
   * *Solution:* Developed automated pytest behavioral scripts that inject synthetic user chat turns directly into the LLM/tool pipeline, verifying tool triggers programmatically in under 15 seconds.

---

## 4. Two-Minute Live Interview Demo Script

1. **Dashboard First (0:00 - 0:25):**
   - Open `/dashboard` in the browser.
   - Show the 4 stat cards (Total calls, Hot leads, Avg latency in ms, Language distribution).
   - Point out that the list is clean and ready.

2. **English Web Call (0:25 - 1:00):**
   - Open `/` in another tab.
   - Select English (Deepgram Nova-3). Click **"Start Call"**.
   - Speak: *"Hi Asha, I'm Rahul from Apex Tools. We urgently need 5 heavy water pumps within 2 weeks. Budget is 10 lakhs."*
   - Interruption test: Interrupt Asha mid-sentence to confirm warranty. Asha yields cleanly.
   - Click **"End Call"**.

3. **Dashboard Verification (1:00 - 1:30):**
   - Switch back to `/dashboard`. Click the newly created call row.
   - Inspect the modal:
     - Lead Name: Rahul
     - Company: Apex Tools
     - Quantity: 5
     - Score: 90/100 (HOT)
     - Transcript & latency breakdown (STT, LLM TTFT, TTS TTFB).

4. **Code Architecture Walkthrough (1:30 - 2:00):**
   - Open `config.py`: Highlight the unified language provider mapping.
   - Open `agent.py`: Show `@llm.function_tool` decorators and deterministic scoring.
   - Show `make_call.py`: Mention phone SIP readiness with one-line CLI execution.
