# Project Status & Memory: VoiceLead (`evolvworks`)

This document is the **persistent memory** for **VoiceLead** (PumpCo Industrial Equipment AI Voice Agent). Any AI assistant or developer opening this repository should read this alongside [`AGENTS.md`](AGENTS.md) to immediately understand the current live state, architecture, past fixes, and rules.

---

## 1. Current Overall Status (Last Updated: 2026-12-10)
* **Build Status:** ALL PHASES COMPLETE (10 / 10) + Production Hardened + Vobiz SIP Outbound + Linear Bento UI
* **Local Dev Environment (`uv`):** Isolated `.venv/` (Python `3.12.10`) managed via `uv` (`requirements.txt` installed, `.venv/` gitignored). Run local commands with `uv run pytest` (10/10 passing), `uv run uvicorn server:app --port 8000`, and `uv run python agent.py start`.
* **GitHub Repository:** `https://github.com/rizwandev99/voicelead` (branch `main`, synced from local `c:\Users\rizwan\Desktop\evolvworks`)
* **Database:** **Neon PostgreSQL** (`DATABASE_URL` in `.env` and Railway Variables), with automatic local SQLite (`voicelead.db`) fallback when `DATABASE_URL` is unset. Currently seeded with 6 clean PumpCo demo leads (3 Hot, 2 Warm, 1 Cold; 3 EN / 3 HI).
* **Primary Live Host (Railway):**
  * **App URL:** `https://voicelead-production.up.railway.app/`
  * **Dashboard URL (Open / No Login):** `https://voicelead-production.up.railway.app/dashboard`
  * **Current State:** **Active (`Deployment successful`)** on the `Qwerty Man` 30-day `$5.00` Trial (`rizwandev99` GitHub connected, `SIP_OUTBOUND_TRUNK_ID=ST_ccBYTqzYjbyv` set in Railway Variables). Trial still requires manual **Open command palette (`Ctrl+K`) → `Deploy latest commit`** after pushes (rule saved in `AGENTS.md`). To pause and save credits later, use **Deployment actions (`⋮`) → `Remove`**.
* **Backup Cloud Dev Host (GitHub Codespaces):**
  * Configured via `.devcontainer/devcontainer.json` + `start.sh` (`postStartCommand` pulls `origin/main` and starts both `agent.py` and `server.py` on port `8000`).
  * *Note:* Codespaces sleeps after inactivity and only wakes when opening the Codespace editor URL first (not ideal for cold recruiter clicks; Railway is used for 1-click demos).

---

## 2. Key Architecture & Credentials Checklist
* **Web Server & CRM API (`server.py`):** FastAPI serving `/`, `/dashboard`, `/api/token`, `/api/dial` (open web phone dialer, no PIN), `/api/calls`, `/api/stats`, `/health`.
  * Dashboard & read/delete endpoints (`/dashboard`, `/api/calls`, `/api/stats`) are intentionally **open (no auth)** for frictionless recruiter demos.
  * `agent.py` saves completed calls directly via `db.py` (no redundant HTTP `POST /api/calls` round-trip).
* **Telephony / Vobiz SIP (`make_call.py`, `phone/setup_vobiz.py`):**
  * **Provider:** Vobiz (`console.vobiz.ai`, KYC verified, `₹525.000` prepaid balance, non-trial).
  * **Outbound Trunk:** Vobiz `PumpCo Outbound Trunk` (`062b8cde.sip.vobiz.ai`, SIP user `voicelead_sip`) → LiveKit Outbound Trunk **`ST_ccBYTqzYjbyv`** (`SIP_OUTBOUND_TRUNK_ID`). Verified working on `+919926189005` and `+918076023036`.
  * **Inbound Trunk (Prepared, needs paid DID):** LiveKit Inbound Trunk `ST_f4zc79FQAg8g` + Dispatch Rule `SDR_LmFvnVB28hoM` + Vobiz `PumpCo Inbound Trunk` (`voicelead-4sg0n96y.sip.livekit.cloud`). Blocked on trial DID; requires buying a paid `+91` DID (cheapest Karnataka `91-80` is `₹500/mo + ₹100 setup = ₹600`).
* **Voice AI Worker (`agent.py`):** LiveKit Agents (`1.9.0`), Silero VAD (optional via `ENABLE_VAD=true/false`), Deepgram Nova-3 + Aura (English), Sarvam Saaras v4 + Bulbul v3 (Hindi/Hinglish), Google Gemini 2.5 Flash (`v1beta`).
* **Single-Container Deployment (`Dockerfile`):** Runs `python agent.py start & exec uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}` with `MALLOC_ARENA_MAX=2` and `OMP_NUM_THREADS=1`.
* **Rules (`AGENTS.md`):** Confirm first + share current-year best-practice options before editing; local-first edits; AI auto-commits/pushes to GitHub after every approved task; reply in simple, plain English.

---

## 2b. Accounts & Service Map (Non-Secret Reference)
* **GitHub:** Account `rizwandev99` → Repo `https://github.com/rizwandev99/voicelead` (`main` branch).
* **Railway:** Account `Qwerty Man` (`qwertymanx025@gmail.com` / workspace `Qwerty Man's Projects`, 30-day `$5.00` Limited Trial) → Project `friendly-tranquility` (`84a138ba-7a2b-4c87-96a2-64d4f79cf840`) → Service `voicelead` (`c6524254-f6c3-48f8-9a37-0650a71387ee`) → URL `https://voicelead-production.up.railway.app`. *(Note: separate from the `rizwandev99` Railway workspace whose trial had expired.)*
* **Neon Postgres:** Personal Neon org (`org-summer-heart-43317630`) → Project `evolvworks` (`dry-snow-30836580`, AWS US East 2 Ohio). *(Note: use this personal org, not the `NEON × Vercel` org.)*
* **LiveKit Cloud:** `wss://voicelead-4sg0n96y.livekit.cloud` (dispatches agent `voicelead-agent`).
* **Render (Legacy):** Service `voicelead` (`srv-dc6o8t7lk1mc73fdp0gg`, `https://voicelead.onrender.com`) — only suitable for `server.py` alone due to 512 MB RAM cap.

