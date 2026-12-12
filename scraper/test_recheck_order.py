import unittest
from unittest.mock import patch

import cumulative


def placement(url, day, status="pending"):
    return {"status": status, "candidate": {"dates": [day], "evidence_by_date": {
        day: [{"feed_url": url, "success": True}]}}}


class RecheckOrderTests(unittest.TestCase):
    def test_priority_is_reserved_without_starving_routine_or_displacing_watchlist(self):
        urls = [f"https://test.org/{n}" for n in range(12)]
        state = {url: {"last_checked": "2026-12-10"} for url in urls}
        watch, fresh = urls[0], urls[1]
        pending = [placement(urls[8], "2026-12-11"), placement(urls[9], "2026-12-05")]
        with patch.object(cumulative, "HARD_CAP", 6):
            order, watched, eligible = cumulative.order_rechecks(
                state, {watch}, {fresh}, pending, "2026-12-12")
        self.assertEqual((watched, eligible), (1, 2))
        self.assertEqual(order, [watch, urls[9], *urls[2:5], urls[8]])

    def test_expired_same_day_conflict_duplicate_and_already_covered_placements(self):
        urls = [f"https://test.org/{n}" for n in range(8)]
        state = dict.fromkeys(urls, {})
        state[urls[3]] = {"last_checked": "2026-12-12"}
        pending = [placement(urls[0], "2026-12-04"), placement(urls[1], "2026-12-12"),
                   placement(urls[2], "2026-12-10", "conflict"),
                   placement(urls[3], "2026-12-10"), placement(urls[4], "2026-12-10"),
                   placement(urls[5], "2026-12-11"), placement(urls[6], "2026-12-11")]
        # Both equivalent spellings must select the URL actually tracked.
        alias = placement(urls[7].replace("https:", "http:") + "/", "2026-12-11")
        order, _, eligible = cumulative.order_rechecks(
            state, {urls[4]}, {urls[5]}, pending + [alias, alias], "2026-12-12")
        self.assertEqual(eligible, 2)
        self.assertEqual(set(order), set(urls) - {urls[5]})
        self.assertEqual(len(order), len(set(order)))
        self.assertEqual(order[:2], [urls[4], urls[6]])

    def test_legacy_generation_rotates_oldest_without_pending_records(self):
        state = {"new": {"last_checked": "2026-12-11"}, "unseen": {}, "old": {"last_checked": "2026-12-10"}}
        order, _, eligible = cumulative.order_rechecks(state, set(), set(), [], "2026-12-12")
        self.assertEqual(order, ["unseen", "old", "new"])
        self.assertEqual(eligible, 0)
