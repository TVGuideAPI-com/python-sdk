"""Yesterday on one channel as a spreadsheet: a row for each programme, in the channel's own time. Runs on the free key.
Run: TVG_KEY=... python examples/yesterday_to_csv.py "BBC One" GB Europe/London
Docs: https://tvguideapi.com/documentation/channels-id-schedule"""
import csv
import sys
from datetime import datetime, timedelta, timezone

from tvguideapi import Client

name, country, zone = (sys.argv[1:] + ["BBC One", "GB", "Europe/London"][len(sys.argv) - 1:])[:3]
tvg = Client()
found = tvg.search_channels(name, country=country).data
if not found:
    sys.exit("No channel found")
day = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
rows = tvg.schedule(found[0]["id"], day, tz=zone).rows(tz=zone)
if not rows:
    sys.exit(f"No programmes are held for {found[0]['name']} on {day}")
with open(f"{day}.csv", "w", newline="", encoding="utf-8") as f:
    out = csv.DictWriter(f, rows[0].keys())
    out.writeheader()
    out.writerows(rows)
print(f"{len(rows)} programmes of {found[0]['name']} are in {day}.csv")
