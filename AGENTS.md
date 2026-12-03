# Agent Rules & Workflow (`evolvworks` / VoiceLead)

## 1. Local-First & AI Auto-Sync Rule (Mandatory)
- **Your local machine (`c:\Users\rizwan\Desktop\evolvworks`) is always the primary source of truth.**
- **After every task completed by the AI, the AI must automatically:**
  1. Edit and test files **locally** on the user's computer first.
  2. Run `git add`, `git commit` (with a clear task-specific message), and `git push origin main` to **GitHub** (`rizwandev99/voicelead`) right away—without asking the user.
  3. Sync **GitHub Codespaces** (by pulling `git pull origin main` if a Codespace is active, and `start.sh` also pulls automatically on Codespace boot).
- **No Background Watcher Scripts:** Do **not** create or run background file-watcher scripts. The AI handles committing, pushing, and syncing directly at the end of every task.
- **Never** make permanent code edits only inside Codespaces or the cloud without syncing them back to the local repository.

## 2. Communication Style
- Always reply in **simple, plain English** (clear, direct, and beginner-friendly).

## 3. Project Architecture Quick Reference
- **Web Server & CRM API:** `server.py` (FastAPI, serves `/` and `/dashboard`)
- **Voice AI Worker:** `agent.py` (LiveKit Agents + Silero VAD + Deepgram/Sarvam + Gemini)
- **Database:** `db.py` (Neon PostgreSQL when `DATABASE_URL` is set; local SQLite `voicelead.db` fallback)
- **Codespaces Auto-Start:** `.devcontainer/devcontainer.json` runs `start.sh` on boot via `postStartCommand`
