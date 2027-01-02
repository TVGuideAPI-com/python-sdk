"""The TV Guide API client.

    from tvguideapi import Client
    tvg = Client()                       # reads TVG_KEY from the environment
    for row in tvg.country_now("GB"):
        print(row["name"], row["now"]["title"])

Every method returns a Response: ``.data`` is the answer, ``.meta`` the paging and timing, ``.rate_limit`` what is
left. Every time in an answer is UTC. Full reference: https://tvguideapi.com/documentation
"""

from __future__ import annotations

import gzip
import hashlib
import hmac
import http.client
import json
import os
import platform
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import tzinfo
from typing import Any, Callable, Dict, Iterator, List, Mapping, Optional, Tuple, Union

from ._rows import listing_rows
from .errors import (
    ApiError,
    AuthenticationError,
    NotFoundError,
    RateLimitError,
    UpgradeRequiredError,
    ValidationError,
)

VERSION = "1.3.0"
BASE_URL = "https://api.tvguideapi.com"

# A transport sends one request: (method, url, headers, body) -> (status, headers with lower-case names, body bytes).
Transport = Callable[[str, str, Dict[str, str], Optional[bytes]], Tuple[int, Dict[str, str], bytes]]


def urllib_transport(timeout: float = 30.0) -> Transport:
    """The default transport: the standard library, HTTPS only, gzip accepted. No other packages needed."""

    def send(method: str, url: str, headers: Dict[str, str], body: Optional[bytes]) -> Tuple[int, Dict[str, str], bytes]:
        if not url.startswith("https://"):
            raise ValueError("Only HTTPS is used")
        req = urllib.request.Request(url, data=body, method=method, headers={**headers, "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (https checked above)
                status, hdrs, raw = r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
        except urllib.error.HTTPError as e:
            status, hdrs, raw = e.code, {k.lower(): v for k, v in e.headers.items()}, e.read()
        except (OSError, http.client.HTTPException) as e:  # no connection, or one that stopped part way
            raise ApiError(f"Could not reach the API: {getattr(e, 'reason', e)}", 0, "network") from e
        if hdrs.get("content-encoding") == "gzip":
            raw = gzip.decompress(raw)
        return status, hdrs, raw

    return send


@dataclass
class Response:
    """One answer: data (a list or one object), meta (count, next cursor, took_ms) and what your plan has left.
    https://tvguideapi.com/documentation/paging"""

    data: Any
    meta: Dict[str, Any]
    status: int
    headers: Dict[str, str] = field(default_factory=dict)

    @property
    def rate_limit(self) -> Dict[str, Optional[int]]:
        def n(h: str) -> Optional[int]:
            v = self.headers.get(h)
            return int(v) if v is not None and v.lstrip("-").isdigit() else None

        return {"limit": n("x-ratelimit-limit"), "remaining": n("x-ratelimit-remaining"),
                "reset": n("x-ratelimit-reset"), "quota_remaining": n("x-quota-remaining")}

    @property
    def next(self) -> Optional[str]:
        """The cursor for the next page, or None on the last."""
        c = self.meta.get("next")
        return c if isinstance(c, str) and c else None

    @property
    def cached(self) -> bool:
        return self.headers.get("x-cache", "").upper() == "HIT"

    def rows(self, tz: Union[str, tzinfo, None] = None) -> List[Dict[str, Any]]:
        """The programmes of this answer as a table, one flat row each with the same keys, ready for pandas or a CSV
        file. Times are in ``tz``, such as "Europe/London", or in UTC. For every page: listing_rows(tvg.paginate(...))."""
        return list(listing_rows(self, tz))

    def __iter__(self) -> Iterator[Any]:
        if isinstance(self.data, list):
            return iter(self.data)
        return iter([] if self.data is None else [self.data])

    def __len__(self) -> int:
        return len(self.data) if isinstance(self.data, list) else (0 if self.data is None else 1)


def verify_webhook(raw_body: bytes, signature_header: str, secret: str, tolerance_s: int = 300) -> bool:
    """Check a webhook call is ours. Each call carries X-TVG-Signature: t=<unix time>,v1=<hex>, the HMAC-SHA256 of
    "<t>.<raw body>" with your webhook's secret. Older calls than tolerance_s are refused.
    https://tvguideapi.com/documentation/webhook-events"""
    parts = dict(p.split("=", 1) for p in signature_header.split(",") if "=" in p)
    try:
        t = int(parts.get("t", "0").strip())
    except ValueError:
        return False
    v1 = parts.get("v1", "").strip()
    if t <= 0 or not v1 or abs(time.time() - t) > tolerance_s:
        return False
    body = raw_body if isinstance(raw_body, bytes) else str(raw_body).encode()
    want = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, v1)


class Client:
    """The TV Guide API. ``api_key`` defaults to the TVG_KEY environment variable.
    Get a free key at https://tvguideapi.com/account"""

    def __init__(self, api_key: Optional[str] = None, *, base_url: str = BASE_URL, timeout: float = 30.0,
                 retries: int = 2, transport: Optional[Transport] = None):
        key = (api_key or os.environ.get("TVG_KEY") or "").strip()
        if not key:
            raise ValueError("An API key is needed: get a free one at https://tvguideapi.com/account")
        self._key = key
        self._base = base_url.rstrip("/")
        self._retries = max(0, retries)
        self._send = transport or urllib_transport(timeout)

    # ------------------------------------------------------------------ channels

    def channels(self, **params: Any) -> Response:
        """Every channel, filtered by country, category or logo. https://tvguideapi.com/documentation/channels"""
        return self.get("/v1/channels", params)

    def search_channels(self, q: str, **params: Any) -> Response:
        """Find a channel by name. https://tvguideapi.com/documentation/channels-search"""
        return self.get("/v1/channels/search", {"q": q, **params})

    def match_channels(self, names: Union[str, List[str]], **params: Any) -> Response:
        """Match your own channel list: up to 50 names in one call, each with its channel and a verdict of sure, check or not_found. https://tvguideapi.com/documentation/channels-match"""
        return self.get("/v1/channels/match", {"names": names if isinstance(names, str) else "|".join(names), **params})

    def channel(self, id: str, **params: Any) -> Response:
        """One channel. https://tvguideapi.com/documentation/channels-id"""
        return self.get(f"/v1/channels/{_q(id)}", params)

    def schedule(self, id: str, date: Optional[str] = None, **params: Any) -> Response:
        """A channel's day, slot by slot. https://tvguideapi.com/documentation/channels-id-schedule"""
        return self.get(f"/v1/channels/{_q(id)}/schedule", {"date": date, **params})

    def channel_now(self, id: str, **params: Any) -> Response:
        """Now and next on a channel. https://tvguideapi.com/documentation/channels-id-now"""
        return self.get(f"/v1/channels/{_q(id)}/now", params)

    def channel_next(self, id: str, count: int = 3) -> Response:
        """The next programmes on a channel. https://tvguideapi.com/documentation/channels-id-next"""
        return self.get(f"/v1/channels/{_q(id)}/next", {"count": count})

    def free_view(self, id: str) -> Response:
        """Where to watch a channel free. https://tvguideapi.com/documentation/channels-id-free-view"""
        return self.get(f"/v1/channels/{_q(id)}/free-view")

    def history(self, id: str, from_: str, to: str, **params: Any) -> Response:
        """A channel's past schedules, up to 31 days a call (Archive plan). https://tvguideapi.com/documentation/channels-id-history"""
        return self.get(f"/v1/channels/{_q(id)}/history", {"from": from_, "to": to, **params})

    def channel_coverage(self, id: str) -> Response:
        """How far back and ahead a channel's guide runs, and which days are missing. https://tvguideapi.com/documentation/channels-id-coverage"""
        return self.get(f"/v1/channels/{_q(id)}/coverage")

    def channel_insights(self, id: str, **params: Any) -> Response:
        """How a channel schedules: new and repeat, live, and its main series. https://tvguideapi.com/documentation/channels-id-insights"""
        return self.get(f"/v1/channels/{_q(id)}/insights", params)

    # ----------------------------------------------------------------- countries

    def countries(self) -> Response:
        """Every country with its channel counts. https://tvguideapi.com/documentation/countries"""
        return self.get("/v1/countries")

    def country(self, cc: str) -> Response:
        """One country and how full its data is. https://tvguideapi.com/documentation/countries-country"""
        return self.get(f"/v1/countries/{_cc(cc)}")

    def country_channels(self, cc: str, **params: Any) -> Response:
        """Every channel in a country. https://tvguideapi.com/documentation/countries-country-channels"""
        return self.get(f"/v1/countries/{_cc(cc)}/channels", params)

    def country_now(self, cc: str, **params: Any) -> Response:
        """What is on now on every channel in a country. https://tvguideapi.com/documentation/countries-country-now"""
        return self.get(f"/v1/countries/{_cc(cc)}/now", params)

    def country_tonight(self, cc: str, from_hour: Optional[int] = None, **params: Any) -> Response:
        """Prime time tonight on every channel in a country. https://tvguideapi.com/documentation/countries-country-tonight"""
        return self.get(f"/v1/countries/{_cc(cc)}/tonight", {"from_hour": from_hour, **params})

    def country_coverage(self, cc: str, date: Optional[str] = None) -> Response:
        """How full a country's data is on a day. https://tvguideapi.com/documentation/countries-country-coverage"""
        return self.get(f"/v1/countries/{_cc(cc)}/coverage", {"date": date})

    def country_coverage_history(self, cc: str, **params: Any) -> Response:
        """How complete past months are, by country or channel. https://tvguideapi.com/documentation/countries-country-coverage-history"""
        return self.get(f"/v1/countries/{_cc(cc)}/coverage/history", params)

    def country_insights(self, cc: str, **params: Any) -> Response:
        """What a country's TV is made up of, and how that has changed. https://tvguideapi.com/documentation/countries-country-insights"""
        return self.get(f"/v1/countries/{_cc(cc)}/insights", params)

    # ------------------------------------------------------------------ the guide

    def guide(self, **params: Any) -> Response:
        """A guide grid for up to 50 channels, or a country. https://tvguideapi.com/documentation/guide"""
        return self.get("/v1/guide", params)

    def now(self, **params: Any) -> Response:
        """What is on now across channels or countries. https://tvguideapi.com/documentation/now"""
        return self.get("/v1/now", params)

    def next_up(self, **params: Any) -> Response:
        """What comes next across channels or countries. https://tvguideapi.com/documentation/next"""
        return self.get("/v1/next", params)

    def genres(self) -> Response:
        """One fixed list of genres for every channel and country. https://tvguideapi.com/documentation/genres"""
        return self.get("/v1/genres")

    def listing(self, id: str) -> Response:
        """One programme slot. https://tvguideapi.com/documentation/listings-id"""
        return self.get(f"/v1/listings/{_q(id)}")

    def search_listings(self, q: str, **params: Any) -> Response:
        """Search the listings by words. https://tvguideapi.com/documentation/listings-search"""
        return self.get("/v1/listings/search", {"q": q, **params})

    def premieres(self, **params: Any) -> Response:
        """New series and season premieres. https://tvguideapi.com/documentation/premieres"""
        return self.get("/v1/premieres", params)

    def live(self, **params: Any) -> Response:
        """Programmes airing live. https://tvguideapi.com/documentation/live"""
        return self.get("/v1/live", params)

    def upcoming(self, **params: Any) -> Response:
        """What starts next among everything you follow, soonest first. https://tvguideapi.com/documentation/upcoming"""
        return self.get("/v1/upcoming", params)

    def films(self, country: str, **params: Any) -> Response:
        """Films on TV in a country. https://tvguideapi.com/documentation/films"""
        return self.get("/v1/films", {"country": country, **params})

    def film(self, id: str, **params: Any) -> Response:
        """One film, with its next showing when you name a country. https://tvguideapi.com/documentation/films-id"""
        return self.get(f"/v1/films/{_q(id)}", params)

    def film_airings(self, id: str, country: str, **params: Any) -> Response:
        """When a film is on over the next days. https://tvguideapi.com/documentation/films-id-airings"""
        return self.get(f"/v1/films/{_q(id)}/airings", {"country": country, **params})

    def film_ledger(self, id: str, **params: Any) -> Response:
        """How often a film has been on TV, by country, year and channel. https://tvguideapi.com/documentation/films-id-ledger"""
        return self.get(f"/v1/films/{_q(id)}/ledger", params)

    def changes(self, since: str, **params: Any) -> Response:
        """Every listing that moved, appeared or went since a time. https://tvguideapi.com/documentation/changes"""
        return self.get("/v1/changes", {"since": since, **params})

    def exports(self, **params: Any) -> Response:
        """The nightly bulk files (Complete plan). https://tvguideapi.com/documentation/exports"""
        return self.get("/v1/exports", params)

    def download_export(self, day: str, file: str, save_to: str) -> int:
        """Download one nightly file. https://tvguideapi.com/documentation/exports-day-file"""
        body = self.raw(f"/v1/exports/{_q(day)}/{_q(file)}")
        with open(save_to, "wb") as f:
            f.write(body)
        return len(body)

    # --------------------------------------------------------- shows and episodes

    def search_shows(self, q: str, **params: Any) -> Response:
        """Find a show by name. https://tvguideapi.com/documentation/shows-search"""
        return self.get("/v1/shows/search", {"q": q, **params})

    def show(self, id: str) -> Response:
        """One show. https://tvguideapi.com/documentation/shows-id"""
        return self.get(f"/v1/shows/{_q(id)}")

    def show_episodes(self, id: str, **params: Any) -> Response:
        """A show's episodes. https://tvguideapi.com/documentation/shows-id-episodes"""
        return self.get(f"/v1/shows/{_q(id)}/episodes", params)

    def show_cast(self, id: str) -> Response:
        """A show's cast. https://tvguideapi.com/documentation/shows-id-cast"""
        return self.get(f"/v1/shows/{_q(id)}/cast")

    def search_people(self, q: str, **params: Any) -> Response:
        """Find an actor or presenter by name. https://tvguideapi.com/documentation/people-search"""
        return self.get("/v1/people/search", {"q": q, **params})

    def person_shows(self, id: str, **params: Any) -> Response:
        """Every show a person is in, and the parts they play. https://tvguideapi.com/documentation/people-id-shows"""
        return self.get(f"/v1/people/{_q(id)}/shows", params)

    def show_airings(self, id: str, **params: Any) -> Response:
        """Where and when a show airs next. https://tvguideapi.com/documentation/shows-id-airings"""
        return self.get(f"/v1/shows/{_q(id)}/airings", params)

    def show_history(self, id: str, **params: Any) -> Response:
        """Every past airing of a show (Archive plan). https://tvguideapi.com/documentation/shows-id-history"""
        return self.get(f"/v1/shows/{_q(id)}/history", params)

    def show_countries(self, id: str) -> Response:
        """Every country a show has been on in, with its titles there. https://tvguideapi.com/documentation/shows-id-countries"""
        return self.get(f"/v1/shows/{_q(id)}/countries")

    def show_ledger(self, id: str, **params: Any) -> Response:
        """How often a show has been on, in total, by channel or by episode. https://tvguideapi.com/documentation/shows-id-ledger"""
        return self.get(f"/v1/shows/{_q(id)}/ledger", params)

    def episode(self, id: str) -> Response:
        """One episode. https://tvguideapi.com/documentation/episodes-id"""
        return self.get(f"/v1/episodes/{_q(id)}")

    def episode_airings(self, id: str, **params: Any) -> Response:
        """Where and when an episode airs. https://tvguideapi.com/documentation/episodes-id-airings"""
        return self.get(f"/v1/episodes/{_q(id)}/airings", params)

    def streaming(self, **params: Any) -> Response:
        """Streaming services. https://tvguideapi.com/documentation/streaming"""
        return self.get("/v1/streaming", params)

    def networks(self, **params: Any) -> Response:
        """TV networks. https://tvguideapi.com/documentation/networks"""
        return self.get("/v1/networks", params)

    def network_shows(self, id: str, **params: Any) -> Response:
        """A network's shows. https://tvguideapi.com/documentation/networks-id-shows"""
        return self.get(f"/v1/networks/{_q(id)}/shows", params)

    # --------------------------------------------------------------------- sport

    def sports(self) -> Response:
        """The sports held. https://tvguideapi.com/documentation/sports"""
        return self.get("/v1/sports")

    def sports_airings(self, **params: Any) -> Response:
        """Which matches are on your channels, and when. https://tvguideapi.com/documentation/sports-airings"""
        return self.get("/v1/sports/airings", params)

    def leagues(self, **params: Any) -> Response:
        """Leagues and competitions. https://tvguideapi.com/documentation/leagues"""
        return self.get("/v1/leagues", params)

    def league_events(self, id: str, **params: Any) -> Response:
        """A league's events. https://tvguideapi.com/documentation/leagues-id-events"""
        return self.get(f"/v1/leagues/{_q(id)}/events", params)

    def events(self, **params: Any) -> Response:
        """Sport on TV by sport, league, country and day. https://tvguideapi.com/documentation/events"""
        return self.get("/v1/events", params)

    def event(self, id: str) -> Response:
        """One event. https://tvguideapi.com/documentation/events-id"""
        return self.get(f"/v1/events/{_q(id)}")

    def event_changes(self, id: str, **params: Any) -> Response:
        """Every change to a match's start and to the channels that show it. https://tvguideapi.com/documentation/events-id-changes"""
        return self.get(f"/v1/events/{_q(id)}/changes", params)

    def event_broadcasts(self, id: str, **params: Any) -> Response:
        """Every channel showing an event, by country. https://tvguideapi.com/documentation/events-id-broadcasts"""
        return self.get(f"/v1/events/{_q(id)}/broadcasts", params)

    def live_events(self, **params: Any) -> Response:
        """Events on now. https://tvguideapi.com/documentation/events-live"""
        return self.get("/v1/events/live", params)

    def upcoming_events(self, **params: Any) -> Response:
        """Events coming up. https://tvguideapi.com/documentation/events-upcoming"""
        return self.get("/v1/events/upcoming", params)

    def event_replays(self, id: str) -> Response:
        """Later showings of an event. https://tvguideapi.com/documentation/events-id-replays"""
        return self.get(f"/v1/events/{_q(id)}/replays")

    def search_teams(self, q: str, **params: Any) -> Response:
        """Find a team by name. https://tvguideapi.com/documentation/teams-search"""
        return self.get("/v1/teams/search", {"q": q, **params})

    def team_events(self, id: str, **params: Any) -> Response:
        """A team's events. https://tvguideapi.com/documentation/teams-id-events"""
        return self.get(f"/v1/teams/{_q(id)}/events", params)

    def rights(self, competition: str, **params: Any) -> Response:
        """Who holds a competition's rights, by country and season. https://tvguideapi.com/documentation/rights"""
        return self.get("/v1/rights", {"competition": competition, **params})

    def venue_tonight(self, country: str, **params: Any) -> Response:
        """For bars and venues: what to show tonight. https://tvguideapi.com/documentation/venue-tonight"""
        return self.get("/v1/venue/tonight", {"country": country, **params})

    def venue_week(self, country: str, **params: Any) -> Response:
        """For bars and venues: the week ahead. https://tvguideapi.com/documentation/venue-week"""
        return self.get("/v1/venue/week", {"country": country, **params})

    # --------------------------------------------------------- account and meta

    def me(self) -> Response:
        """Your key and plan. https://tvguideapi.com/documentation/me"""
        return self.get("/v1/me")

    def usage(self, **params: Any) -> Response:
        """Your calls and limits. https://tvguideapi.com/documentation/usage"""
        return self.get("/v1/usage", params)

    def status(self) -> Response:
        """The API's status and how fresh its data is. https://tvguideapi.com/documentation/status"""
        return self.get("/v1/status")

    def fields(self, **params: Any) -> Response:
        """Field fill by country. https://tvguideapi.com/documentation/fields"""
        return self.get("/v1/fields", params)

    def coverage(self, **params: Any) -> Response:
        """How much is held, by country, year and sport. Any key opens it. https://tvguideapi.com/documentation/coverage"""
        return self.get("/v1/coverage", params)

    def faq(self, **params: Any) -> Response:
        """Answers about keys, plans, limits and errors, found by a question in plain words. Nothing is counted. https://tvguideapi.com/documentation/faq"""
        return self.get("/v1/faq", params)

    def faq_answer(self, id: str) -> Response:
        """One of those answers, by its id. https://tvguideapi.com/documentation/faq-id"""
        return self.get(f"/v1/faq/{_q(id)}")

    # ------------------------------------------------------------------ webhooks

    def webhooks(self) -> Response:
        """Your webhooks. https://tvguideapi.com/documentation/webhooks"""
        return self.get("/v1/webhooks")

    def create_webhook(self, url: str, events: List[str], filter: Mapping[str, Any]) -> Response:
        """Register a webhook. https://tvguideapi.com/documentation/post-webhooks"""
        return self.request("POST", "/v1/webhooks", body={"url": url, "events": list(events), "filter": dict(filter)})

    def webhook(self, id: str) -> Response:
        """One webhook. https://tvguideapi.com/documentation/webhooks-id"""
        return self.get(f"/v1/webhooks/{_q(id)}")

    def delete_webhook(self, id: str) -> Response:
        """Remove a webhook. https://tvguideapi.com/documentation/delete-webhooks-id"""
        return self.request("DELETE", f"/v1/webhooks/{_q(id)}")

    def test_webhook(self, id: str) -> Response:
        """Send a test call to a webhook. https://tvguideapi.com/documentation/post-webhooks-id-test"""
        return self.request("POST", f"/v1/webhooks/{_q(id)}/test")

    # ----------------------------------------------------------------- plumbing

    def get(self, path: str, params: Optional[Mapping[str, Any]] = None) -> Response:
        """Any GET path, for an endpoint this version has no method for yet."""
        return self.request("GET", path, params)

    def paginate(self, path: str, params: Optional[Mapping[str, Any]] = None, max_pages: int = 1000) -> Iterator[Any]:
        """Every item across every page, following meta.next. https://tvguideapi.com/documentation/paging"""
        cursor: Optional[str] = None
        for _ in range(max_pages):
            r = self.get(path, {**(params or {}), **({"cursor": cursor} if cursor else {})})
            yield from r
            cursor = r.next
            if not cursor:
                return

    def request(self, method: str, path: str, params: Optional[Mapping[str, Any]] = None,
                body: Optional[Mapping[str, Any]] = None) -> Response:
        status, headers, raw = self._call(method, path, params, body)
        try:
            j = json.loads(raw.decode("utf-8")) if raw else {}
        except ValueError as e:
            raise ApiError(f"The answer was not JSON (HTTP {status})", status, "bad_answer", headers) from e
        if not isinstance(j, dict):
            raise ApiError(f"The answer was not the kind expected (HTTP {status})", status, "bad_answer", headers)
        return Response(j.get("data"), dict(j.get("meta") or {}), status, headers)

    def raw(self, path: str, params: Optional[Mapping[str, Any]] = None) -> bytes:
        """The body as bytes (bulk files)."""
        return self._call("GET", path, params, None)[2]

    def _call(self, method: str, path: str, params: Optional[Mapping[str, Any]],
              body: Optional[Mapping[str, Any]]) -> Tuple[int, Dict[str, str], bytes]:
        q = {k: _v(v) for k, v in (params or {}).items() if v is not None}
        url = self._base + path + ("?" + urllib.parse.urlencode(q) if q else "")
        headers = {"Authorization": f"Bearer {self._key}", "Accept": "application/json",
                   "User-Agent": f"tvguideapi-python/{VERSION} (Python {platform.python_version()})"}
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        attempt = 0
        while True:
            status, hdrs, raw = self._send(method, url, headers, data)
            # a 429 or a 5xx is tried again, after the wait the API asks for (Retry-After). Not when the day's or month's
            # calls are used, and not a POST that may have been done: it could make a webhook twice
            again = b"quota_exceeded" not in raw if status == 429 else status >= 500 and method != "POST"
            if again and attempt < self._retries:
                ra = hdrs.get("retry-after", "")
                time.sleep(max(1, min(30, int(ra) if ra.isdigit() else 2 ** attempt)))
                attempt += 1
                continue
            break
        if status >= 400:
            raise _error(status, hdrs, raw)
        return status, hdrs, raw


def _error(status: int, headers: Dict[str, str], raw: bytes) -> ApiError:
    try:
        j = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        j = {}
    err = j.get("error", j) if isinstance(j, dict) else {}
    code = str(err.get("code", "")) if isinstance(err, dict) else ""
    msg = str(err.get("message", "")) if isinstance(err, dict) else ""
    msg = msg or f"HTTP {status}"
    if status == 401 or code == "unauthorized":
        return AuthenticationError(msg, status, code or "unauthorized", headers)
    if code == "upgrade_required" or status == 402:
        return UpgradeRequiredError(msg, status, code or "upgrade_required", headers)
    if status == 404 or code == "not_found":
        return NotFoundError(msg, status, code or "not_found", headers)
    if status == 429 or code in ("rate_limited", "quota_exceeded", "too_many_at_once"):
        return RateLimitError(msg, status, code or "rate_limited", headers)
    if status in (400, 422) or code in ("bad_request", "unknown_parameter"):
        return ValidationError(msg, status, code or "bad_request", headers)
    return ApiError(msg, status, code or "server_error", headers)


def _q(s: str) -> str:
    return urllib.parse.quote(str(s), safe="")


def _cc(cc: str) -> str:
    c = cc.strip().upper()
    if len(c) != 2 or not c.isalpha():
        raise ValueError("A country is its two-letter ISO code, such as GB or US")
    return c


def _v(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (list, tuple, set)):
        return ",".join(str(x) for x in v)
    return str(v)
