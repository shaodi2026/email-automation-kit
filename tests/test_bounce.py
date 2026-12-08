import unittest

from email_automation_kit.bounce import SuppressionList, classify_bounce, process_bounces
from email_automation_kit.recipients import Recipient


class TestClassify(unittest.TestCase):
    def test_hard_by_code(self):
        self.assertEqual(classify_bounce(550, "rejected"), "hard")
        self.assertEqual(classify_bounce("553", ""), "hard")

    def test_soft_by_code(self):
        self.assertEqual(classify_bounce(421, "later"), "soft")
        self.assertEqual(classify_bounce(450, ""), "soft")

    def test_hard_by_message(self):
        self.assertEqual(classify_bounce(None, "550 User unknown"), "hard")
        self.assertEqual(classify_bounce(None, "Domain not found"), "hard")

    def test_soft_by_message(self):
        self.assertEqual(classify_bounce(None, "Mailbox full"), "soft")
        self.assertEqual(classify_bounce(550, "mailbox full, quota exceeded"), "soft")

    def test_complaint_wins(self):
        self.assertEqual(classify_bounce(550, "spam complaint via feedback loop"), "complaint")

    def test_unknown(self):
        self.assertEqual(classify_bounce(None, "something odd"), "unknown")
        self.assertEqual(classify_bounce("abc", ""), "unknown")


class TestSuppression(unittest.TestCase):
    def test_add_hard_and_complaint_only(self):
        s = SuppressionList()
        self.assertTrue(s.add("a@example.com", "hard"))
        self.assertTrue(s.add("b@example.com", "complaint"))
        self.assertFalse(s.add("c@example.com", "soft"))
        self.assertFalse(s.add("d@example.com", "unknown"))
        self.assertEqual(s.stats(), {"total": 2, "hard": 1, "complaint": 1})

    def test_add_duplicate(self):
        s = SuppressionList()
        self.assertTrue(s.add("A+tag@example.com", "hard"))
        self.assertFalse(s.add("a@example.com", "hard"))
        self.assertTrue(s.contains("a@example.com"))

    def test_filter_recipients(self):
        s = SuppressionList()
        s.add("gone@example.com", "hard")
        kept = s.filter_recipients([Recipient("gone@example.com"), Recipient("ok@example.com")])
        self.assertEqual([r.email for r in kept], ["ok@example.com"])


class TestProcessBounces(unittest.TestCase):
    def test_process(self):
        records = [
            {"email": "gone@example.com", "smtp_code": 550, "message": "User unknown"},
            {"email": "full@example.com", "smtp_code": 452, "message": "Mailbox full"},
            {"email": "angry@example.com", "smtp_code": 550, "message": "spam complaint"},
            {"email": "odd@example.com", "message": "mystery"},
        ]
        result = process_bounces(records)
        self.assertEqual(result["counts"], {"hard": 1, "soft": 1, "complaint": 1, "unknown": 1})
        self.assertEqual(result["suppression"].emails(), ["angry@example.com", "gone@example.com"])
        suppressed = {c["email"]: c["suppressed"] for c in result["classified"]}
        self.assertEqual(suppressed, {"gone@example.com": True, "full@example.com": False,
                                      "angry@example.com": True, "odd@example.com": False})


if __name__ == "__main__":
    unittest.main()
