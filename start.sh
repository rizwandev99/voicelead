#!/usr/bin/env bash
set -e

echo "Starting VoiceLead AI Worker (agent.py)..."
python agent.py start &
AGENT_PID=$!

trap "kill $AGENT_PID 2>/dev/null || true" EXIT

echo "Starting VoiceLead Web Server (server.py) on port 8000..."
uvicorn server:app --host 0.0.0.0 --port 8000
