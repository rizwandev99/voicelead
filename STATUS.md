# Project Status & Memory: VoiceLead (`evolvworks`)

This document is the **persistent memory** for **VoiceLead** (PumpCo Industrial Equipment AI Voice Agent). Any AI assistant or developer opening this repository should read this alongside [`AGENTS.md`](AGENTS.md) to immediately understand the current live state, architecture, past fixes, and rules.

---

## 1. Current Overall Status (Last Updated: 2026-12-04)
* **Build Status:** ALL PHASES COMPLETE (10 / 10) + Production Hardened
* **GitHub Repository:** `https://github.com/rizwandev99/voicelead` (branch `main`, synced from local `c:\Users\rizwan\Desktop\evolvworks`)
* **Database:** **Neon PostgreSQL** (`DATABASE_URL` in `.env` and Railway Variables), with automatic local SQLite (`voicelead.db`) fallback when `DATABASE_URL` is unset
* **Primary Live Host (Railway):**
  * **App URL:** `https://voicelead-production.up.railway.app/`
  * **Dashboard URL (Open / No Login):** `https://voicelead-production.up.railway.app/dashboard`
  * **Current State:** **Paused (`Service offline`)** to preserve the 30-day / `$5.00` trial (`$4.99` left). All env vars and domain remain intact—click **Deploy / Redeploy** in Railway (`friendly-tranquility` -> `voicelead`) to bring it online in ~1 minute.
* **Backup Cloud Dev Host (GitHub Codespaces):**
  * Configured via `.devcontainer/devcontainer.json` + `start.sh` (`postStartCommand` pulls `origin/main` and starts both `agent.py` and `server.py` on port `8000`).
  * *Note:* Codespaces sleeps after inactivity and only wakes when opening the Codespace editor URL first (not ideal for cold recruiter clicks; Railway is used for 1-click demos).

---

## 2. Key Architecture & Credentials Checklist
* **Web Server & CRM API (`server.py`):** FastAPI serving `/`, `/dashboard`, `/api/token`, `/api/calls`, `/api/stats`, `/health`.
  * Dashboard & read endpoints (`/dashboard`, `/api/calls`, `/api/stats`) are intentionally **open (no auth)** for frictionless recruiter demos.
  * Write endpoint (`POST /api/calls`) remains secured with `X-API-Key`.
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

---

## 4. Phase-by-Phase Roadmap & Verification Results

| Phase | Description | Status | Verification Result |
| :--- | :--- | :--- | :--- |
| **Phase 1–10** | Core voice agent, tools, scoring, SQLite/Postgres CRM, web UI, dashboard, SIP templates, tests, Docker | **COMPLETED** | All 9/9 `pytest` tests passing (isolated from Neon Postgres). |
| **Production Deploy** | GitHub repo, Neon Postgres, Codespaces auto-start, Railway live deployment (EN + HI verified) | **COMPLETED** | Verified HTTP 200 on `/`, `/health`, `/dashboard`, and live EN & HI voice sessions on Railway. |
