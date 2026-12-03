# Agent Rules & Workflow (`evolvworks` / VoiceLead)

## 1. Local-First Development & Explicit Sync Rule (Mandatory)
- **Your local machine (`c:\Users\rizwan\Desktop\evolvworks`) is always the primary source of truth.**
- **Always follow this exact order for every code change:**
  1. Edit and test files **locally** on the user's computer first.
  2. Explicitly `git add` and `git commit` locally, then `git push origin main` to **GitHub** (`rizwandev99/voicelead`).
  3. Sync **GitHub Codespaces** (or any cloud host) by pulling from GitHub (`git pull origin main`).
- **No Automated Sync Scripts:** Do **not** use background file-watcher or auto-commit scripts; all commits and pushes must be explicit after changes are reviewed/tested locally.
- **Never** make permanent code edits only inside Codespaces or the cloud without syncing them back to the local repository.

## 2. Communication Style
- Always reply in **simple, plain English** (clear, direct, and beginner-friendly).

## 3. Project Architecture Quick Reference
- **Web Server & CRM API:** `server.py` (FastAPI, serves `/` and `/dashboard`)
- **Voice AI Worker:** `agent.py` (LiveKit Agents + Silero VAD + Deepgram/Sarvam + Gemini)
- **Database:** `db.py` (Neon PostgreSQL when `DATABASE_URL` is set; local SQLite `voicelead.db` fallback)
- **Codespaces Auto-Start:** `.devcontainer/devcontainer.json` runs `start.sh` on boot via `postStartCommand`
