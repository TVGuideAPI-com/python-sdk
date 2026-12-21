"""Keep your own copy of the guide in step: every listing that moved, appeared or went since your last run.
Run every few minutes from cron: TVG_KEY=tvg_live_... python examples/keep_in_sync.py
Docs: https://tvguideapi.com/documentation/changes"""
import os
from datetime import datetime, timedelta, timezone

from tvguideapi import Client

tvg = Client()
state = os.path.join(os.path.dirname(__file__), ".last-sync")
iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
since = open(state).read().strip() if os.path.exists(state) else iso(datetime.now(timezone.utc) - timedelta(hours=1))
started = iso(datetime.now(timezone.utc))

for change in tvg.paginate("/v1/changes", {"since": since, "country": "GB"}):
    print(change.get("change"), change.get("title", ""))  # apply it to your own store

with open(state, "w") as f:
    f.write(started)
