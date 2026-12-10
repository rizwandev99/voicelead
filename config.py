"""
==============================================================================
FILE: config.py — Central Settings & Language Configuration
==============================================================================
What this file does (in simple English):
1. Reads secret API keys and settings from your `.env` file (or cloud env vars).
2. Keeps all model names, URLs, and passwords in ONE place so other files don't
   have to hardcode them.
3. Maps each language ("en" for English, "hi" for Hindi/Hinglish) to the right
   Speech-to-Text (listening) and Text-to-Speech (speaking) provider.
==============================================================================
"""

import os
from dotenv import load_dotenv

# Step 1: Load variables from the local `.env` file into os.environ (if `.env` exists)
load_dotenv()

# Step 2: LiveKit Cloud credentials (used to create rooms, tokens, and SIP calls)
LIVEKIT_URL = os.getenv("LIVEKIT_URL", "")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "")

# Step 3: AI service API keys (Google Gemini = brain, Deepgram = English voice, Sarvam = Hindi voice)
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY", "")
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")

# Step 4: Which LLM brain and LiveKit worker name to use
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash")  # Fast Gemini model for low voice delay
AGENT_NAME = "voicelead-agent"  # Must match the agent name LiveKit dispatches to rooms

# Step 5: Internal CRM API, database, and Voice Activity Detection (VAD) settings
CRM_API_URL = os.getenv("CRM_API_URL", "http://localhost:8000")
CRM_API_KEY = os.getenv("CRM_API_KEY", "voicelead_crm_secret_key_8f3a9b1c7d2e")  # Protects POST /api/calls
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "admin123")
DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "en")
CRM_WEBHOOK_URL = os.getenv("CRM_WEBHOOK_URL", "")  # Optional external CRM (e.g. HubSpot/Zapier)
DATABASE_URL = os.getenv("DATABASE_URL", "")  # If set -> Neon Postgres; if empty -> local SQLite
ENABLE_VAD = os.getenv("ENABLE_VAD", "true").lower() in ("1", "true", "yes")  # Detects when caller speaks/interrupts

# Step 6: Outbound phone call (SIP) settings for Vobiz
SIP_OUTBOUND_TRUNK_ID = os.getenv("SIP_OUTBOUND_TRUNK_ID", "")
CALL_DEFAULT_LANGUAGE = os.getenv("CALL_DEFAULT_LANGUAGE", "hi")

# Step 7: Language provider map
# - English ("en") uses Deepgram: Nova-3 (STT = speech-to-text) + Aura-2 (TTS = text-to-speech)
# - Hindi/Hinglish ("hi") uses Sarvam AI: Saaras v4 (STT) + Bulbul v3 with "simran" voice (TTS)
LANGUAGES = {
    "en": {
        "stt_provider": "deepgram",
        "stt_language": "en-US",
        "stt_model": "nova-3",
        "tts_provider": "deepgram",
        "tts_model": "aura-2-andromeda-en",
        "greeting": (
            "Hello, this is Asha from PumpCo. This call may be recorded for quality. "
            "Is this a good time to talk for two minutes?"
        ),
    },
    "hi": {
        "stt_provider": "sarvam",
        "stt_language": "hi-IN",
        "stt_model": "saaras:v4",
        "tts_provider": "sarvam",
        "tts_model": "bulbul:v3",
        "tts_speaker": "simran",
        "greeting": (
            "नमस्ते, मैं पम्पको से आशा बात कर रही हूँ। गुणवत्ता के लिए यह कॉल रिकॉर्ड हो सकती है। "
            "क्या अभी दो मिनट बात करने का सही समय है?"
        ),
    },
}


def get_language_config(lang_code: str = "en") -> dict:
    """Returns the speech and greeting settings for 'en' or 'hi' (defaults to 'en' if unknown)."""
    code = (lang_code or DEFAULT_LANGUAGE).lower()
    return LANGUAGES.get(code, LANGUAGES["en"])