---

## 3. Important Fixes & Lessons Learned (Do Not Regress!)
1. **Neon Postgres Dual-Mode (`db.py`):**
   * Supports both Neon Postgres (`psycopg2-binary`, `RealDictCursor`, `%s`, `SERIAL`, `RETURNING id`) and local SQLite (`voicelead.db`, `?`, `AUTOINCREMENT`).
   * `db_path` defaults to `None` (resolved at call time via `db_path or DB_PATH`) so tests can safely override `db.DB_PATH`.
2. **Test Isolation (`tests/test_agent.py`):**
   * `isolated_test_db` (`autouse=True`) forces `DATABASE_URL=""` and a `tmp_path` SQLite DB so `pytest` **never** inserts dummy `Vikram Singh` rows into live Neon Postgres.
3. **`livekit-agents` 1.9.0 Compatibility (`agent.py`):**
   * `@llm.function_tool` methods (`save_lead_details`, `finish_call`) **must be `async def`** (sync `def` raises `TypeError: object str can't be used in 'await' expression`).
   * `session.history.messages()` is a **method**, not a list attribute.
   * `on_metrics()` must check `isinstance(m, STTMetrics | LLMMetrics | TTSMetrics)` (in 1.9.0 `m.type` is `'stt_metrics'`, `'llm_metrics'`, `'tts_metrics'`, not `'stt'`/`'llm'`/`'tts'`).
   * `from livekit.plugins import silero` **must run on the main thread** at module top-level (importing inside a worker thread raises `RuntimeError: Plugins must be registered on the main thread`).
   * `WorkerOptions` uses `job_executor_type=JobExecutorType.THREAD`, `num_idle_processes=0`, `load_threshold=float("inf")`, and caches `silero.VAD.load()`.
4. **Immediate Save & Graceful Auto-Hangup (`agent.py`):**
   * Calls save immediately inside `finish_call()` (with `_record_saved` guard to avoid duplicate saves on shutdown).
   * `close_room_gracefully()` waits for `session.wait_for_idle()` (plus 1.5s natural pause) before deleting the LiveKit room, so Asha never cuts off mid-goodbye.
5. **Deterministic Bilingual Lead Scoring (`scoring.py`):**
   * `finish_call()` always uses `score_lead()` (0–100) as the single source of truth instead of letting the LLM pass a 1–10 guess.
   * `score_lead()` includes Hindi/Hinglish urgency keywords (`"आज"`, `"तत्काल"`, `"तुरंत"`, `"अभी"`, `"turant"`, `"tatkal"`, etc.).
6. **Frontend UX (`web/index.html`, `web/dashboard.html`):**
   * `web/index.html` shows a 4-step connection progress bar (`0% -> 100%`) with an `agentJoined` guard so mic setup never overwrites `100%` back to `97%`.
   * `web/dashboard.html` shows a live 10s countdown (`Next refresh in 10s`), pauses polling when `document.hidden`, and shows clear loading/error states.
7. **Hosting Reality Check (Why Railway Was Chosen):**
   * **Render Free (512 MB RAM):** Verified OOM crashes when running `agent.py` + `server.py` together, even with `ENABLE_VAD=false`.
   * **Hugging Face Spaces / Koyeb / Northflank / WSO2 Choreo / ClawCloud:** Either require billing/card, cap at 512 MB, restrict new orgs, or had DNS/Cloudflare blocks.
   * **Railway (30-day / $5 trial, ~710 MB peak RAM):** Verified working end-to-end for both **English (Deepgram)** and **Hindi (Sarvam)** with `ENABLE_VAD=true`.
8. **Vobiz Outbound Call Greeting Timing (`make_call.py`, `agent.py`):**
   * `make_call.py` dispatches `voicelead-agent` **before** `create_sip_participant(..., wait_until_answered=True)` so the worker and AI pipeline warm up while the phone rings.
   * `agent.py` calls `build_speech_pipeline()` and then `wait_for_call_active()` (waits for `sip.callStatus == "active"` via `participant_attributes_changed`), eliminating the ~5.5s post-answer silence.
9. **Linear-Style Dark Bento UI (`web/index.html`, `web/dashboard.html`):**
   * Both `/` and `/dashboard` use a unified `#08090a` obsidian + frosted glass bento layout (`Inter` font, `1px` hairline borders, pulsing orb, `Talk in Browser` | `Call a Phone` segmented tabs, and `Active Pipeline` spec card).

---

## 4. Phase-by-Phase Roadmap & Verification Results

| Phase | Description | Status | Verification Result |
| :--- | :--- | :--- | :--- |
| **Phase 1–10** | Core voice agent, tools, scoring, SQLite/Postgres CRM, web UI, dashboard, SIP templates, tests, Docker | **COMPLETED** | All 10/10 `pytest` tests passing via `uv run pytest` (isolated from Neon Postgres). |
| **Production Deploy** | GitHub repo, Neon Postgres, Codespaces auto-start, Railway live deployment (EN + HI verified) | **COMPLETED** | Verified HTTP 200 on `/`, `/health`, `/dashboard`, and live EN & HI voice sessions on Railway. |
