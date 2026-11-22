import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.game_backend import InfraiClient, LiveEvent, PlayerAsset, moderation_decision, onboard_sending_domain


def main() -> None:
    asset = PlayerAsset("player-17", "asset-204", "", "A player-made castle")
    queue_item = moderation_decision(asset)
    print("moderation queue:", queue_item)
    event = LiveEvent("event-9", "Checkout Cup", "2026-11-01T18:00:00Z")
    print("live event:", event)
    client = InfraiClient(os.environ["INFRAI_API_KEY"])
    result = onboard_sending_domain(
        client, os.environ["INFRAI_DNS_ZONE_ID"], os.environ["SENDING_DOMAIN"],
        'v=spf1 include:send.infrai.cc ~all', os.environ["DKIM_NAME"],
        os.environ["DKIM_VALUE"], 'v=DMARC1; p=none; rua=mailto:dmarc@' + os.environ["SENDING_DOMAIN"],
    )
    print("domain verification:", result)


if __name__ == "__main__":
    main()
