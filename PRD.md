# PRD: "VoiceLead" – Hindi + English Voice AI Lead-Qualification Agent

> Read this whole file before writing any code. Then build **phase by phase** (Section 16).
> The builder (an AI model) may be weaker or have old training data. So follow Section 0 strictly.

---

## 0. RULES FOR THE AI BUILDER (MOST IMPORTANT)

1. **Your knowledge is old. Do not trust it for library names, function names or setup steps.**
   Before writing code for any tool, **search the web and open its latest official docs first.**
   Start from these (open `llms.txt` pages if the site has one):
   - LiveKit Agents + Telephony: https://docs.livekit.io  (also https://docs.livekit.io/llms.txt)
   - Sarvam AI (Hindi speech): https://docs.sarvam.ai  (also https://docs.sarvam.ai/api/integration/llms.txt)
   - Deepgram (English speech): https://developers.deepgram.com
   - Google Gemini API (LLM, free tier): https://ai.google.dev/gemini-api/docs
   - FastAPI: https://fastapi.tiangolo.com
2. **Do NOT pin or guess versions.** Install the **latest** version of every package (no `==1.2.3`). Do not write version numbers anywhere. If something breaks, read the latest docs/changelog, do not guess.
3. **If this PRD and the latest official docs disagree, the docs win.** Keep the same idea, change the code. Write one line in `README.md` under "Changes from PRD".
4. **Keep code minimal and beginner friendly.**
   - Simple Python. No fancy patterns, no heavy abstractions, no extra frameworks.
   - Every file starts with a 3–5 line comment: "What this file does".
   - Short functions. Clear names. One comment above each function saying what it does in plain English.
   - Max about 150 lines per Python file. Prefer fewer files.
   - Use plain `sqlite3` (Python built-in). Do not use an ORM.
5. **Never hard-code secrets.** All keys come from `.env`. Provide `.env.example` with empty values.
6. **After each phase, run it and test it.** Do not move to the next phase until the "Done when" check passes. Fix errors yourself.
7. **Do not invent features** that are not in this PRD. Do not skip features that are in this PRD.
8. **If a paid service is needed, always keep a free path.** Phone calling is optional to run (needs paid telephony) but the code must be ready (Section 12).
9. At the end, output a short summary: what was built, how to run it, what is not tested.

---

## 1. What we are building (one paragraph)

A small but production-style **voice AI agent** for a fictional company, **"PumpCo Industrial Equipment"** (sells pumps, motors, compressors). The agent talks to marketing leads (by **browser** or by **phone call**) in **Hindi or English**, asks smart questions, scores the lead (Hot / Warm / Cold), saves everything in a **mini CRM**, and shows all calls on a **dashboard** with transcripts, lead score and **latency numbers**.

**Purpose:** This is a portfolio project for a Voice AI Engineer job interview. It must clearly show: speech recognition (ASR), NLP/conversation AI, CRM/API integration, latency tracking, testing, security, deployment, and ability to turn a business need into a working solution.

**Fictional brand only.** Do not use any real company name or logo in the app.

---

## 2. Goals and non-goals

**Goals**
- Live voice conversation with low delay (target: agent starts replying in about 1 second or less on a good network).
- Hindi, English, and mixed Hindi-English (Hinglish) support.
- Lead qualification with tool calling (the AI saves data using functions).
- Mini CRM (database + REST API) and dashboard.
- Same agent works for **web voice call** and **phone call** (only config changes).
- Basic tests, logging, Docker, and deployment steps.

**Non-goals (do NOT build)**
- User login system, payments, admin panels, multi-tenant, mobile app, complex charts, fine-tuning models.

---

## 3. Users

| User | What they do |
|---|---|
| Lead (customer) | Talks to the agent in the browser or on the phone |
| Marketing/sales person | Opens the dashboard, reads call summary, sees Hot leads |
| Interviewer / developer | Runs the app, reads the code, checks the README |

---

## 4. Features

