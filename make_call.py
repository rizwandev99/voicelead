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


async def dial_outbound(phone_number: str, language: str = "hi"):
    """Dials an outbound phone call and joins the VoiceLead AI agent to the room."""
    # Check if SIP trunk is configured
    if not config.SIP_OUTBOUND_TRUNK_ID or not config.SIP_OUTBOUND_TRUNK_ID.strip():
        print(
            "\n[Notice] Phone not configured. Fill SIP_OUTBOUND_TRUNK_ID in .env. "
            "See README Phone section for SIP trunking setup.\n"
        )
        return

    room_name = f"call-{uuid.uuid4().hex[:8]}"
    clean_phone = phone_number.strip()
    participant_identity = f"phone-{clean_phone[-4:]}"

    print(f"[*] Preparing outbound phone call to {clean_phone} (Language: {language})")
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
        meta = json.dumps({"language": language, "channel": "phone", "phone": clean_phone})
        dispatch_req = CreateAgentDispatchRequest(
            agent_name=config.AGENT_NAME,
            room=room_name,
            metadata=meta,
        )
        print("[*] Dispatching VoiceLead agent worker...")
        await api.agent_dispatch.create_dispatch(dispatch_req)

    except Exception as e:
        print(f"[-] Phone call failed: {e}")
        logger.error(f"SIP Call error: {e}")
    finally:
        await api.aclose()


def main():
    """Parses command line arguments and executes the dialer."""
    if len(sys.argv) < 2:
        print("\nUsage: python make_call.py <phone_number_with_country_code> [language_code]")
        print("Example: python make_call.py +919876543210 hi\n")
        # Check if SIP trunk is configured even without arguments to guide user
        if not config.SIP_OUTBOUND_TRUNK_ID:
            print("[Notice] Phone not configured. Fill SIP_OUTBOUND_TRUNK_ID in .env. See README Phone section.\n")
        return

    phone = sys.argv[1]
    lang = sys.argv[2] if len(sys.argv) > 2 else config.CALL_DEFAULT_LANGUAGE
    asyncio.run(dial_outbound(phone, lang))


if __name__ == "__main__":
    main()
