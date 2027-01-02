# TV Guide API for Python

[![Python](https://img.shields.io/badge/python-%3E%3D3.9-3776ab)](https://www.python.org/)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-22c55e)](LICENSE)
[![API status](https://img.shields.io/badge/API-status-1f5bff)](https://tvguideapi.com/status)

The official Python client for the [TV Guide API](https://tvguideapi.com): worldwide TV listings for 250 countries, what is on now on every channel, sport on TV with where to watch it, show and episode data, and schedule history back to 2010, all as clean JSON with every time in UTC.

- [Get a free key](https://tvguideapi.com/account) (no card)
- [Read the documentation](https://tvguideapi.com/documentation)
- [See the plans](https://tvguideapi.com/pricing)
- [Browse the guide country by country](https://tvguideapi.com/coverage)

```python
from datetime import datetime, timedelta, timezone
from tvguideapi import Client

tvg = Client()  # reads TVG_KEY from the environment
yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()

channel = tvg.search_channels("BBC One", country="GB").data[0]
for row in tvg.schedule(channel["id"], yesterday).rows(tz="Europe/London"):
    print(row["start"][11:16], row["minutes"], row["title"], row["episode_name"] or "")
```

That runs on the free key, which reads yesterday. With a paid plan, `tvg.country_now("GB")` gives what is on at this moment on every channel.

## Contents

- [Why the TV Guide API](#why-the-tv-guide-api)
- [Install](#install)
- [Your key](#your-key)
- [Quick start](#quick-start)
- [Programmes as a table](#programmes-as-a-table)
- [What is on now and tonight](#what-is-on-now-and-tonight)
- [Channels and schedules](#channels-and-schedules)
- [Countries](#countries)
- [Sport on TV](#sport-on-tv)
- [Shows and episodes](#shows-and-episodes)
- [Films, people and what you follow](#films-people-and-what-you-follow)
- [The archive](#the-archive)
- [Bulk files](#bulk-files)
- [Keeping your copy in step](#keeping-your-copy-in-step)
- [Webhooks](#webhooks)
- [Paging](#paging)
- [Times and days](#times-and-days)
- [Errors and limits](#errors-and-limits)
- [Every method](#every-method)
- [TV guides by country](#tv-guides-by-country)
- [For AI agents](#for-ai-agents)
- [Support](#support)

## Why the TV Guide API

- 250 countries and tens of thousands of channels, joined to one channel registry. See [coverage by country](https://tvguideapi.com/coverage).
- Every listing checked against the other feeds for the same channel, with shifted clocks put right and the confidence said on each slot.
- Programmes joined to their show and episode (season, number, episode name, first air date, cast), so a slot is more than a title.
- Sport on TV: fixtures found in every country's guides, with every channel showing each match and whether it is live.
- An archive of past schedules back to 2010 for the channels we hold history for, with the same fields as today.
- Nightly bulk exports, a change feed, webhooks and an [MCP server](https://tvguideapi.com/mcp) for AI agents.

## Install

```bash
pip install tvguideapi
```

Python 3.9 or later. Nothing else is installed: the client uses the standard library only, and is fully typed.

## Your key

Sign in at [tvguideapi.com/account](https://tvguideapi.com/account) for a free key. The free key reads yesterday's schedules in full, every channel list and the coverage figures, so you can build before you pay. The [paid plans](https://tvguideapi.com/pricing) add today, now and next, the days ahead, sport on TV, the change feed and the archive.

Keep the key out of your code:

```bash
export TVG_KEY=tvg_live_xxxxxxxx
```

`Client()` reads `TVG_KEY` by itself, or pass the key: `Client("tvg_live_...")`. The client sends it as `Authorization: Bearer <key>`. Never put a key in a URL: the API refuses it there.

## Quick start

```python
from datetime import datetime, timedelta, timezone
from tvguideapi import Client

tvg = Client()

# every channel in the United Kingdom, in the order its own guides list them
channels = tvg.country_channels("GB")
print(len(channels), "channels")

# one channel's day: yesterday, which the free key reads
yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
bbc = tvg.search_channels("BBC One", country="GB").data[0]
for slot in tvg.schedule(bbc["id"], yesterday):
    print(slot["start"][11:16], slot["title"])
```

Every method returns a `Response`:

| Property | What it holds |
|---|---|
| `.data` | the answer: a list or one object |
| `.meta` | `count`, `next` (the cursor for the next page) and `took_ms` |
| `.rate_limit` | `limit`, `remaining`, `reset` and `quota_remaining` from the headers |
| `.rows(tz)` | the programmes as [a table](#programmes-as-a-table), one flat row each |
| `.status`, `.headers` | the HTTP status and headers |

A `Response` can be looped over and passed to `len()` directly; `.next` is the next page's cursor.

## Programmes as a table

A listing holds its show, episode, genres and flags inside each other. `rows()` lays it out flat, one row per programme, with the times in the zone you give:

```python
import csv

rows = tvg.schedule(bbc["id"], yesterday).rows(tz="Europe/London")
if rows:
    with open("yesterday.csv", "w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, rows[0].keys())
        out.writeheader()
        out.writerows(rows)
```

Or `pandas.DataFrame(rows)`. Every row has the same columns, and what a listing does not give is `None`:

| Columns | What they hold |
|---|---|
| `channel_id`, `channel` | The channel. A single channel's schedule leaves out its name |
| `date`, `start`, `stop`, `minutes` | In `tz`, such as `Europe/London`, or in UTC when left out |
| `title`, `description`, `genres` | Genres in one cell, with commas |
| `show_id`, `show` | The show, where the programme was joined to one |
| `episode_id`, `season`, `episode`, `episode_name` | The episode, where it was found |
| `airing`, `live` | `new`, `repeat`, `live` and so on, where the guide says |
| `listing_id` | For `tvg.listing(id)` |

It works on every answer that holds programmes: `schedule`, `guide`, `country_now`, `country_tonight`, `live`, `premieres`, `search_listings`, `history`, and the airings of a show or film. For all pages of a long answer there is `listing_rows`:

```python
from tvguideapi import listing_rows

for row in listing_rows(tvg.paginate("/v1/live", {"country": "GB"}), tz="Europe/London"):
    print(row["start"], row["channel_id"], row["title"])
```

On Windows, time zones by name need `pip install tzdata`.

## What is on now and tonight

```python
from datetime import date

# now and next on every channel in a country, in one call
now = tvg.country_now("US")

# prime time tonight from 8 pm local time
tonight = tvg.country_tonight("US", 20)

# now and next on chosen channels
tvg.now(channels="ch_32gwq228,ch_9kq2rtl1")
tvg.channel_now("ch_32gwq228")
tvg.channel_next("ch_32gwq228", 5)

# programmes airing live, and new series and season premieres
tvg.live(country="GB")
tvg.premieres(country="GB", date=date.today().isoformat())
```

Docs: [country now](https://tvguideapi.com/documentation/countries-country-now), [tonight](https://tvguideapi.com/documentation/countries-country-tonight), [now](https://tvguideapi.com/documentation/now), [next](https://tvguideapi.com/documentation/next), [channel now](https://tvguideapi.com/documentation/channels-id-now), [live](https://tvguideapi.com/documentation/live), [premieres](https://tvguideapi.com/documentation/premieres).

## Channels and schedules

```python
from datetime import date

today = date.today().isoformat()

tvg.channels(country="DE", category="sports")
tvg.search_channels("Sky Sports")
tvg.channel("ch_32gwq228")

# a day cut at midnight in the zone you give; the times in the answer stay UTC
tvg.schedule("ch_32gwq228", today, tz="Europe/Zagreb")

# a grid for up to 50 channels over a window you choose
tvg.guide(channels="ch_32gwq228,ch_9kq2rtl1", **{"from": f"{today}T18:00:00Z", "to": f"{today}T23:00:00Z"})

# where a channel can be watched free (official players and FAST services)
tvg.free_view("ch_32gwq228")

# search every listing by words
tvg.search_listings("christmas special", country="GB")
```

Docs: [channels](https://tvguideapi.com/documentation/channels), [find a channel](https://tvguideapi.com/documentation/channels-search), [a channel](https://tvguideapi.com/documentation/channels-id), [schedule](https://tvguideapi.com/documentation/channels-id-schedule), [guide grid](https://tvguideapi.com/documentation/guide), [free view](https://tvguideapi.com/documentation/channels-id-free-view), [listing search](https://tvguideapi.com/documentation/listings-search), [one listing](https://tvguideapi.com/documentation/listings-id).

## Countries

```python
tvg.countries()                 # every country with its channel counts
tvg.country("FR")               # one country and how full its data is
tvg.country_channels("FR")      # its channels
tvg.country_coverage("FR")      # share of programmes with a description, category, episode and more
```

Docs: [countries](https://tvguideapi.com/documentation/countries), [a country](https://tvguideapi.com/documentation/countries-country), [country channels](https://tvguideapi.com/documentation/countries-country-channels), [coverage](https://tvguideapi.com/documentation/countries-country-coverage). Every country has its own guide page with what is on now, sport this week and the endpoints filled in for it: see [TV guides by country](#tv-guides-by-country).

## Sport on TV

```python
from datetime import date, timedelta

# football on TV in the UK this week, with every channel showing each match
week = {"from": date.today().isoformat(), "to": (date.today() + timedelta(days=7)).isoformat()}
for e in tvg.events(country="GB", sport="football", include="broadcasts", **week):
    live = [b["channel_name"] for b in e["broadcasts"] if b["status"] == "live"]
    print(e["start"], e["name"], live)

tvg.live_events(country="US")
tvg.upcoming_events(country="GB", hours=48)
tvg.sports()
tvg.leagues(sport="football")

# who holds a competition's rights, by country and season
tvg.rights("Premier League", country="TH")

# for bars and venues: what to put on the screens tonight, live first
tvg.venue_tonight("GB")
tvg.venue_week("GB")
```

Docs: [events](https://tvguideapi.com/documentation/events), [an event](https://tvguideapi.com/documentation/events-id), [where to watch it](https://tvguideapi.com/documentation/events-id-broadcasts), [live](https://tvguideapi.com/documentation/events-live), [upcoming](https://tvguideapi.com/documentation/events-upcoming), [replays](https://tvguideapi.com/documentation/events-id-replays), [sports](https://tvguideapi.com/documentation/sports), [leagues](https://tvguideapi.com/documentation/leagues), [league events](https://tvguideapi.com/documentation/leagues-id-events), [team events](https://tvguideapi.com/documentation/teams-id-events), [rights](https://tvguideapi.com/documentation/rights), [venue tonight](https://tvguideapi.com/documentation/venue-tonight), [venue week](https://tvguideapi.com/documentation/venue-week).

## Shows and episodes

```python
show = tvg.search_shows("EastEnders").data[0]
tvg.show(show["id"])
tvg.show_episodes(show["id"])
tvg.show_cast(show["id"])
tvg.show_airings(show["id"])     # where and when it airs next, every channel and country
tvg.episode("ep_6mkf54vj")
tvg.episode_airings("ep_6mkf54vj")
tvg.networks(country="GB")
tvg.streaming()
```

A listing joined to its show carries `show` and `episode` objects with season, number, episode name and first air date; `episode.matched_by` says how the join was made.

Docs: [find a show](https://tvguideapi.com/documentation/shows-search), [a show](https://tvguideapi.com/documentation/shows-id), [episodes](https://tvguideapi.com/documentation/shows-id-episodes), [cast](https://tvguideapi.com/documentation/shows-id-cast), [airings](https://tvguideapi.com/documentation/shows-id-airings), [an episode](https://tvguideapi.com/documentation/episodes-id), [episode airings](https://tvguideapi.com/documentation/episodes-id-airings), [networks](https://tvguideapi.com/documentation/networks), [network shows](https://tvguideapi.com/documentation/networks-id-shows), [streaming services](https://tvguideapi.com/documentation/streaming).

## Films, people and what you follow

```python
# the names of a channel list of your own, matched in one call
for row in tvg.match_channels(["BBC 1 HD", "Sky News", "ITV1 +1"], country="GB"):
    print(row["name"], row["verdict"], row["channel"] and row["channel"]["id"])

# films on TV, and when one of them is on again
film = tvg.films("GB").data[0]
tvg.film_airings(film["id"], "GB", days=14)
tvg.film_ledger(film["id"])      # how often it has been on, year by year

# who is in what
person = tvg.search_people("adam woodyatt").data[0]
tvg.person_shows(person["id"])

# the next day of everything you follow, soonest first
tvg.upcoming(shows="sh_a6htrmcc", channels="ch_jw83a3xg", country="GB")
```

A match has a `verdict`: `sure`, `check` for a person to look at, or `not_found`.

Docs: [channel list](https://tvguideapi.com/documentation/channels-match), [films](https://tvguideapi.com/documentation/films), [when a film is on](https://tvguideapi.com/documentation/films-id-airings), [people](https://tvguideapi.com/documentation/people-search), [everything you follow](https://tvguideapi.com/documentation/upcoming), [matches on your channels](https://tvguideapi.com/documentation/sports-airings).

## The archive

On the Archive plan, any channel's past schedules over any window of up to 31 days, with the same fields as today:

```python
tvg.history("ch_32gwq228", "2015-12-24", "2015-12-26")

# every past airing of a show
tvg.show_history("sh_yhtnwyzy", **{"from": "2026-11-01", "to": "2026-11-30"})
```

Docs: [channel history](https://tvguideapi.com/documentation/channels-id-history), [show history](https://tvguideapi.com/documentation/shows-id-history). How far back each country goes is on its [coverage page](https://tvguideapi.com/coverage).

## Bulk files

```python
# the nightly files: JSON lines per country and one world file (Complete plan)
files = tvg.exports()
tvg.download_export("2026-12-21", "GB.jsonl.gz", "/tmp/GB.jsonl.gz")
```

For a guide in Kodi, Plex, Jellyfin or an IPTV player, [xmltv-guide](https://github.com/TVGuideAPI-com/xmltv-guide) writes an XMLTV file with the same key.

Docs: [exports](https://tvguideapi.com/documentation/exports), [one export file](https://tvguideapi.com/documentation/exports-day-file).

## Keeping your copy in step

Read every listing that moved, appeared or went since a time you give, instead of downloading the guide again:

```python
for change in tvg.paginate("/v1/changes", {"since": last_run, "country": "GB"}):
    ...  # apply it to your own store
```

Docs: [changes](https://tvguideapi.com/documentation/changes). A full example is in [examples/keep_in_sync.py](examples/keep_in_sync.py).

## Webhooks

Register a URL and the API calls it when a followed show, channel or event changes:

```python
hook = tvg.create_webhook("https://example.com/tv-hook", ["listing.changed"], {"channels": ["ch_32gwq228"]})
tvg.test_webhook(hook.data["id"])
```

Check every call is ours before acting on it. Each call carries `X-TVG-Signature: t=<time>,v1=<hmac>`:

```python
from tvguideapi import verify_webhook

# in your web framework's handler, with the raw request body
if not verify_webhook(raw_body, headers.get("X-TVG-Signature", ""), os.environ["TVG_WEBHOOK_SECRET"]):
    return 401
```

Docs: [webhooks](https://tvguideapi.com/documentation/webhooks), [register one](https://tvguideapi.com/documentation/post-webhooks), [the events sent](https://tvguideapi.com/documentation/webhook-events).

A Flask receiver is in [examples/webhook_receiver.py](examples/webhook_receiver.py).

## Paging

Long answers come in pages. `paginate()` follows `meta.next` for you and yields every item:

```python
for channel in tvg.paginate("/v1/countries/US/channels", {"limit": 500}):
    print(channel["name"])
```

Ask for only the fields you need with `fields`, for example `fields="start,title,episode"`. Docs: [paging and fields](https://tvguideapi.com/documentation/paging).

## Times and days

Every time in every answer is UTC, written as `2026-12-24T19:00:00Z`. Where a day matters, pass `tz` as an IANA zone (`Europe/London`, `America/New_York`) and the day is cut at that zone's midnight; the times in the answer stay UTC. Docs: [times and days](https://tvguideapi.com/documentation/times-and-days).

## Errors and limits

Each error is its own exception, all subclasses of `tvguideapi.ApiError`, which carries the API's `code`, the HTTP `status`, the `message` and `retry_after`:

| Exception | When | Code |
|---|---|---|
| `AuthenticationError` | key missing or not valid | `unauthorized` |
| `UpgradeRequiredError` | the call needs a higher plan | `upgrade_required` |
| `NotFoundError` | no channel, show, episode or event with that id | `not_found` |
| `RateLimitError` | too many calls a minute or at once, or the day's or month's quota used | `rate_limited`, `too_many_at_once`, `quota_exceeded` |
| `ValidationError` | a parameter is wrong or unknown | `bad_request`, `unknown_parameter` |

A `429` or a server error is tried again up to twice, after the wait the API asks for. Change it with `Client(retries=0)`. Your limits per plan are on the [pricing page](https://tvguideapi.com/pricing), and `tvg.usage()` gives your calls today and this month.

```python
from tvguideapi import UpgradeRequiredError

try:
    tvg.country_now("GB")
except UpgradeRequiredError:
    ...  # the free key reads yesterday: today needs a paid plan
```

## Every method

| Method | Endpoint | Docs |
|---|---|---|
| `channels(**params)` | `GET /v1/channels` | [docs](https://tvguideapi.com/documentation/channels) |
| `search_channels(q, **params)` | `GET /v1/channels/search` | [docs](https://tvguideapi.com/documentation/channels-search) |
| `match_channels(names, **params)` | `GET /v1/channels/match` | [docs](https://tvguideapi.com/documentation/channels-match) |
| `channel(id)` | `GET /v1/channels/{id}` | [docs](https://tvguideapi.com/documentation/channels-id) |
| `schedule(id, date, **params)` | `GET /v1/channels/{id}/schedule` | [docs](https://tvguideapi.com/documentation/channels-id-schedule) |
| `channel_now(id)` | `GET /v1/channels/{id}/now` | [docs](https://tvguideapi.com/documentation/channels-id-now) |
| `channel_next(id, count)` | `GET /v1/channels/{id}/next` | [docs](https://tvguideapi.com/documentation/channels-id-next) |
| `free_view(id)` | `GET /v1/channels/{id}/free-view` | [docs](https://tvguideapi.com/documentation/channels-id-free-view) |
| `history(id, from_, to)` | `GET /v1/channels/{id}/history` | [docs](https://tvguideapi.com/documentation/channels-id-history) |
| `channel_coverage(id)` | `GET /v1/channels/{id}/coverage` | [docs](https://tvguideapi.com/documentation/channels-id-coverage) |
| `channel_insights(id, **params)` | `GET /v1/channels/{id}/insights` | [docs](https://tvguideapi.com/documentation/channels-id-insights) |
| `countries()` | `GET /v1/countries` | [docs](https://tvguideapi.com/documentation/countries) |
| `country(cc)` | `GET /v1/countries/{cc}` | [docs](https://tvguideapi.com/documentation/countries-country) |
| `country_channels(cc)` | `GET /v1/countries/{cc}/channels` | [docs](https://tvguideapi.com/documentation/countries-country-channels) |
| `country_now(cc)` | `GET /v1/countries/{cc}/now` | [docs](https://tvguideapi.com/documentation/countries-country-now) |
| `country_tonight(cc, from_hour)` | `GET /v1/countries/{cc}/tonight` | [docs](https://tvguideapi.com/documentation/countries-country-tonight) |
| `country_coverage(cc, date)` | `GET /v1/countries/{cc}/coverage` | [docs](https://tvguideapi.com/documentation/countries-country-coverage) |
| `country_coverage_history(cc, **params)` | `GET /v1/countries/{cc}/coverage/history` | [docs](https://tvguideapi.com/documentation/countries-country-coverage-history) |
| `country_insights(cc, **params)` | `GET /v1/countries/{cc}/insights` | [docs](https://tvguideapi.com/documentation/countries-country-insights) |
| `guide(**params)` | `GET /v1/guide` | [docs](https://tvguideapi.com/documentation/guide) |
| `now(**params)` | `GET /v1/now` | [docs](https://tvguideapi.com/documentation/now) |
| `next_up(**params)` | `GET /v1/next` | [docs](https://tvguideapi.com/documentation/next) |
| `genres()` | `GET /v1/genres` | [docs](https://tvguideapi.com/documentation/genres) |
| `listing(id)` | `GET /v1/listings/{id}` | [docs](https://tvguideapi.com/documentation/listings-id) |
| `search_listings(q, **params)` | `GET /v1/listings/search` | [docs](https://tvguideapi.com/documentation/listings-search) |
| `premieres(**params)` | `GET /v1/premieres` | [docs](https://tvguideapi.com/documentation/premieres) |
| `live(**params)` | `GET /v1/live` | [docs](https://tvguideapi.com/documentation/live) |
| `upcoming(**params)` | `GET /v1/upcoming` | [docs](https://tvguideapi.com/documentation/upcoming) |
| `films(country, **params)` | `GET /v1/films` | [docs](https://tvguideapi.com/documentation/films) |
| `film(id, **params)` | `GET /v1/films/{id}` | [docs](https://tvguideapi.com/documentation/films-id) |
| `film_airings(id, country, **params)` | `GET /v1/films/{id}/airings` | [docs](https://tvguideapi.com/documentation/films-id-airings) |
| `film_ledger(id, **params)` | `GET /v1/films/{id}/ledger` | [docs](https://tvguideapi.com/documentation/films-id-ledger) |
| `changes(since, **params)` | `GET /v1/changes` | [docs](https://tvguideapi.com/documentation/changes) |
| `exports(**params)` | `GET /v1/exports` | [docs](https://tvguideapi.com/documentation/exports) |
| `download_export(day, file, save_to)` | `GET /v1/exports/{day}/{file}` | [docs](https://tvguideapi.com/documentation/exports-day-file) |
| `search_shows(q, **params)` | `GET /v1/shows/search` | [docs](https://tvguideapi.com/documentation/shows-search) |
| `show(id)` | `GET /v1/shows/{id}` | [docs](https://tvguideapi.com/documentation/shows-id) |
| `show_episodes(id)` | `GET /v1/shows/{id}/episodes` | [docs](https://tvguideapi.com/documentation/shows-id-episodes) |
| `show_cast(id)` | `GET /v1/shows/{id}/cast` | [docs](https://tvguideapi.com/documentation/shows-id-cast) |
| `search_people(q, **params)` | `GET /v1/people/search` | [docs](https://tvguideapi.com/documentation/people-search) |
| `person_shows(id, **params)` | `GET /v1/people/{id}/shows` | [docs](https://tvguideapi.com/documentation/people-id-shows) |
| `show_airings(id)` | `GET /v1/shows/{id}/airings` | [docs](https://tvguideapi.com/documentation/shows-id-airings) |
| `show_history(id)` | `GET /v1/shows/{id}/history` | [docs](https://tvguideapi.com/documentation/shows-id-history) |
| `show_countries(id)` | `GET /v1/shows/{id}/countries` | [docs](https://tvguideapi.com/documentation/shows-id-countries) |
| `show_ledger(id, **params)` | `GET /v1/shows/{id}/ledger` | [docs](https://tvguideapi.com/documentation/shows-id-ledger) |
| `episode(id)` | `GET /v1/episodes/{id}` | [docs](https://tvguideapi.com/documentation/episodes-id) |
| `episode_airings(id)` | `GET /v1/episodes/{id}/airings` | [docs](https://tvguideapi.com/documentation/episodes-id-airings) |
| `streaming(**params)` | `GET /v1/streaming` | [docs](https://tvguideapi.com/documentation/streaming) |
| `networks(**params)` | `GET /v1/networks` | [docs](https://tvguideapi.com/documentation/networks) |
| `network_shows(id)` | `GET /v1/networks/{id}/shows` | [docs](https://tvguideapi.com/documentation/networks-id-shows) |
| `sports()` | `GET /v1/sports` | [docs](https://tvguideapi.com/documentation/sports) |
| `sports_airings(**params)` | `GET /v1/sports/airings` | [docs](https://tvguideapi.com/documentation/sports-airings) |
| `leagues(**params)` | `GET /v1/leagues` | [docs](https://tvguideapi.com/documentation/leagues) |
| `league_events(id)` | `GET /v1/leagues/{id}/events` | [docs](https://tvguideapi.com/documentation/leagues-id-events) |
| `events(**params)` | `GET /v1/events` | [docs](https://tvguideapi.com/documentation/events) |
| `event(id)` | `GET /v1/events/{id}` | [docs](https://tvguideapi.com/documentation/events-id) |
| `event_changes(id, **params)` | `GET /v1/events/{id}/changes` | [docs](https://tvguideapi.com/documentation/events-id-changes) |
| `event_broadcasts(id)` | `GET /v1/events/{id}/broadcasts` | [docs](https://tvguideapi.com/documentation/events-id-broadcasts) |
| `live_events(**params)` | `GET /v1/events/live` | [docs](https://tvguideapi.com/documentation/events-live) |
| `upcoming_events(**params)` | `GET /v1/events/upcoming` | [docs](https://tvguideapi.com/documentation/events-upcoming) |
| `event_replays(id)` | `GET /v1/events/{id}/replays` | [docs](https://tvguideapi.com/documentation/events-id-replays) |
| `search_teams(q, **params)` | `GET /v1/teams/search` | [docs](https://tvguideapi.com/documentation/teams-search) |
| `team_events(id)` | `GET /v1/teams/{id}/events` | [docs](https://tvguideapi.com/documentation/teams-id-events) |
| `rights(competition)` | `GET /v1/rights` | [docs](https://tvguideapi.com/documentation/rights) |
| `venue_tonight(country)` | `GET /v1/venue/tonight` | [docs](https://tvguideapi.com/documentation/venue-tonight) |
| `venue_week(country)` | `GET /v1/venue/week` | [docs](https://tvguideapi.com/documentation/venue-week) |
| `me()` | `GET /v1/me` | [docs](https://tvguideapi.com/documentation/me) |
| `usage()` | `GET /v1/usage` | [docs](https://tvguideapi.com/documentation/usage) |
| `status()` | `GET /v1/status` | [docs](https://tvguideapi.com/documentation/status) |
| `fields()` | `GET /v1/fields` | [docs](https://tvguideapi.com/documentation/fields) |
| `coverage(**params)` | `GET /v1/coverage` | [docs](https://tvguideapi.com/documentation/coverage) |
| `faq(**params)` | `GET /v1/faq` | [docs](https://tvguideapi.com/documentation/faq) |
| `faq_answer(id)` | `GET /v1/faq/{id}` | [docs](https://tvguideapi.com/documentation/faq-id) |
| `webhooks()` | `GET /v1/webhooks` | [docs](https://tvguideapi.com/documentation/webhooks) |
| `create_webhook(url, events, filter)` | `POST /v1/webhooks` | [docs](https://tvguideapi.com/documentation/post-webhooks) |
| `webhook(id)` | `GET /v1/webhooks/{id}` | [docs](https://tvguideapi.com/documentation/webhooks-id) |
| `delete_webhook(id)` | `DELETE /v1/webhooks/{id}` | [docs](https://tvguideapi.com/documentation/delete-webhooks-id) |
| `test_webhook(id)` | `POST /v1/webhooks/{id}/test` | [docs](https://tvguideapi.com/documentation/post-webhooks-id-test) |
| `get(path, params)` | any GET path | |
| `paginate(path, params)` | any list, every page | [docs](https://tvguideapi.com/documentation/paging) |

The full specification is at [openapi.json](https://tvguideapi.com/openapi.json), and every change to the API is in the [changelog](https://tvguideapi.com/documentation/changelog).

## TV guides by country

Every country has its own TV guide page: what is on now, the channels and their owners, sport on TV this week with the channels showing it, and the API calls filled in for that country.

| Europe | Americas | Asia and Pacific | Middle East and Africa |
|---|---|---|---|
| [United Kingdom](https://tvguideapi.com/guide/united-kingdom) | [United States](https://tvguideapi.com/guide/united-states) | [Australia](https://tvguideapi.com/guide/australia) | [South Africa](https://tvguideapi.com/guide/south-africa) |
| [Ireland](https://tvguideapi.com/guide/ireland) | [Canada](https://tvguideapi.com/guide/canada) | [New Zealand](https://tvguideapi.com/guide/new-zealand) | [Nigeria](https://tvguideapi.com/guide/nigeria) |
| [Germany](https://tvguideapi.com/guide/germany) | [Mexico](https://tvguideapi.com/guide/mexico) | [India](https://tvguideapi.com/guide/india) | [Egypt](https://tvguideapi.com/guide/egypt) |
| [France](https://tvguideapi.com/guide/france) | [Brazil](https://tvguideapi.com/guide/brazil) | [Japan](https://tvguideapi.com/guide/japan) | [Saudi Arabia](https://tvguideapi.com/guide/saudi-arabia) |
| [Spain](https://tvguideapi.com/guide/spain) | [Argentina](https://tvguideapi.com/guide/argentina) | [South Korea](https://tvguideapi.com/guide/south-korea) | [United Arab Emirates](https://tvguideapi.com/guide/united-arab-emirates) |
| [Italy](https://tvguideapi.com/guide/italy) | [Chile](https://tvguideapi.com/guide/chile) | [Thailand](https://tvguideapi.com/guide/thailand) | [Qatar](https://tvguideapi.com/guide/qatar) |
| [Netherlands](https://tvguideapi.com/guide/netherlands) | [Colombia](https://tvguideapi.com/guide/colombia) | [Philippines](https://tvguideapi.com/guide/philippines) | [Morocco](https://tvguideapi.com/guide/morocco) |
| [Portugal](https://tvguideapi.com/guide/portugal) | [Peru](https://tvguideapi.com/guide/peru) | [Indonesia](https://tvguideapi.com/guide/indonesia) | [Kenya](https://tvguideapi.com/guide/kenya) |
| [Poland](https://tvguideapi.com/guide/poland) | [Panama](https://tvguideapi.com/guide/panama) | [Malaysia](https://tvguideapi.com/guide/malaysia) | [Israel](https://tvguideapi.com/guide/israel) |
| [Croatia](https://tvguideapi.com/guide/croatia) | [Jamaica](https://tvguideapi.com/guide/jamaica) | [Singapore](https://tvguideapi.com/guide/singapore) | |
| [Sweden](https://tvguideapi.com/guide/sweden) | | [Vietnam](https://tvguideapi.com/guide/vietnam) | |
| [Norway](https://tvguideapi.com/guide/norway) | | [Hong Kong](https://tvguideapi.com/guide/hong-kong) | |
| [Denmark](https://tvguideapi.com/guide/denmark) | | [Taiwan](https://tvguideapi.com/guide/taiwan) | |
| [Belgium](https://tvguideapi.com/guide/belgium) | | | |

Every other country is on the [coverage page](https://tvguideapi.com/coverage).

## For AI agents

- [MCP server](https://tvguideapi.com/mcp): the API as tools for Claude, ChatGPT and other agents
- [Agent skill](https://tvguideapi.com/skill.md) and [llms.txt](https://tvguideapi.com/llms.txt)
- [The documentation](https://tvguideapi.com/documentation), every endpoint with its parameters and answers

## Support

- Documentation: [tvguideapi.com/documentation](https://tvguideapi.com/documentation)
- API status: [tvguideapi.com/status](https://tvguideapi.com/status)
- Bugs in this client: [open an issue](https://github.com/TVGuideAPI-com/python-sdk/issues)
- Everything else: [tvguideapi.com/support](https://tvguideapi.com/support)

This client is MIT licensed; see [LICENSE](LICENSE). The data you read through it is under the [terms of the API](https://tvguideapi.com/terms).

Also available: the [PHP client](https://github.com/TVGuideAPI-com/php-sdk).