### Must-have (MVP)
1. **Web voice call**: open a page, choose language (Hindi/English), click "Start call", talk to the agent, see live transcript.
2. **Voice agent** with: speech-to-text → LLM → text-to-speech, interruption support (user can speak while agent talks).
3. **Lead qualification conversation** (Section 9) using **tool calling**.
4. **Lead scoring**: score 0–100 and label Hot/Warm/Cold, plus a 2–3 line summary.
5. **Mini CRM**: SQLite database + REST API (create/list/get leads and calls).
6. **Dashboard** page: stats cards + table of calls + click to see transcript and summary.
7. **Latency tracking**: record STT, LLM and TTS timing per call using the framework's metrics events; show average on dashboard.
8. **Phone calls**: outbound (script) and inbound (config) using SIP (Section 12).
9. **Security basics**: API key for write APIs, password for dashboard, `.env` secrets, consent line at start of call, no secrets in git.
10. **Tests**: a small test script that checks the agent's behaviour (Section 14).
11. **Docker** + README + deploy steps.

### Nice-to-have (only if everything above works)
- Webhook push to an external CRM (`CRM_WEBHOOK_URL` in `.env`, simple HTTP POST).
- CSV export button on dashboard.

---

## 5. Tech stack (use LATEST versions of all)

| Part | Tool | Why (simple) |
|---|---|---|
| Language | Python | Common for AI work |
| Voice agent framework | **LiveKit Agents** (Python) | Open source, handles real-time audio, interruptions, phone (SIP) |
| Voice transport | **LiveKit Cloud** free "Build" plan | Free, no card; hosts rooms and phone |
| Hindi speech (STT + TTS) | **Sarvam AI** (LiveKit plugin) | Built for Indian languages and Hinglish |
| English speech (STT + TTS) | **Deepgram** (LiveKit plugin) | Fast streaming speech, free credit |
| LLM (brain) | **Google Gemini** (free tier, latest fast "flash" model) via LiveKit plugin | Free for demo. Model name set in `.env` |
| Voice activity detection | Silero VAD (LiveKit plugin) | Detects when user is speaking |
| Backend / CRM API | **FastAPI** + `uvicorn` | Simple, auto docs at `/docs` |
| Database | **SQLite** (built-in `sqlite3`) | Zero setup |
| Frontend | One `index.html` + one `dashboard.html`, plain JavaScript, LiveKit JS client from CDN | No build tools |
| Tests | `pytest` | Standard |
| Packaging | Docker + docker-compose | Production feel |

**Fallbacks (use only if a plugin fails after checking docs):**
- If Sarvam plugin has problems: use Deepgram multilingual STT and any TTS that supports Hindi, per latest docs.
- If Gemini free limits are hit: switch LLM provider by changing `.env` (keep the code in one place: `config.py`).

---

## 6. Architecture

```
 Browser (index.html)                    Phone (Twilio / any SIP provider)
        |  WebRTC                               |  SIP
        v                                       v
 +-------------------- LiveKit Cloud (room) --------------------+
                                |
                                v
                      agent.py  (Voice Agent worker)
        mic audio -> [VAD] -> [STT: Sarvam or Deepgram]
                              -> [LLM: Gemini + tools]
                              -> [TTS: Sarvam or Deepgram] -> speaker
                                |
              tools: save_lead_details(), finish_call()
                                |
                                v  HTTP (API key)
                  server.py (FastAPI)  <-->  SQLite (voicelead.db)
                      |       |
                      |       +--> /dashboard (dashboard.html)
                      +--> /api/token  (gives browser a LiveKit token)
```

Two processes run: **(1)** `agent.py` (the voice worker) and **(2)** `server.py` (API + web pages).

---

## 7. Folder structure (keep exactly this small)

```
voicelead/
├── agent.py            # Voice agent: pipeline, tools, saves call at end
├── config.py           # Reads .env, language -> provider settings
├── server.py           # FastAPI: token, CRM API, serves pages
├── db.py               # SQLite helper functions (3 tables max)
├── make_call.py        # Place an outbound phone call (phone feature)
├── web/
│   ├── index.html      # Web voice call page
│   └── dashboard.html  # Dashboard page
├── tests/
│   └── test_agent.py   # Behaviour tests + scoring tests
├── .env.example
├── requirements.txt    # package names only, NO versions
├── Dockerfile
├── docker-compose.yml
├── .gitignore          # must include .env and *.db
└── README.md
```

