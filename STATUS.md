# Project Status & Build Tracker: VoiceLead

This document logs the current status, architecture, and step-by-step progress of the **VoiceLead** project according to `PRD.md`. It is continuously updated at every phase and committed to Git.

---

## Current Overall Status
* **Active Phase:** Phase 2 (Minimal Agent in English: Voice In -> Voice Out)
* **Last Completed Phase:** Phase 1 (Project Setup, Docs Research & Package Installation)
* **Last Updated:** 2026-11-22
* **Git Repository:** Initialized (`master`)
* **Environment Configuration:** Configured in `.env` (gitignored), template in `.env.example`

---

## Credentials & Service Checklist
- [x] LiveKit Cloud Project & Keys
- [x] Google Gemini API Key
- [x] Deepgram API Key (STT/TTS)
- [x] Sarvam AI API Key (Hindi STT/TTS)
- [x] CRM Internal API Key (generated)
- [x] Dashboard Password (set to `admin123`)

---

## Phase-by-Phase Roadmap & Verification

| Phase | Description | Status | Verification / "Done When" |
| :--- | :--- | :--- | :--- |
| **Phase 1** | Project setup, `.env`, install latest packages, read latest docs | **COMPLETED** | `pip install` works, all keys and `config.py` verified. |
| **Phase 2** | Minimal agent in English (voice in -> voice out, test CLI/console mode) | **IN PROGRESS** | You can talk and agent replies. |
| **Phase 3** | System prompt + 2 tools (`save_lead_details`, `finish_call`) + scoring rules | PENDING | Tools are called in logs during test conversation. |
| **Phase 4** | `db.py` (SQLite) + `server.py` CRM API + save call at end | PENDING | A finished call appears in the database. |
| **Phase 5** | `web/index.html` web call page + `/api/token` + agent dispatch | PENDING | Browser call works with language dropdown (English). |
| **Phase 6** | Add Hindi & Hinglish support (Sarvam AI plugin) via `config.py` | PENDING | Hindi + Hinglish conversation works cleanly. |
| **Phase 7** | Dashboard (`dashboard.html`) + stats + latency averages | PENDING | Dashboard displays calls, transcripts, scores, and latencies. |
| **Phase 8** | Phone feature: `make_call.py`, `phone/` SIP examples, README phone guide | PENDING | Friendly message when no SIP; dials when configured. |
| **Phase 9** | Tests (`test_agent.py`), security checklist, logging cleanup | PENDING | `pytest` passes; security checklist fully ticked. |
| **Phase 10** | Dockerfile, docker-compose.yml, README.md, INTERVIEW_NOTES.md | PENDING | `docker compose up` works smoothly; all documentation complete. |

---

## Change Log & Notes
* **Initial commit**: Initialized git repo, added `.gitignore`, `.env.example`, `.env`.
* **Phase 1 Complete**:
  - Researched latest LiveKit docs and plugin APIs.
  - Installed `livekit-agents` (1.8.13), `livekit-api`, `livekit-plugins-google`, `livekit-plugins-deepgram`, `livekit-plugins-sarvam`, `livekit-plugins-silero`, `fastapi`, `uvicorn`, `pytest`, etc.
  - Created and verified `config.py` with multi-language settings (Deepgram for English, Sarvam for Hindi).
