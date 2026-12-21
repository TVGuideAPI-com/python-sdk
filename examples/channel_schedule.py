"""One channel's day, slot by slot, with the series and episode where matched.
Run: TVG_KEY=tvg_free_... python examples/channel_schedule.py "BBC One"
Docs: https://tvguideapi.com/documentation/channels-search and https://tvguideapi.com/documentation/channels-id-schedule"""
import sys
from datetime import datetime, timedelta, timezone

from tvguideapi import Client

tvg = Client()
found = tvg.search_channels(sys.argv[1] if len(sys.argv) > 1 else "BBC One", country="GB")
if not found.data:
    sys.exit("No channel found")

# the free key reads yesterday; the paid plans read today and the days ahead
day = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
for slot in tvg.schedule(found.data[0]["id"], day, tz="Europe/London"):
    ep = slot.get("episode") or {}
    tag = f"S{ep.get('season', 0):02d}E{ep.get('number', 0):02d} {ep.get('name', '')}" if ep else ""
    print(slot["start"][11:16], f"{slot['title']:<40}", tag)