---

## 8. Data model (SQLite)

**leads**
`id, name, company, phone, equipment_interest, quantity, timeline, budget_range, language, score (0-100), label (hot/warm/cold/unknown), created_at`

**calls**
`id, lead_id, room_name, channel (web/phone), language, started_at, duration_seconds, transcript (text), summary, score, label, avg_stt_ms, avg_llm_ms, avg_tts_ms, status (completed/incomplete)`

(Two tables are enough. Keep `db.py` to simple functions: `init_db()`, `save_lead()`, `save_call()`, `list_calls()`, `get_call()`, `get_stats()`.)

---

## 9. Conversation design (what the agent says and does)

**Agent name:** "Asha" from PumpCo. **Tone:** friendly, short sentences, one question at a time. Max 2 sentences per reply (voice must be short).

**Flow**
1. **Consent + greeting (always first):** "Hello, this is Asha from PumpCo. This call may be recorded for quality. Is this a good time to talk for two minutes?"
   - If user says no / busy → say polite goodbye, call `finish_call` with label `cold`, reason "not interested / busy".
2. Ask, one at a time (skip what the user already told):
   1. Name
   2. Company name
   3. Which equipment they need (pump / motor / compressor / other)
   4. How many units
   5. When do they plan to buy (timeline)
   6. Rough budget range (ok if they skip)
3. Answer simple product questions in 1–2 lines from a **small built-in FAQ** (put 5–6 fake facts in a Python dict or in the system prompt: warranty 2 years, delivery 7–14 days, installation support available, etc.). If unknown, say "I will ask our team to call you back."
4. Confirm: repeat the key details back in one sentence.
5. Ask for preferred callback time. Say thanks and goodbye.
6. Call tools: `save_lead_details(...)` as soon as info is known (can be called more than once), then `finish_call(summary, score, label)` at the end.

**Scoring rules (put these inside the system prompt AND in a small Python function used by tests):**
- Timeline within 1 month: +40. Within 3 months: +25. Later or unknown: +5.
- Quantity given and 2 or more units: +20. 1 unit: +10.
- Budget shared: +20.
- Company name given: +10.
- Asked for callback / showed clear interest: +10.
- **Hot** = 70+, **Warm** = 40–69, **Cold** = below 40.

**Language rules**
- Language comes from the page dropdown (web) or `.env` default (phone). Agent must reply in the same language.
- Hindi: user may mix English words (Hinglish). Agent should understand and reply in simple Hindi. Check Sarvam docs for the correct language code and which script (Devanagari or Roman) the TTS works best with, then follow that.
- Never mix up: if user changes language mid-call, politely continue in the user's language (LLM handles this through the prompt).

**Safety rules in system prompt**
- Never promise prices or discounts. Never share personal data. Never claim to be human; if asked, say "I am an AI assistant."
- Stay on topic (PumpCo equipment). Politely refuse other topics.

---

## 10. File-by-file specification

### 10.1 `config.py`
- Load `.env` using the standard dotenv approach.
- Expose: LiveKit URL/key/secret, API keys, `LLM_MODEL`, `AGENT_NAME` (use `"voicelead-agent"`), `CRM_API_URL`, `CRM_API_KEY`, `DASHBOARD_PASSWORD`, `DEFAULT_LANGUAGE`.
- One small dict `LANGUAGES = {"en": {...}, "hi": {...}}` that holds, for each language: STT provider + language code, TTS provider + voice, greeting text. **This is the only place where providers are chosen.** (Easy to explain in the interview.)

