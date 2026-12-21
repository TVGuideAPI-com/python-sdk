"""Your plan, what is left of it, and how each error comes back.
Docs: https://tvguideapi.com/documentation/me and https://tvguideapi.com/documentation/usage"""
from tvguideapi import ApiError, AuthenticationError, Client, NotFoundError, RateLimitError, UpgradeRequiredError

tvg = Client()
try:
    u = tvg.usage()
    print("Calls today:", (u.data or [{}])[0].get("calls_today"), "left this minute:", u.rate_limit["remaining"])
    tvg.country_now("GB")
except AuthenticationError:
    print("Key missing or not valid: https://tvguideapi.com/account")
except UpgradeRequiredError:
    print("Today and the days ahead need a paid plan: https://tvguideapi.com/pricing")
except RateLimitError as e:
    print("Slow down, try again in", e.retry_after or 60, "s")
except NotFoundError as e:
    print(e.message)
except ApiError as e:
    print(e.code, e.message)
