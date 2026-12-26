"""Football on TV in a country this week, with every channel that shows each match live.
Run: TVG_KEY=tvg_live_... python examples/sport_on_tv.py GB football
Docs: https://tvguideapi.com/documentation/events and https://tvguideapi.com/documentation/events-id-broadcasts"""
import sys
from datetime import date, timedelta

from tvguideapi import Client

tvg = Client()
args = sys.argv[1:] + ["GB", "football"][len(sys.argv) - 1:]
week = {"from": date.today().isoformat(), "to": (date.today() + timedelta(days=7)).isoformat()}
for e in tvg.paginate("/v1/events", {"country": args[0], "sport": args[1], "include": "broadcasts", **week}):
    live = dict.fromkeys(b["channel_name"] for b in e.get("broadcasts") or [] if b.get("status") == "live")
    league = (e.get("league") or {}).get("name") or ""
    print(e["start"][:16], f"{e['name']:<45}", f"{league:<25}", ", ".join(str(n) for n in live))
