"""Prime time tonight on every channel in a country, from 8 pm local time.
Run: TVG_KEY=tvg_live_... python examples/tonight_grid.py US 20
Docs: https://tvguideapi.com/documentation/countries-country-tonight"""
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from tvguideapi import Client

tvg = Client()
cc = sys.argv[1] if len(sys.argv) > 1 else "US"
for channel in tvg.country_tonight(cc, int(sys.argv[2]) if len(sys.argv) > 2 else 20):
    print(channel.get("name", channel.get("channel")))
    for slot in channel.get("slots", [])[:4]:
        # every time in the API is UTC; show it in the viewer's zone
        local = datetime.fromisoformat(slot["start"].replace("Z", "+00:00")).astimezone(ZoneInfo("America/New_York"))
        print("  ", local.strftime("%H:%M"), slot["title"])
