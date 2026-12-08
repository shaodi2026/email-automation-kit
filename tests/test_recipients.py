import random
import unittest

from email_automation_kit.recipients import (
    Recipient, clean_recipients, dedup_recipients, filter_unsubscribed,
    is_valid_email, load_from_csv_text, normalize_email, split_valid,
)


class TestNormalize(unittest.TestCase):
    def test_case_and_space(self):
        self.assertEqual(normalize_email("  ADA@Example.COM "), "ada@example.com")

    def test_plus_tag_dropped(self):
        self.assertEqual(normalize_email("ada+news@example.com"), "ada@example.com")

    def test_gmail_dots(self):
        self.assertEqual(normalize_email("a.d.a@gmail.com"), "ada@gmail.com")
        self.assertEqual(normalize_email("ada@googlemail.com"), "ada@gmail.com")

    def test_non_gmail_dots_kept(self):
        self.assertEqual(normalize_email("a.da@example.com"), "a.da@example.com")


class TestValidation(unittest.TestCase):
    def test_valid(self):
        for e in ("a@b.co", "first.last+tag@sub.example.com", "u123@example.org"):
            self.assertTrue(is_valid_email(e), e)

    def test_invalid(self):
        for e in ("", "no-at-sign", "a@@b.com", "a@b", "a b@c.com", ".a@b.com",
                  "a.@b.com", "a..b@c.com", "a@.com", "a@b..com", "a@-b.com", "@b.com"):
            self.assertFalse(is_valid_email(e), e)


class TestCsvAndPipeline(unittest.TestCase):
    CSV = (
        "email,name,city,vip\n"
        "Ada@Example.com,Ada,Hangzhou,yes\n"
        "ada+promo@example.com,Ada Clone,Hangzhou,\n"
        "bo@example.com,Bo,Shanghai,\n"
        "not-an-email,Bad,Nowhere,\n"
        "cy@example.com,Cy,Beijing,yes\n"
    )

    def test_load_csv(self):
        rows = load_from_csv_text(self.CSV)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0].name, "Ada")
        self.assertEqual(rows[0].fields["city"], "Hangzhou")

    def test_missing_email_column(self):
        with self.assertRaises(ValueError):
            load_from_csv_text("name\nAda\n")

    def test_dedup_keeps_first(self):
        rows = load_from_csv_text(self.CSV)
        deduped = dedup_recipients(rows)
        emails = [r.email for r in deduped]
        self.assertIn("Ada@Example.com", emails)
        self.assertNotIn("ada+promo@example.com", emails)

    def test_unsubscribe_filter_normalized(self):
        rows = [Recipient("ada@example.com"), Recipient("bo@example.com")]
        kept = filter_unsubscribed(rows, ["ADA+tag@example.com"])
        self.assertEqual([r.email for r in kept], ["bo@example.com"])

    def test_split_valid(self):
        valid, invalid = split_valid(load_from_csv_text(self.CSV))
        self.assertEqual(len(valid), 4)
        self.assertEqual(len(invalid), 1)

    def test_clean_pipeline_stats(self):
        result = clean_recipients(load_from_csv_text(self.CSV), unsubscribed=["cy@example.com"])
        self.assertEqual(result["total"], 5)
        self.assertEqual(result["invalid"], 1)
        self.assertEqual(result["duplicates_removed"], 1)
        self.assertEqual(result["unsubscribed_removed"], 1)
        self.assertEqual(result["kept"], 2)
        self.assertEqual([r.email for r in result["recipients"]], ["Ada@Example.com", "bo@example.com"])

    def test_context_includes_fields(self):
        r = Recipient("ada@example.com", name="Ada", fields={"city": "Hangzhou"})
        self.assertEqual(r.context(), {"city": "Hangzhou", "email": "ada@example.com", "name": "Ada"})


class TestRandomDedupAgainstBruteForce(unittest.TestCase):
    def test_random_dedup_matches_brute_force(self):
        rng = random.Random(20261208)
        bases = [f"user{i}@example.com" for i in range(30)] + [f"g.user{i}@gmail.com" for i in range(10)]
        recipients = []
        for _ in range(300):
            base = rng.choice(bases)
            variant = base
            roll = rng.random()
            if roll < 0.3:
                local, domain = base.split("@")
                variant = f"{local}+tag{rng.randint(1, 5)}@{domain}"
            elif roll < 0.5:
                variant = base.upper()
            recipients.append(Recipient(variant))
        # Brute force: first occurrence per normalized email, by explicit scan.
        expected = []
        for r in recipients:
            if all(normalize_email(r.email) != normalize_email(e.email) for e in expected):
                expected.append(r)
        actual = dedup_recipients(recipients)
        self.assertEqual([r.email for r in actual], [r.email for r in expected])
        self.assertEqual(len(actual), len({normalize_email(r.email) for r in recipients}))


if __name__ == "__main__":
    unittest.main()
