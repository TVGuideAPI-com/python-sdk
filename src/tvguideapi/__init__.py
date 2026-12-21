"""The official Python client for the TV Guide API: https://tvguideapi.com/documentation"""

from .client import Client, Response, verify_webhook
from .errors import (
    ApiError,
    AuthenticationError,
    NotFoundError,
    RateLimitError,
    UpgradeRequiredError,
    ValidationError,
)

__version__ = "1.0.0"
__all__ = [
    "Client", "Response", "verify_webhook", "ApiError", "AuthenticationError", "NotFoundError",
    "RateLimitError", "UpgradeRequiredError", "ValidationError", "__version__",
]
