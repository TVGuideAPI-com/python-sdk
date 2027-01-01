import hashlib
import hmac
import time
import unittest

from tvguideapi import ApiError, AuthenticationError, Client, RateLimitError, UpgradeRequiredError, verify_webhook


def fake(*answers):
    sent = []
    queue = list(answers)

    def send(method, url, headers, body):
        sent.append((method, url, headers, body))
        return queue.pop(0) if queue else (500, {}, b"{}")

    return send, sent


class ClientTest(unittest.TestCase):
    def test_country_now(self):
        t, sent = fake((200, {"x-ratelimit-remaining": "59"}, b'{"data":[{"channel":"ch_1","now":{"title":"EastEnders"}}],"meta":{"count":1}}'))
        r = Client("tvg_live_test", transport=t).country_now("gb")
        self.assertEqual(sent[0][1], "https://api.tvguideapi.com/v1/countries/GB/now")
        self.assertEqual(sent[0][2]["Authorization"], "Bearer tvg_live_test")
        self.assertEqual(r.data[0]["now"]["title"], "EastEnders")
        self.assertEqual(r.rate_limit["remaining"], 59)

    def test_the_calls_of_1_1(self):
        t, sent = fake(*[(200, {}, b'{"data":[],"meta":{}}')] * 21)
        c = Client("k", transport=t)
        calls = [
            (c.match_channels(["a b", "c"]), "/v1/channels/match?names=a+b%7Cc"),
            (c.channel_coverage("a b"), "/v1/channels/a%20b/coverage"),
            (c.channel_insights("a b"), "/v1/channels/a%20b/insights"),
            (c.country_coverage_history("gb"), "/v1/countries/GB/coverage/history"),
            (c.country_insights("gb"), "/v1/countries/GB/insights"),
            (c.genres(), "/v1/genres"),
            (c.upcoming(), "/v1/upcoming"),
            (c.films("GB"), "/v1/films?country=GB"),
            (c.film("a b"), "/v1/films/a%20b"),
            (c.film_airings("a b", "GB"), "/v1/films/a%20b/airings?country=GB"),
            (c.film_ledger("a b"), "/v1/films/a%20b/ledger"),
            (c.search_people("a b"), "/v1/people/search?q=a+b"),
            (c.person_shows("a b"), "/v1/people/a%20b/shows"),
            (c.show_countries("a b"), "/v1/shows/a%20b/countries"),
            (c.show_ledger("a b"), "/v1/shows/a%20b/ledger"),
            (c.sports_airings(), "/v1/sports/airings"),
            (c.event_changes("a b"), "/v1/events/a%20b/changes"),
            (c.search_teams("a b"), "/v1/teams/search?q=a+b"),
            (c.coverage(), "/v1/coverage"),
            (c.faq(), "/v1/faq"),
            (c.faq_answer("a b"), "/v1/faq/a%20b"),
        ]
        self.assertEqual([x[1] for x in sent], ["https://api.tvguideapi.com" + path for _, path in calls])

    def test_paginate(self):
        t, sent = fake((200, {}, b'{"data":[1,2],"meta":{"next":"c_2"}}'), (200, {}, b'{"data":[3],"meta":{"next":null}}'))
        self.assertEqual(list(Client("k", transport=t).paginate("/v1/channels")), [1, 2, 3])
        self.assertIn("cursor=c_2", sent[1][1])

    def test_errors(self):
        t, _ = fake((401, {}, b'{"error":{"code":"unauthorized","message":"That key is not valid."}}'))
        with self.assertRaises(AuthenticationError):
            Client("bad", transport=t).me()
        t, _ = fake((403, {}, b'{"error":{"code":"upgrade_required","message":"Today needs the Live plan."}}'))
        with self.assertRaises(UpgradeRequiredError) as e:
            Client("k", transport=t).country_now("US")
        self.assertEqual(e.exception.code, "upgrade_required")

    def test_retry_on_429(self):
        t, sent = fake((429, {"retry-after": "1"}, b"{}"), (200, {}, b'{"data":{"plan":"live"},"meta":{}}'))
        self.assertEqual(Client("k", transport=t, retries=1).me().data["plan"], "live")
        self.assertEqual(len(sent), 2)

    def test_what_is_not_sent_again(self):
        # the day's calls are used: waiting would not help
        t, sent = fake((429, {"retry-after": "9999"}, b'{"error":{"code":"quota_exceeded","message":"Used up."}}'))
        with self.assertRaises(RateLimitError):
            Client("k", transport=t).me()
        self.assertEqual(len(sent), 1)
        # a failed POST may have been done all the same
        t, sent = fake((502, {}, b"<html>"))
        with self.assertRaises(ApiError):
            Client("k", transport=t).create_webhook("https://example.com", ["listing.changed"], {})
        self.assertEqual(len(sent), 1)
        t, _ = fake((200, {}, b"[]"))
        with self.assertRaises(ApiError):
            Client("k", transport=t).me()

    def test_webhook(self):
        body, secret, ts = b'{"event":"listing.changed"}', "whsec_test", int(time.time())
        sig = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
        self.assertTrue(verify_webhook(body, f"t={ts},v1={sig}", secret))
        self.assertFalse(verify_webhook(body + b" ", f"t={ts},v1={sig}", secret))
        self.assertFalse(verify_webhook(body, f"t={ts - 3600},v1={sig}", secret))


if __name__ == "__main__":
    unittest.main()
