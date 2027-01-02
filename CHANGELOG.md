# Changelog

## 1.3.0

- `rows()` on every answer that holds programmes: one flat row each, with the times in your own time zone, ready for pandas or a CSV file. `listing_rows()` does the same over every page.
- The quick start runs from start to finish on the free key, and no example names a day that has passed.

## 1.2.0

- `xmltv` is gone, as the API no longer has that call. For an XMLTV file there is [xmltv-guide](https://github.com/TVGuideAPI-com/xmltv-guide).

## 1.1.0

- 21 new calls: your own channel list matched in one call, films and when they are on, people and the shows they are in, what starts next among everything you follow, which matches are on your channels, changes to a match, how often a show or film has been on, how a channel and a country fill their days, how complete the data is, genres, teams by name, and the answers of the site's FAQ.
- New choices on calls that were there take effect by themselves, since every choice is passed on: `genre`, `airing`, `channels` and `to` when searching the listings, `genre` in a channel's past, `cursor` for what is on now in a whole country, `shows`, `films`, `events`, `teams` and `types` in the changes, and `fixture_known` for events.

## 1.0.2 (26 December 2026)

- The README and three examples asked for what the API does not take, or read a field it does not have: events by `days`, premieres by `days`, upcoming events by `sport`, a show's history without its dates, and the fields of a change and of your usage. All are right now. The client itself is unchanged.

## 1.0.1 (25 December 2026)

- An answer that breaks off part way raises `ApiError`, like any other lost connection. Before, Python's own `IncompleteRead` came through.

## 1.0.0 (22 December 2026)

- First release: a method for every endpoint of the [TV Guide API](https://tvguideapi.com/documentation), `paginate()` for every list, typed exceptions for every error code, retries on 429 and server errors with `Retry-After`, webhook signature checks, and a swappable transport. No dependencies beyond the standard library.
- A day's or month's calls that are used up raise `RateLimitError` at once, and a POST the server failed on is not sent twice.
- An answer that stops part way now raises `ApiError` like any other lost connection.
- API changes are listed in the [API changelog](https://tvguideapi.com/documentation/changelog).
