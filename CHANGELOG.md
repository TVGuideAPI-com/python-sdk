# Changelog

## 1.0.2 (26 December 2026)

- The README and three examples asked for what the API does not take, or read a field it does not have: events by `days`, premieres by `days`, upcoming events by `sport`, a show's history without its dates, and the fields of a change and of your usage. All are right now. The client itself is unchanged.

## 1.0.1 (25 December 2026)

- An answer that breaks off part way raises `ApiError`, like any other lost connection. Before, Python's own `IncompleteRead` came through.

## 1.0.0 (22 December 2026)

- First release: a method for every endpoint of the [TV Guide API](https://tvguideapi.com/documentation), `paginate()` for every list, typed exceptions for every error code, retries on 429 and server errors with `Retry-After`, webhook signature checks, and a swappable transport. No dependencies beyond the standard library.
- A day's or month's calls that are used up raise `RateLimitError` at once, and a POST the server failed on is not sent twice.
- An answer that stops part way now raises `ApiError` like any other lost connection.
- API changes are listed in the [API changelog](https://tvguideapi.com/documentation/changelog).
