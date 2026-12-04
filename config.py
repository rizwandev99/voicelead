"""
What this file does:
Loads configuration from .env and exposes API keys, service settings,
and the language provider mappings (Deepgram for English, Sarvam for Hindi).
This is the single place where voice models and providers are configured.
"""

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# LiveKit connection credentials
LIVEKIT_URL = os.getenv("LIVEKIT_URL", "")
LIVEKIT_API_KEY = os.getenv("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "")

# AI service API keys
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY", "")
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")

# Model settings
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash")
AGENT_NAME = "voicelead-agent"

# Internal CRM and security
CRM_API_URL = os.getenv("CRM_API_URL", "http://localhost:8000")
CRM_API_KEY = os.getenv("CRM_API_KEY", "voicelead_crm_secret_key_8f3a9b1c7d2e")
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "admin123")
DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "en")
CRM_WEBHOOK_URL = os.getenv("CRM_WEBHOOK_URL", "")
DATABASE_URL = os.getenv("DATABASE_URL", "")
ENABLE_VAD = os.getenv("ENABLE_VAD", "true").lower() in ("1", "true", "yes")

# Phone / SIP settings
SIP_OUTBOUND_TRUNK_ID = os.getenv("SIP_OUTBOUND_TRUNK_ID", "")
CALL_DEFAULT_LANGUAGE = os.getenv("CALL_DEFAULT_LANGUAGE", "hi")

# Language configuration dictionary
# English uses Deepgram (Nova-3 STT + Aura TTS)
# Hindi uses Sarvam AI (Saaras STT + Bulbul TTS)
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
    """Returns the speech and greeting configuration for the requested language code."""
    code = (lang_code or DEFAULT_LANGUAGE).lower()
    return LANGUAGES.get(code, LANGUAGES["en"])
