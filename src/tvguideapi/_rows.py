"""Listings as a table: one flat row per programme."""

from __future__ import annotations

from datetime import datetime, timezone, tzinfo
from typing import Any, Dict, Iterable, Iterator, Optional, Tuple, Union

__all__ = ["listing_rows"]


def _zone(tz: Union[str, tzinfo, None]) -> tzinfo:
    if tz is None:
        return timezone.utc
    if isinstance(tz, tzinfo):
        return tz
    from zoneinfo import ZoneInfo

    return ZoneInfo(tz)


def _time(v: Any) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return None


def _part(row: Dict[str, Any], key: str) -> Dict[str, Any]:
    v = row.get(key)
    return v if isinstance(v, dict) else {}


def _listings(items: Iterable[Any]) -> Iterator[Tuple[Dict[str, Any], Any, Any]]:
    """Each listing, with the channel it stands under: some answers put the channel around its programmes."""
    for x in items:
        if not isinstance(x, dict):
            raise ValueError("There are no programmes here. Rows come from answers that hold listings.")
        if "title" in x and "start" in x:
            yield x, x.get("channel"), x.get("channel_name")
        elif isinstance(x.get("slots"), list) or "now" in x or "next" in x:
            under = x["slots"] if isinstance(x.get("slots"), list) else [x.get("now"), x.get("next")]
            for slot in under:
                if isinstance(slot, dict):
                    yield slot, slot.get("channel") or x.get("channel"), slot.get("channel_name") or x.get("name")
        else:
            raise ValueError("There are no programmes here. Rows come from answers that hold listings.")


def listing_rows(listings: Iterable[Any], tz: Union[str, tzinfo, None] = None) -> Iterator[Dict[str, Any]]:
    """One flat row per programme, from any answer that holds listings: a schedule, the guide, now, next, tonight,
    live, premieres, a search, the archive or the airings of a show or film.

    Every row has the same keys, so it goes into ``pandas.DataFrame`` or ``csv.DictWriter`` as it is. What a listing
    does not give is ``None``. ``date``, ``start`` and ``stop`` are in ``tz``, or in UTC when it is left out.

    >>> for row in listing_rows(tvg.paginate("/v1/live", {"country": "GB"}), tz="Europe/London"):
    ...     print(row["start"], row["channel"], row["title"])
    """
    zone = _zone(tz)
    for x, channel_id, channel in _listings(listings):
        start, stop = _time(x.get("start")), _time(x.get("stop"))
        show, episode, flags = _part(x, "show"), _part(x, "episode"), _part(x, "flags")
        here = start.astimezone(zone) if start else None
        genres = [g["name"] for g in x.get("genres") or [] if isinstance(g, dict) and g.get("name")]
        yield {
            "channel_id": channel_id, "channel": channel,
            "date": here.date().isoformat() if here else None,
            "start": here.isoformat() if here else None,
            "stop": stop.astimezone(zone).isoformat() if stop else None,
            "minutes": round((stop - start).total_seconds() / 60) if start and stop else None,
            "title": x.get("title"), "description": x.get("description"),
            "genres": ", ".join(genres) or None,
            "show_id": show.get("id") or x.get("show_id"), "show": show.get("name"),
            "episode_id": episode.get("episode_id") or x.get("episode_id"),
            "season": episode.get("season"), "episode": episode.get("number"), "episode_name": episode.get("name"),
            "airing": _part(x, "airing").get("status"), "live": flags.get("live"),
            "listing_id": x.get("id") or x.get("listing"),
        }