### 10.2 `agent.py` (the heart – keep it very readable)
Steps (use the latest LiveKit Agents docs for exact names; the concepts below are stable):
1. Create an `Agent` class with `instructions` = system prompt (Section 9) and two tools (decorated functions).
2. In the entrypoint: connect to the room, read the **language** from room/job metadata (default from config), build an `AgentSession` with: VAD, STT, LLM, TTS for that language. Turn on interruptions. Optionally enable the framework's turn-detection model and noise cancellation if the docs show a simple way (noise cancellation helps phone calls).
3. Start the session, then make the agent speak the greeting first.
4. **Tool `save_lead_details`**: takes name, company, equipment, quantity, timeline, budget (all optional text). Stores them in a Python dict for this call. Returns "saved".
5. **Tool `finish_call`**: takes summary, score (0–100), label. Stores them. Returns "done". After the goodbye is spoken, end the call (hang up/disconnect the room; docs show how, including for phone callers).
6. **Latency:** listen to the session's `metrics_collected` event, and collect STT / LLM / TTS timing numbers into a list. At the end calculate averages. (Check docs for the exact metric field names.)
7. **At call end** (shutdown/close callback): build the transcript from the session's chat history, then send ONE HTTP POST to the CRM API (`/api/calls`) with lead details, summary, score, label, transcript, latency averages, channel, duration. If `finish_call` was never called, still save with `status = incomplete`.
8. Register the worker with `agent_name = AGENT_NAME` (**explicit dispatch** – needed so the same agent can be started for web and phone).
9. Log clearly with Python `logging` (call started, tool called, call saved, errors). No secrets in logs.

### 10.3 `server.py` (FastAPI)
Endpoints:
- `GET /` → serves `web/index.html`
- `GET /dashboard` → serves `web/dashboard.html` (protected by HTTP Basic auth, password from `.env`)
- `POST /api/token` → body: `{language}`. Creates a LiveKit access token for a **new random room**, and includes agent dispatch (`AGENT_NAME`) with metadata `{language, channel: "web"}`. Returns `{url, token}`. (Read LiveKit docs: "token generation" and "agent dispatch".)
- `POST /api/calls` → saves a call + lead. **Requires header `X-API-Key`.**
- `GET /api/calls` → list calls (dashboard auth).
- `GET /api/calls/{id}` → one call with transcript (dashboard auth).
- `GET /api/stats` → total calls, hot/warm/cold counts, average latencies (dashboard auth).
- `GET /health` → returns `{"status":"ok"}`.
- Add simple CORS only if needed. Add basic input validation using FastAPI's built-in Pydantic models.
- If `CRM_WEBHOOK_URL` is set, after saving a call also POST the same data there (wrapped in try/except so a webhook failure never breaks the call).

### 10.4 `db.py`
Plain `sqlite3`. Create tables if not present. Use parameterized queries (`?`) – **never string-join SQL** (SQL injection safety; mention in README).

### 10.5 `web/index.html`
- Language dropdown (English / हिन्दी), "Start call" and "End call" buttons, status text, live transcript box, microphone permission message.
- Uses LiveKit JS client (from CDN, latest). Flow: call `/api/token` → connect to room → publish microphone → play agent audio → show live transcript (use the transcription feature from the docs).
- Simple clean CSS. Works on phone width.

### 10.6 `web/dashboard.html`
- 4 stat cards: Total calls, Hot leads, Avg response delay (ms), Languages split.
- Table: time, channel (web/phone), language, name, company, label (colored badge), score, duration.
- Click row → shows summary + full transcript + latency numbers.
- Auto-refresh every 10 seconds. Plain JavaScript `fetch`. No chart library needed.

### 10.7 `make_call.py` (phone, outbound)
See Section 12.

### 10.8 `tests/test_agent.py`
See Section 14.

### 10.9 `.env.example`
```
# LiveKit
LIVEKIT_URL=
LIVEKIT_API_KEY=
LIVEKIT_API_SECRET=
# Speech + LLM
SARVAM_API_KEY=
DEEPGRAM_API_KEY=
GOOGLE_API_KEY=
LLM_MODEL=            # latest fast Gemini flash model name from docs
# App
CRM_API_URL=http://localhost:8000
CRM_API_KEY=          # any long random string
DASHBOARD_PASSWORD=
DEFAULT_LANGUAGE=en
CRM_WEBHOOK_URL=      # optional
# Phone (optional, see Section 12)
SIP_OUTBOUND_TRUNK_ID=
CALL_DEFAULT_LANGUAGE=hi
```

