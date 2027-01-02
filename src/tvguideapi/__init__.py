"""The official Python client for the TV Guide API: https://tvguideapi.com/documentation"""

from ._rows import listing_rows
from .client import Client, Response, verify_webhook
from .errors import (
    ApiError,
    AuthenticationError,
    NotFoundError,
    RateLimitError,
    UpgradeRequiredError,
    ValidationError,
)

__version__ = "1.3.0"
__all__ = [
    "Client", "Response", "listing_rows", "verify_webhook", "ApiError", "AuthenticationError", "NotFoundError",
    "RateLimitError", "UpgradeRequiredError", "ValidationError", "__version__",
]
