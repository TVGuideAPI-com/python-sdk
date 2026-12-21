"""A channel's past schedules from the archive (Archive plan).
Run: TVG_KEY=tvg_archive_... python examples/archive_history.py ch_32gwq228 2015-12-24 2015-12-26
Docs: https://tvguideapi.com/documentation/channels-id-history"""
import sys

from tvguideapi import Client

tvg = Client()
ch, start, end = (sys.argv[1:] + ["ch_32gwq228", "2015-12-24", "2015-12-26"][len(sys.argv) - 1:])[:3]
# any window of up to 31 days; long answers come in pages, paginate() follows them
for slot in tvg.paginate(f"/v1/channels/{ch}/history", {"from": start, "to": end}):
    print(slot["start"], slot["title"])
