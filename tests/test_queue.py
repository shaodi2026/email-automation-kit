import unittest

from email_automation_kit.queue import SendQueue, SimulatedSender


def make_queue(n=5, rate=2, **kw):
    q = SendQueue(rate_per_minute=rate, **kw)
    q.enqueue_many([{"email": f"u{i}@example.com", "subject": "S", "body": "B"} for i in range(n)])
    return q


class TestQueue(unittest.TestCase):
    def test_rate_limit_scheduling(self):
        q = make_queue(n=5, rate=2)
        self.assertEqual([j.scheduled_minute for j in q.jobs], [0, 0, 1, 1, 2])

    def test_all_sent(self):
        q = make_queue(n=5, rate=2)
        result = q.process()
        self.assertEqual(result["sent"], 5)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(q.summary()["sent"], 5)
        self.assertEqual(len(q.log), 5)

    def test_permanent_failure_after_retries(self):
        sender = SimulatedSender(fail_emails=["u1@example.com"])
        q = make_queue(n=3, rate=10, max_retries=2, sender=sender)
        result = q.process()
        self.assertEqual(result["sent"], 2)
        self.assertEqual(result["failed"], 1)
        failed_job = [j for j in q.jobs if j.status == "failed"][0]
        self.assertEqual(failed_job.attempts, 3)  # initial + 2 retries
        self.assertEqual(result["retried"], 2)

    def test_flaky_succeeds_on_retry(self):
        sender = SimulatedSender(flaky_emails=["u0@example.com"])
        q = make_queue(n=2, rate=10, max_retries=2, sender=sender)
        result = q.process()
        self.assertEqual(result["sent"], 2)
        self.assertEqual(result["failed"], 0)
        self.assertEqual(result["retried"], 1)

    def test_fail_domain(self):
        sender = SimulatedSender(fail_domains=["bad.example"])
        q = SendQueue(rate_per_minute=10, max_retries=0, sender=sender)
        q.enqueue("a@bad.example", "S", "B")
        q.enqueue("b@example.com", "S", "B")
        result = q.process()
        self.assertEqual((result["sent"], result["failed"]), (1, 1))

    def test_pause_blocks_processing(self):
        q = make_queue(n=3)
        q.pause()
        result = q.process()
        self.assertTrue(result["paused"])
        self.assertEqual(result["sent"], 0)
        self.assertEqual(q.pending_count, 3)
        self.assertEqual(q.log, [])

    def test_resume_after_pause(self):
        q = make_queue(n=3)
        q.pause()
        q.process()
        q.resume()
        result = q.process()
        self.assertEqual(result["sent"], 3)

    def test_log_entries_have_minutes(self):
        q = make_queue(n=4, rate=2)
        q.process()
        minutes = sorted(e.minute for e in q.log)
        self.assertEqual(minutes, [0, 0, 1, 1])
        self.assertEqual(q.summary()["simulated_minutes"], 2)

    def test_invalid_rate(self):
        with self.assertRaises(ValueError):
            SendQueue(rate_per_minute=0)

    def test_enqueue_single(self):
        q = SendQueue(rate_per_minute=1)
        job = q.enqueue("a@example.com", "Hi", "Body", campaign="launch")
        self.assertEqual(job.campaign, "launch")
        self.assertEqual(job.status, "pending")


if __name__ == "__main__":
    unittest.main()
