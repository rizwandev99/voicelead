"""
==============================================================================
FILE: phone/setup_vobiz.py — One-Time Vobiz SIP Trunk Setup Script
==============================================================================
What this file does (in simple English):
Registers your Vobiz phone service with LiveKit Cloud using Python (so you
don't have to install the `lk` command-line tool):
1. Outbound Trunk -> Lets Asha dial out to mobile numbers (`SIP_OUTBOUND_TRUNK_ID`).
2. Inbound Trunk + Dispatch Rule -> Routes incoming phone calls to `voicelead-agent`.

Usage:
  python phone/setup_vobiz.py                 # Creates both inbound + outbound
  python phone/setup_vobiz.py --outbound-only # Useful for Vobiz free trial testing
  python phone/setup_vobiz.py --inbound-only  # After KYC + DID purchase
==============================================================================
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from livekit.api import (
    CreateSIPDispatchRuleRequest,
    CreateSIPInboundTrunkRequest,
    CreateSIPOutboundTrunkRequest,
    LiveKitAPI,
    RoomAgentDispatch,
    RoomConfiguration,
    SIPDispatchRule,
    SIPDispatchRuleIndividual,
    SIPInboundTrunkInfo,
    SIPOutboundTrunkInfo,
)

# Allow importing config from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

load_dotenv()


def _require_env(keys: list[str]) -> dict[str, str]:
    """Reads required environment variables and exits cleanly if any are missing."""
    values = {k: os.getenv(k, "").strip() for k in keys}
    missing = [k for k, v in values.items() if not v]
    if missing:
        print("\n[Notice] Missing required .env variables for Vobiz SIP setup:")
        for k in missing:
            print(f"  - {k}")
        print("\nAdd these to your .env file (see .env.example) and run again.\n")
        sys.exit(1)
    return values


async def setup_vobiz(outbound: bool = True, inbound: bool = True) -> None:
    """Provisions Vobiz SIP trunks and dispatch rules in LiveKit Cloud."""
    required = ["LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET", "VOBIZ_PHONE_NUMBER"]
    if outbound:
        required.extend(["VOBIZ_SIP_DOMAIN", "VOBIZ_SIP_USERNAME", "VOBIZ_SIP_PASSWORD"])

    env = _require_env(required)
    phone_number = env["VOBIZ_PHONE_NUMBER"]

    api = LiveKitAPI(env["LIVEKIT_URL"], env["LIVEKIT_API_KEY"], env["LIVEKIT_API_SECRET"])
    try:
        if outbound:
            sip_domain = env["VOBIZ_SIP_DOMAIN"].removeprefix("sip://").removeprefix("sip:")
            print(f"[*] Creating Vobiz Outbound Trunk ({sip_domain})...")
            out_trunk = await api.sip.create_sip_outbound_trunk(
                CreateSIPOutboundTrunkRequest(
                    trunk=SIPOutboundTrunkInfo(
                        name="PumpCo Vobiz Outbound Trunk",
                        address=sip_domain,
                        numbers=[phone_number],
                        auth_username=env["VOBIZ_SIP_USERNAME"],
                        auth_password=env["VOBIZ_SIP_PASSWORD"],
                    )
                )
            )
            print(f"[+] Outbound Trunk created! Add this to .env:")
            print(f"    SIP_OUTBOUND_TRUNK_ID={out_trunk.sip_trunk_id}\n")

        if inbound:
            print(f"[*] Creating Vobiz Inbound Trunk for {phone_number}...")
            in_trunk = await api.sip.create_sip_inbound_trunk(
                CreateSIPInboundTrunkRequest(
                    trunk=SIPInboundTrunkInfo(
                        name="PumpCo Vobiz Inbound Trunk",
                        numbers=[phone_number],
                        allowed_addresses=["0.0.0.0/0"],
                    )
                )
            )
            print(f"[+] Inbound Trunk created: {in_trunk.sip_trunk_id}")

            print("[*] Creating Inbound Dispatch Rule -> voicelead-agent...")
            rule = await api.sip.create_sip_dispatch_rule(
                CreateSIPDispatchRuleRequest(
                    dispatch_rule=SIPDispatchRuleInfo_args(in_trunk.sip_trunk_id)
                )
            )
            print(f"[+] Dispatch Rule created: {rule.sip_dispatch_rule_id}")
            print("\n[Next Step in Vobiz Console]")
            print("  Point your Vobiz inbound SIP URI to your LiveKit SIP domain WITHOUT 'sip:'")
            print("  Example: <your-project-subdomain>.sip.livekit.cloud\n")
    finally:
        await api.aclose()


def SIPDispatchRuleInfo_args(trunk_id: str):
    """Builds the SIPDispatchRuleInfo payload for inbound Vobiz calls."""
    from livekit.api import SIPDispatchRuleInfo

    return SIPDispatchRuleInfo(
        name="PumpCo Vobiz Inbound Dispatch Rule",
        rule=SIPDispatchRule(
            dispatch_rule_individual=SIPDispatchRuleIndividual(room_prefix="phone-inbound-")
        ),
        trunk_ids=[trunk_id],
        room_config=RoomConfiguration(
            agents=[
                RoomAgentDispatch(
                    agent_name=config.AGENT_NAME,
                    metadata=json.dumps({"language": config.CALL_DEFAULT_LANGUAGE, "channel": "phone"}),
                )
            ]
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Setup Vobiz SIP trunks in LiveKit Cloud.")
    parser.add_argument("--outbound-only", action="store_true", help="Create only the outbound trunk")
    parser.add_argument("--inbound-only", action="store_true", help="Create only inbound trunk + dispatch rule")
    args = parser.parse_args()

    do_outbound = not args.inbound_only
    do_inbound = not args.outbound_only
    asyncio.run(setup_vobiz(outbound=do_outbound, inbound=do_inbound))


if __name__ == "__main__":
    main()
