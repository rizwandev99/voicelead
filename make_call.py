"""
What this file does:
Places an outbound telephone call using LiveKit SIP telephony.
Dispatches the VoiceLead agent worker to a dedicated room and initiates
a SIP call to the target phone number using the configured outbound SIP trunk.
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
    """Normalizes a phone number to E.164 format (defaults 10-digit Indian numbers to +91)."""
    digits = phone_number.strip().replace(" ", "").replace("-", "")
    if digits.isdigit() and len(digits) == 10:
        return f"+91{digits}"
    if not digits.startswith("+") or not digits[1:].isdigit() or len(digits) < 8:
        raise ValueError("Enter a valid phone number (e.g., +919926189005 or 10-digit mobile).")
    return digits


async def dial_outbound(phone_number: str, language: str = "hi") -> dict:
    """Dials an outbound phone call and joins the VoiceLead AI agent to the room."""
    if not config.SIP_OUTBOUND_TRUNK_ID or not config.SIP_OUTBOUND_TRUNK_ID.strip():
        raise RuntimeError(
            "Phone not configured. Set SIP_OUTBOUND_TRUNK_ID in environment variables."
        )

    clean_phone = normalize_phone_number(phone_number)
    lang = language if language in ("en", "hi") else config.CALL_DEFAULT_LANGUAGE
    room_name = f"call-{uuid.uuid4().hex[:8]}"
    participant_identity = f"phone-{clean_phone[-4:]}"

    print(f"[*] Preparing outbound phone call to {clean_phone} (Language: {lang})")
    print(f"[*] LiveKit room: {room_name}")

    api = LiveKitAPI(config.LIVEKIT_URL, config.LIVEKIT_API_KEY, config.LIVEKIT_API_SECRET)

    try:
        # 1. Initiate SIP call first and wait until the person answers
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

        # 2. Dispatch VoiceLead agent right after the call is answered so greeting plays to the caller
        meta = json.dumps({"language": lang, "channel": "phone", "phone": clean_phone})
        dispatch_req = CreateAgentDispatchRequest(
            agent_name=config.AGENT_NAME,
            room=room_name,
            metadata=meta,
        )
        print("[*] Dispatching VoiceLead agent worker...")
        await api.agent_dispatch.create_dispatch(dispatch_req)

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
        await api.aclose()


def main():
    """Parses command line arguments and executes the dialer."""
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