### 10.10 `requirements.txt`
Package names only (no versions): LiveKit agents + the plugins used (Sarvam, Deepgram, Google, Silero, and noise cancellation if used), `livekit-api`, `fastapi`, `uvicorn`, `python-dotenv`, `httpx` (or `requests`), `pytest`, `pytest-asyncio`. Confirm exact package names from the docs.

---

## 11. Latency (explain simply in README)

- Latency = time between user stops speaking and agent starts speaking.
- Three parts: STT time + LLM first-word time + TTS first-sound time. We record each from the framework metrics and show averages on the dashboard.
- Target: total under about 1 second on good internet. Show the numbers honestly.
- Tips already used: streaming STT/TTS, small fast LLM, short agent replies, VAD + turn detection, same-region services. Mention in README as "how to improve more".

---

## 12. PHONE CALL FEATURE (ready to work with minimal tweak)

**Idea:** The agent is already phone-ready. LiveKit connects phone calls into the same kind of room using **SIP**. So the same `agent.py` works for web and phone. The user only needs a SIP trunk from a phone provider and a few `.env` values.

### 12.1 What the builder must prepare (code side)
1. `agent.py` already uses explicit dispatch with `AGENT_NAME` and reads `language` + `channel` from metadata. For phone calls, `channel = "phone"`.
2. Write **`make_call.py`** (outbound):
   - Takes phone number (with country code, e.g. +91XXXXXXXXXX) and optional language from command line.
   - Creates an **agent dispatch** for `AGENT_NAME` in a new room with metadata `{language, channel: "phone", phone}`.
   - Then creates a **SIP participant** (`CreateSIPParticipant`) to dial the number using `SIP_OUTBOUND_TRUNK_ID`, waiting until the call is answered.
   - Prints clear errors (e.g., the SIP status code/message) if the call fails.
   - Follow the latest LiveKit docs: "Making calls / Outbound calls" and the "outbound call script" recipe.
3. **Inbound:** no extra Python needed. Write the steps in README (Section 12.3) using LiveKit's inbound trunk + dispatch rule (JSON files + `lk` CLI commands from the docs). Put ready-to-edit example files in a `phone/` folder: `inbound_trunk.json`, `dispatch_rule.json`, `outbound_trunk.json`. Use placeholders like `+91XXXXXXXXXX`.
4. For phone calls, agent should: greet with the consent line, keep replies even shorter, and hang up properly when finished (also hang up if voicemail is detected, only if the docs make this easy).

### 12.2 What the USER must do (the "minimal tweak") – write this in README as a checklist
1. Create a SIP trunk account with a telephony provider that gives numbers for the country you need (for India calls, check providers that offer Indian numbers; Twilio, Telnyx, Plivo, Exotel and others are options — check which one works with LiveKit SIP in the latest docs).
2. Buy/get one phone number from the provider and set up the SIP trunk as shown in LiveKit's "SIP trunk setup" doc.
3. Create the LiveKit **outbound trunk** (and **inbound trunk + dispatch rule** if you want inbound), copy the trunk ID into `.env` as `SIP_OUTBOUND_TRUNK_ID`.
4. Run: `python make_call.py +91XXXXXXXXXX hi`  → your phone rings → talk to the agent.
5. Inbound: call the provider number → agent answers.

### 12.3 Important notes (write in README)
- **Telephony is NOT free.** Web voice demo is fully free. Phone needs a paid provider (trial accounts are usually limited to verified numbers — check the provider).
- **Test only on your own number or with people who agreed.** For real marketing calls in India, calling rules (like DND/TRAI) apply. This project is a demo, not a spam tool. Say this clearly in README.
- The agent always says the "call may be recorded" line.
- If no SIP is configured, `make_call.py` must print a friendly message: "Phone not configured. Fill SIP_OUTBOUND_TRUNK_ID in .env. See README Phone section." (no crash).

