"""What is on now on every channel in a country, in one call.
Run: TVG_KEY=tvg_live_... python examples/whats_on_now.py GB
Docs: https://tvguideapi.com/documentation/countries-country-now"""
import sys

from tvguideapi import Client

tvg = Client()
for row in tvg.country_now(sys.argv[1] if len(sys.argv) > 1 else "GB"):
    now = row.get("now")
    if not now:
        continue
    nxt = (row.get("next") or {}).get("title", "")
    print(f"{row.get('name', row['channel']):<28} {now['title']:<40} {round(100 * now.get('progress', 0)):>3}%  then {nxt}")
