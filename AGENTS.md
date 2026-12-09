# Agent Rules & Workflow (`evolvworks` / VoiceLead)

## 1. Confirm First & Share Best-Practice Options (Mandatory)
- **Always confirm with the user before starting any task or making code changes**—wait for the user's approval first.
- Before implementing anything, present **clear suggestions and options** based on **up-to-date, current-year industry standards, latest stable tools/libraries, and modern best practices** (avoiding outdated or deprecated approaches), including pros/cons and a clear recommendation so the user can choose the best approach.

## 2. Local-First & AI Auto-Sync Rule (Mandatory)
- **Your local machine (`c:\Users\rizwan\Desktop\evolvworks`) is always the primary source of truth.**
- **After every approved task completed by the AI, the AI must automatically:**
  1. Edit and test files **locally** on the user's computer first.
  2. Run `git add`, `git commit` (with a clear task-specific message), and `git push origin main` to **GitHub** (`rizwandev99/voicelead`) right away—without asking the user.
  3. **Deploy to Railway:** Because the Railway Trial workspace does not auto-deploy on GitHub pushes, open Railway (`friendly-tranquility` → `voicelead`) and trigger **Open command palette (`Ctrl+K`) → `Deploy latest commit`** right after pushing code changes to `main` (unless Railway is intentionally paused).
  4. Sync **GitHub Codespaces** (by pulling `git pull origin main` if a Codespace is active, and `start.sh` also pulls automatically on Codespace boot).
- **No Background Watcher Scripts:** Do **not** create or run background file-watcher scripts. The AI handles committing, pushing, and syncing directly at the end of every task.
- **Never** make permanent code edits only inside Codespaces or the cloud without syncing them back to the local repository.

## 3. Communication Style
- Always reply in **simple, plain English** (clear, direct, and beginner-friendly).

## 4. Session Memory & Project Architecture (`STATUS.md`)
- **Read `STATUS.md` First:** At the start of every new session, read `STATUS.md` to get full context on past fixes, live URLs, and non-secret accounts (`GitHub: rizwandev99`, `Railway: Qwerty Man / qwertymanx025@gmail.com`, `Neon: evolvworks`).
- **Web Server & CRM API:** `server.py` (FastAPI, serves `/` and `/dashboard`)
- **Voice AI Worker:** `agent.py` (LiveKit Agents + Silero VAD + Deepgram/Sarvam + Gemini)
- **Database:** `db.py` (Neon PostgreSQL when `DATABASE_URL` is set; local SQLite `voicelead.db` fallback)
- **Codespaces Auto-Start:** `.devcontainer/devcontainer.json` runs `start.sh` on boot via `postStartCommand`
