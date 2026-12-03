#!/usr/bin/env bash
set -e

# Ensure pip --user binaries (like uvicorn) are on PATH in non-interactive shells
export PATH="$HOME/.local/bin:$PATH"

# Pull latest changes from GitHub on startup
git pull origin main --ff-only 2>/dev/null || true

# Stop any previous instances cleanly so port 8000 never conflicts on restart
pkill -f "agent.py start" 2>/dev/null || true
pkill -f "uvicorn server:app" 2>/dev/null || true

echo "Starting VoiceLead AI Worker (agent.py)..."
python agent.py start &
AGENT_PID=$!

trap "kill $AGENT_PID 2>/dev/null || true" EXIT

echo "Starting VoiceLead Web Server (server.py) on port 8000..."
uvicorn server:app --host 0.0.0.0 --port 8000