---

## 13. Security and good practice checklist (must all be done)

- [ ] All secrets in `.env`; `.env` and `*.db` in `.gitignore`; `.env.example` has no real values.
- [ ] Write API (`POST /api/calls`) needs `X-API-Key`; dashboard needs password.
- [ ] SQL uses parameters only.
- [ ] Input validation with Pydantic; limit transcript size.
- [ ] Consent/recording line at the start of every call.
- [ ] Agent never shares personal data and says it is an AI if asked.
- [ ] Logs do not print keys or full phone numbers (mask all but last 4 digits).
- [ ] Docker container runs as non-root user (simple `USER` line).
- [ ] README has a short "Privacy" note: what is stored, how to delete data (`DELETE FROM ...` or delete the `.db` file).

---

## 14. Testing and evaluation

Keep it small but real. In `tests/test_agent.py`:
1. **Scoring test:** a pure Python `score_lead()` function (same rules as Section 9) with 4–5 cases (hot, warm, cold, missing data).
2. **CRM API test:** use FastAPI's test client: saving a call without API key → rejected; with key → saved; list returns it.
3. **Agent behaviour tests (text mode):** use LiveKit's built-in testing support for agents (check docs: "testing and evaluation") to run 3–4 scripted conversations in text without audio and check:
   - Agent greets with consent line.
   - Agent calls `save_lead_details` when user gives name/company.
   - Agent calls `finish_call` with label `hot` for a clearly urgent buyer.
   - Agent refuses an off-topic question politely.
   If the testing helpers are not available, test the tools directly as normal functions.
4. **Manual test sheet in README** (table): English call, Hindi call, Hinglish call, interruption, silence, user says "not interested", off-topic question, phone call (if configured). Add a "Result" column to fill in.

---

## 15. Docker and deployment

- `Dockerfile`: one small image for both processes (python slim base, install requirements, copy code, non-root user). Default command runs the FastAPI server; the agent runs with a different command.
- `docker-compose.yml`: two services (`server`, `agent`) using the same image, `.env` file, port 8000 exposed, a volume for the SQLite file.
- **Deploy options (write steps in README, use latest docs):**
  - Agent: deploy to **LiveKit Cloud** (the docs show a CLI deploy command) OR run via docker-compose on any small server.
  - Server: any free/cheap host that runs Docker or Python (for example Render/Railway/Fly — choose one and check its latest free-tier rules).
- Mention: "Free LiveKit plan has a hard monthly limit; after that requests fail."
- Keep a **backup demo video** note in README.

---

## 16. Build phases (do in order; test each)

| Phase | Build | Done when |
|---|---|---|
| 1 | Project setup, `.env`, install latest packages, read docs | `pip install` works, keys load without error |
| 2 | Minimal agent in English: voice in → voice out, test with LiveKit's playground or the CLI console mode from the docs | You can talk and the agent replies |
| 3 | Add system prompt + 2 tools + scoring rules | Tools are called in logs during a test chat |
| 4 | `db.py` + `server.py` CRM API + save call at end | A finished call appears in the database |
| 5 | `index.html` web call page + `/api/token` + dispatch | Browser call works with language dropdown (English) |
| 6 | Add Hindi (Sarvam) through `config.py` | Hindi + Hinglish call works |
| 7 | Dashboard + stats + latency averages | Dashboard shows calls, transcript, latency |
| 8 | Phone: `make_call.py`, `phone/` JSON examples, README phone section | With no SIP set: friendly message. With SIP set: phone rings |
| 9 | Tests, security checklist, logging cleanup | `pytest` passes; checklist all ticked |
| 10 | Dockerfile, compose, README, architecture diagram, interview notes | `docker compose up` works |

---

## 17. README.md must contain

