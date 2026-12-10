"""
==============================================================================
FILE: make_call.py — Outbound Phone Dialer (LiveKit SIP + Vobiz)
==============================================================================
What this file does (in simple English):
Places a real outbound phone call to a mobile number.
Used in two ways:
1. Called by `server.py` when someone clicks "Call Phone" on the web UI.
2. Run directly from the terminal: `python make_call.py +919876543210 hi`

How it avoids silence when the user picks up:
It dispatches the AI agent (`agent.py`) FIRST so the speech models warm up
while the phone is still ringing, then dials the phone via SIP.
==============================================================================
"""

import sys
import json
import uuid
import asyncio
import logging
from livekit.api import (
    LiveKitAPI,
    CreateAgentDispatchRequest,
    CreateSIPParticipantRequest,
)
import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("voicelead-phone")


def normalize_phone_number(phone_number: str) -> str:
    """Converts 10-digit Indian numbers (e.g. 9926189005) to E.164 format (+919926189005)."""
    digits = phone_number.strip().replace(" ", "").replace("-", "")
    if digits.isdigit() and len(digits) == 10:
        return f"+91{digits}"
    if not digits.startswith("+") or not digits[1:].isdigit() or len(digits) < 8:
        raise ValueError("Enter a valid phone number (e.g., +919926189005 or 10-digit mobile).")
    return digits


async def dial_outbound(phone_number: str, language: str = "hi") -> dict:
    """Creates a LiveKit room, dispatches Asha first, and dials the target phone via Vobiz SIP."""
    if not config.SIP_OUTBOUND_TRUNK_ID or not config.SIP_OUTBOUND_TRUNK_ID.strip():
        raise RuntimeError(
            "Phone not configured. Set SIP_OUTBOUND_TRUNK_ID in environment variables."
        )

    clean_phone = normalize_phone_number(phone_number)
    lang = language if language in ("en", "hi") else config.CALL_DEFAULT_LANGUAGE
    room_name = f"call-{uuid.uuid4().hex[:8]}"
    # Use only last 4 digits in participant identity for privacy
    participant_identity = f"phone-{clean_phone[-4:]}"

    print(f"[*] Preparing outbound phone call to {clean_phone} (Language: {lang})")
    print(f"[*] LiveKit room: {room_name}")

    api = LiveKitAPI(config.LIVEKIT_URL, config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET)

    try:
        # Step 1: Dispatch VoiceLead agent FIRST so worker + AI models warm up while phone rings
        meta = json.dumps({"language": lang, "channel": "phone", "phone": clean_phone})
        dispatch_req = CreateAgentDispatchRequest(
            agent_name=config.AGENT_NAME,
            room=room_name,
            metadata=meta,
        )
        print("[*] Dispatching VoiceLead agent worker...")
        await api.agent_dispatch.create_dispatch(dispatch_req)

        # Step 2: Dial the phone over Vobiz SIP trunk and wait until the person answers
        sip_req = CreateSIPParticipantRequest(
            sip_trunk_id=config.SIP_OUTBOUND_TRUNK_ID,
            sip_call_to=clean_phone,
            room_name=room_name,
            participant_identity=participant_identity,
            wait_until_answered=True,
        )

        print("[*] Dialing SIP participant via trunk... waiting for answer...")
        participant_info = await api.sip.create_sip_participant(sip_req)
        print(f"[+] Call answered! SIP Participant ID: {participant_info.participant_id}")

        return {
            "status": "answered",
            "room": room_name,
            "participant_id": participant_info.participant_id,
            "phone": clean_phone,
            "language": lang,
        }

    except Exception as e:
        print(f"[-] Phone call failed: {e}")
        logger.error(f"SIP Call error: {e}")
        raise
    finally:
        # Always close the LiveKit API HTTP client cleanly
        await api.aclose()


def main():
    """CLI entrypoint: lets you trigger a test call straight from the command line."""
    if len(sys.argv) < 2:
        print("\nUsage: python make_call.py <phone_number_with_country_code> [language_code]")
        print("Example: python make_call.py +919876543210 hi\n")
        if not config.SIP_OUTBOUND_TRUNK_ID:
            print("[Notice] Phone not configured. Fill SIP_OUTBOUND_TRUNK_ID in .env. See README Phone section.\n")
        return

    phone = sys.argv[1]
    lang = sys.argv[2] if len(sys.argv) > 2 else config.CALL_DEFAULT_LANGUAGE
    try:
        asyncio.run(dial_outbound(phone, lang))
    except Exception as e:
        print(f"\n[Notice] {e}\n")


if __name__ == "__main__":
    main()
