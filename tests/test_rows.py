import json
import unittest
from datetime import timedelta, timezone

from tvguideapi import Client, Response, listing_rows

LISTING = {
    "id": "ls_1", "channel": "ch_1", "start": "2026-07-01T22:30:00Z", "stop": "2026-07-01T23:15:00Z", "title": "A Show",
    "description": "Words.", "genres": [{"genre_id": "drama", "name": "Drama"}, {"genre_id": "crime", "name": "Crime"}],
    "flags": {"live": False}, "airing": {"status": "new"}, "show": {"id": "sh_1", "name": "A Show"},
    "episode": {"show_id": "sh_1", "episode_id": "ep_1", "season": 2, "number": 5, "name": "The Fifth"},
}
BARE = {"listing": "ls_2", "channel": "ch_2", "channel_name": "Two", "start": "2026-07-01T10:00:00Z", "stop": None,
        "title": "Another", "genres": None, "show": None, "episode": None, "airing": None, "episode_id": "ep_9"}


def answer(data):
    return Response(data, {}, 200)


class RowsTest(unittest.TestCase):
    def test_one_flat_row(self):
        row, = answer([LISTING]).rows(timezone(timedelta(hours=2)))
        self.assertEqual((row["date"], row["start"], row["stop"], row["minutes"]),
                         ("2026-07-02", "2026-07-02T00:30:00+02:00", "2026-07-02T01:15:00+02:00", 45))
        self.assertEqual((row["show"], row["season"], row["episode"], row["episode_name"], row["genres"], row["airing"]),
                         ("A Show", 2, 5, "The Fifth", "Drama, Crime", "new"))
        self.assertEqual(answer([LISTING]).rows()[0]["start"], "2026-07-01T22:30:00+00:00")

    def test_the_same_columns_when_little_is_known(self):
        full, bare = listing_rows([LISTING, BARE])
        self.assertEqual(list(full), list(bare))
        self.assertEqual((bare["channel"], bare["listing_id"], bare["episode_id"]), ("Two", "ls_2", "ep_9"))
        self.assertTrue(all(bare[k] is None for k in ("stop", "minutes", "show", "season", "genres", "airing", "live")))

    def test_a_channel_around_its_programmes(self):
        slot = {k: v for k, v in LISTING.items() if k != "channel"}
        tonight = answer([{"channel": "ch_3", "name": "Three", "slots": [slot, slot]}, {"channel": "ch_4", "name": "Four", "slots": []}])
        self.assertEqual([(r["channel_id"], r["channel"]) for r in tonight.rows()], [("ch_3", "Three")] * 2)
        now = answer([{"channel": "ch_3", "name": "Three", "now": LISTING, "next": None}, {"channel": "ch_5", "name": "Five", "now": None}])
        self.assertEqual([(r["channel_id"], r["channel"], r["title"]) for r in now.rows()], [("ch_1", "Three", "A Show")])
        self.assertEqual(len(answer({"channel": "ch_1", "now": LISTING, "next": LISTING}).rows()), 2)

    def test_over_every_page(self):
        pages = [{"data": [LISTING], "meta": {"next": "c_2"}}, {"data": [BARE], "meta": {}}]
        tvg = Client("k", transport=lambda *a: (200, {}, json.dumps(pages.pop(0)).encode()))
        self.assertEqual([r["title"] for r in listing_rows(tvg.paginate("/v1/live"))], ["A Show", "Another"])

    def test_an_answer_without_programmes(self):
        self.assertEqual(answer([]).rows(), [])
        for data in ([{"id": "ch_1", "name": "One"}], ["GB"]):
            with self.assertRaises(ValueError):
                answer(data).rows()


if __name__ == "__main__":
    unittest.main()
