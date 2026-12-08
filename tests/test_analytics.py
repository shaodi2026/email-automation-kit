import random
import unittest

from email_automation_kit.analytics import (
    Event, aggregate_by_campaign, aggregate_by_recipient, best_send_hour, load_events_csv_text,
)
from email_automation_kit.recipients import normalize_email


def sample_events():
    ev = []
    # campaign "launch": 4 sends at hour 9, 3 unique opens (one repeat), 2 unique clicks
    for i in range(4):
        ev.append(Event("launch", f"u{i}@example.com", "send", 9))
    ev.append(Event("launch", "u0@example.com", "open", 9))
    ev.append(Event("launch", "u0+tag@example.com", "open", 9))  # same person, normalized
    ev.append(Event("launch", "u1@example.com", "open", 9))
    ev.append(Event("launch", "u2@example.com", "open", 9))
    ev.append(Event("launch", "u0@example.com", "click", 9))
    ev.append(Event("launch", "u1@example.com", "click", 9))
    # campaign "promo": 2 sends at hour 20, 1 open
    for i in range(2):
        ev.append(Event("promo", f"u{i}@example.com", "send", 20))
    ev.append(Event("promo", "u0@example.com", "open", 20))
    return ev


class TestAnalytics(unittest.TestCase):
    def test_campaign_aggregation(self):
        agg = aggregate_by_campaign(sample_events())
        launch = agg["launch"]
        self.assertEqual(launch["sent"], 4)
        self.assertEqual(launch["opens"], 4)
        self.assertEqual(launch["unique_opens"], 3)
        self.assertEqual(launch["unique_clicks"], 2)
        self.assertEqual(launch["open_rate"], 0.75)
        self.assertEqual(launch["click_rate"], 0.5)
        self.assertEqual(launch["click_to_open"], 0.6667)
        self.assertEqual(agg["promo"]["open_rate"], 0.5)

    def test_recipient_aggregation(self):
        agg = aggregate_by_recipient(sample_events())
        self.assertEqual(agg["u0@example.com"]["send"], 2)
        self.assertEqual(agg["u0@example.com"]["open"], 3)
        self.assertEqual(agg["u0@example.com"]["campaigns"], ["launch", "promo"])
        self.assertTrue(agg["u0@example.com"]["engaged"])
        self.assertFalse(agg["u3@example.com"]["engaged"])

    def test_best_send_hour(self):
        result = best_send_hour(sample_events())
        self.assertEqual(result["best_hour"], 9)
        self.assertEqual(result["ranking"][0]["open_rate"], 0.75)

    def test_best_hour_empty(self):
        self.assertEqual(best_send_hour([]), {"best_hour": None, "ranking": []})

    def test_load_events_csv(self):
        text = "campaign,email,event_type,hour\nlaunch,a@example.com,send,9\nlaunch,a@example.com,open,9\n"
        events = load_events_csv_text(text)
        self.assertEqual(len(events), 2)
        self.assertEqual(events[1].event_type, "open")

    def test_invalid_event_type(self):
        with self.assertRaises(ValueError):
            Event("c", "a@example.com", "bounce", 9)

    def test_invalid_hour(self):
        with self.assertRaises(ValueError):
            Event("c", "a@example.com", "send", 24)


class TestRandomAggregationAgainstBruteForce(unittest.TestCase):
    def test_random_events_match_brute_force(self):
        rng = random.Random(20261208)
        campaigns = ["alpha", "beta", "gamma"]
        emails = [f"user{i}@example.com" for i in range(40)]
        events = []
        for _ in range(600):
            events.append(Event(
                rng.choice(campaigns),
                rng.choice(emails),
                rng.choice(["send", "send", "open", "click"]),
                rng.randint(0, 23),
            ))
        agg = aggregate_by_campaign(events)
        # Brute force recount per campaign with plain loops.
        for campaign in campaigns:
            sent = sum(1 for e in events if e.campaign == campaign and e.event_type == "send")
            opens = sum(1 for e in events if e.campaign == campaign and e.event_type == "open")
            clicks = sum(1 for e in events if e.campaign == campaign and e.event_type == "click")
            uniq_open = {normalize_email(e.email) for e in events if e.campaign == campaign and e.event_type == "open"}
            uniq_click = {normalize_email(e.email) for e in events if e.campaign == campaign and e.event_type == "click"}
            row = agg[campaign]
            self.assertEqual(row["sent"], sent, campaign)
            self.assertEqual(row["opens"], opens, campaign)
            self.assertEqual(row["clicks"], clicks, campaign)
            self.assertEqual(row["unique_opens"], len(uniq_open), campaign)
            self.assertEqual(row["unique_clicks"], len(uniq_click), campaign)
            expected_rate = round(len(uniq_open) / sent, 4) if sent else 0.0
            self.assertEqual(row["open_rate"], expected_rate, campaign)
        # Brute force best hour.
        result = best_send_hour(events)
        brute = {}
        for hour in range(24):
            s = sum(1 for e in events if e.event_type == "send" and e.hour == hour)
            if s == 0:
                continue
            o = len({normalize_email(e.email) for e in events if e.event_type == "open" and e.hour == hour})
            brute[hour] = (round(o / s, 4), s)
        best = sorted(brute.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))[0][0]
        self.assertEqual(result["best_hour"], best)


if __name__ == "__main__":
    unittest.main()
