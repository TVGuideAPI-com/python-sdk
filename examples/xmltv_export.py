"""A whole country as an XMLTV file for Kodi, Plex, Jellyfin, TiviMate or any IPTV player.
Run: TVG_KEY=tvg_live_... python examples/xmltv_export.py GB guide.xml
Docs: https://tvguideapi.com/documentation/xmltv"""
import sys

from tvguideapi import Client

tvg = Client(timeout=120)
xml = tvg.xmltv(country=sys.argv[1] if len(sys.argv) > 1 else "GB", days=7)
with open(sys.argv[2] if len(sys.argv) > 2 else "guide.xml", "w", encoding="utf-8") as f:
    f.write(xml)
print("Saved", len(xml), "characters")
