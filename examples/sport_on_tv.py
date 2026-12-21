"""Football on TV in a country this week, with every channel showing each match and whether it is live.
Run: TVG_KEY=tvg_live_... python examples/sport_on_tv.py GB football
Docs: https://tvguideapi.com/documentation/events and https://tvguideapi.com/documentation/events-id-broadcasts"""
import sys

from tvguideapi import Client

tvg = Client()
args = sys.argv[1:] + ["GB", "football"][len(sys.argv) - 1:]
for e in tvg.events(country=args[0], sport=args[1], days=7):
    shows = e.get("channels") or e.get("broadcasts") or []
    names = [(b.get("channel") or b.get("name", "")) + (" (live)" if "live" in str(b.get("kind", "")) else "") for b in shows]
    print(e["start"][:16], f"{e['name']:<45}", f"{e.get('league') or '':<25}", ", ".join(names))
