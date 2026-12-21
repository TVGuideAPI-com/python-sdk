"""Every error the API answers with, as its own exception. https://tvguideapi.com/documentation"""

from __future__ import annotations

from typing import Mapping, Optional


class ApiError(Exception):
    """Any error from the API. ``code`` is the API's own code (unauthorized, bad_request, unknown_parameter,
    upgrade_required, not_found, rate_limited, quota_exceeded, too_many_at_once, server_error)."""

    def __init__(self, message: str, status: int, code: str, headers: Optional[Mapping[str, str]] = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.headers = dict(headers or {})

    @property
    def retry_after(self) -> Optional[int]:
        """Seconds the API asks you to wait before the next call, if it said."""
        v = self.headers.get("retry-after")
        return int(v) if v and v.isdigit() else None


class AuthenticationError(ApiError):
    """The key is missing or not valid (401 unauthorized). Your keys: https://tvguideapi.com/account"""


class UpgradeRequiredError(ApiError):
    """The call needs a higher plan (403 upgrade_required). Plans: https://tvguideapi.com/pricing"""


class NotFoundError(ApiError):
    """No channel, show, episode or event has that id (404 not_found)."""


class RateLimitError(ApiError):
    """Too many calls a minute or at once, or the day's or month's quota is used (429)."""


class ValidationError(ApiError):
    """A parameter is wrong or unknown (400 bad_request, unknown_parameter)."""