1. Title + one-line description + screenshot placeholders (dashboard, call page).
2. Architecture diagram (copy from Section 6).
3. Features list.
4. Quick start (5 steps max): clone → create `.env` → install → run server → run agent → open page.
5. How the voice pipeline works in simple words (STT → LLM → TTS, VAD, interruptions).
6. How lead scoring works.
7. Latency section (Section 11).
8. Phone section (Section 12).
9. Security and privacy (Section 13).
10. Testing (Section 14) and manual test table.
11. Deployment (Section 15).
12. "Changes from PRD" (if docs forced any change).
13. "Future improvements": real CRM (HubSpot/Salesforce) connector, call recording storage, analytics charts, more languages, A/B testing prompts, cost tracking per call, monitoring with alerts.

---

## 18. Interview cheat-sheet (the builder must put this in `INTERVIEW_NOTES.md`, simple English)

**Map: job requirement → where it is in this project**

| Job needs | Show in project |
|---|---|
| ASR, NLP/NLU, conversational AI | STT (Sarvam/Deepgram) + LLM with tool calling in `agent.py` |
| Python and model deployment | Whole project, Docker, cloud deploy |
| Integrate with APIs, microservices, CRM | `server.py` CRM API, webhook option, tools in agent |
| Cloud + MLOps (monitoring, security, versioning) | Latency metrics, logs, `.env` secrets, API key, Git, tests, Docker |
| Optimise latency and accuracy | Metrics on dashboard, streaming, short replies, language config |
| Work with non-technical stakeholders | PRD, simple dashboard for marketing, lead scoring rules in plain language |
| Voice assistants / contact-center AI | Web + phone (SIP) agent, inbound + outbound |
| Rapid iteration | `config.py` lets you swap providers in one place |

**Questions to prepare answers for (write short answers in the file):**
1. Why LiveKit? Why not Vapi/Retell (managed) — control vs speed trade-off.
2. Why different providers for Hindi and English?
3. How do you reduce latency? What are the 3 parts of latency?
4. How does interruption (barge-in) work? What is VAD / turn detection?
5. How do tool calls work? Why use them instead of parsing text?
6. How do you evaluate the agent? What would you add (WER for ASR, task success rate, call-completion rate)?
7. How do you handle bad audio, accents, silence, wrong language?
8. How do you keep it secure and respect privacy/consent?
9. How would you connect this to HubSpot/Salesforce?
10. How would you scale to 1,000 calls a day, and what would it cost? (explain cost per minute = STT + LLM + TTS + telephony + hosting)
11. What failed during building and how did you fix it? (builder: keep a short "Problems I solved" list in the notes)

Add a **2-minute demo script**: (1) show dashboard empty, (2) make an English web call, (3) interrupt the agent once, (4) make a Hindi call, (5) show dashboard with transcript, score and latency, (6) show 30 seconds of code (`config.py`, `agent.py` tools), (7) mention phone is ready (show `make_call.py`).

---

## 19. Common problems (put a short version in README)

- Microphone blocked → allow mic in browser; use `localhost` or HTTPS.
- Agent does not join the room → agent worker not running, or `agent_name` mismatch, or dispatch missing.
- Hindi sounds wrong → check language code and script in Sarvam docs.
- 429 / quota errors → free-tier limit reached; wait or reduce testing; keep tests short.
- Phone call fails → check trunk ID, number format with country code, provider's verified-numbers rule, and the SIP error code printed by `make_call.py`.
- Delay is high → check internet, use a faster LLM, shorten the prompt and replies.

---

## 20. Definition of done (final checklist)

- [ ] English web call works end to end and saves to CRM.
- [ ] Hindi/Hinglish web call works.
- [ ] Dashboard shows transcript, summary, score, label, latency.
- [ ] `make_call.py` runs (prints friendly message if phone not configured; places a call if configured).
- [ ] Inbound phone steps + example JSON files are in the repo.
- [ ] `pytest` passes.
- [ ] Security checklist fully ticked.
- [ ] `docker compose up` runs both services.
- [ ] README, INTERVIEW_NOTES.md complete.
- [ ] No version numbers pinned anywhere; no secrets in the repo; every file has a header comment.
