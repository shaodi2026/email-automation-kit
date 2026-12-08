"""Simulated send queue with per-minute rate limiting and retries.

No real email is sent. The simulated sender produces a send log that a
real SMTP/API sender could replace behind the same interface.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .recipients import normalize_email


@dataclass
class SendJob:
    job_id: int
    email: str
    subject: str
    body: str
    campaign: str = "default"
    status: str = "pending"  # pending | sent | failed
    attempts: int = 0
    scheduled_minute: int = 0
    last_error: str = ""


@dataclass
class LogEntry:
    minute: int
    email: str
    campaign: str
    status: str  # sent | failed | retry
    attempt: int
    detail: str = ""

    def as_dict(self) -> dict:
        return {"minute": self.minute, "email": self.email, "campaign": self.campaign,
                "status": self.status, "attempt": self.attempt, "detail": self.detail}


class SimulatedSender:
    """Deterministic simulated sender.

    Fails for emails in ``fail_emails`` (normalized) or whose domain is in
    ``fail_domains``. Optionally fails the first attempt for emails in
    ``flaky_emails`` and succeeds on retry.
    """

    def __init__(self, fail_emails: Iterable[str] = (), fail_domains: Iterable[str] = (),
                 flaky_emails: Iterable[str] = ()):
        self.fail_emails = {normalize_email(e) for e in fail_emails}
        self.fail_domains = {d.strip().lower() for d in fail_domains}
        self.flaky_emails = {normalize_email(e) for e in flaky_emails}

    def send(self, job: SendJob) -> tuple[bool, str]:
        norm = normalize_email(job.email)
        domain = norm.rsplit("@", 1)[-1] if "@" in norm else ""
        if norm in self.fail_emails or domain in self.fail_domains:
            return False, "550 mailbox unavailable (simulated)"
        if norm in self.flaky_emails and job.attempts == 0:
            return False, "421 temporary failure (simulated)"
        return True, "250 OK (simulated)"


@dataclass
class SendQueue:
    rate_per_minute: int = 60
    max_retries: int = 2
    sender: SimulatedSender = field(default_factory=SimulatedSender)
    jobs: list[SendJob] = field(default_factory=list)
    log: list[LogEntry] = field(default_factory=list)
    paused: bool = False
    _next_id: int = 1

    def __post_init__(self):
        if self.rate_per_minute < 1:
            raise ValueError("rate_per_minute must be >= 1")
        if self.max_retries < 0:
            raise ValueError("max_retries must be >= 0")

    def enqueue(self, email: str, subject: str, body: str, campaign: str = "default") -> SendJob:
        job = SendJob(job_id=self._next_id, email=email, subject=subject, body=body, campaign=campaign)
        self._next_id += 1
        self.jobs.append(job)
        self._reschedule()
        return job

    def enqueue_many(self, items: Iterable[dict], campaign: str = "default") -> list[SendJob]:
        out = []
        for item in items:
            job = SendJob(job_id=self._next_id, email=item["email"], subject=item["subject"],
                          body=item["body"], campaign=item.get("campaign", campaign))
            self._next_id += 1
            self.jobs.append(job)
            out.append(job)
        self._reschedule()
        return out

    def _reschedule(self) -> None:
        pending = [j for j in self.jobs if j.status == "pending"]
        for i, job in enumerate(pending):
            job.scheduled_minute = i // self.rate_per_minute

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    @property
    def retry_queue(self) -> list[SendJob]:
        return [j for j in self.jobs if j.status == "pending" and j.attempts > 0]

    @property
    def pending_count(self) -> int:
        return sum(1 for j in self.jobs if j.status == "pending")

    def process(self) -> dict:
        """Process all pending jobs (respecting pause). Returns summary."""
        if self.paused:
            return {"sent": 0, "failed": 0, "retried": 0, "paused": True, "pending": self.pending_count}
        sent = failed = retried = 0
        # Work through jobs in scheduled order; retries re-enter at the end
        # of the same run, scheduled one minute after their last attempt.
        pending = sorted([j for j in self.jobs if j.status == "pending"],
                         key=lambda j: (j.scheduled_minute, j.job_id))
        queue = list(pending)
        while queue:
            job = queue.pop(0)
            ok, detail = self.sender.send(job)
            job.attempts += 1
            if ok:
                job.status = "sent"
                job.last_error = ""
                sent += 1
                self.log.append(LogEntry(job.scheduled_minute, job.email, job.campaign, "sent", job.attempts, detail))
            elif job.attempts <= self.max_retries:
                job.last_error = detail
                job.scheduled_minute += 1
                retried += 1
                self.log.append(LogEntry(job.scheduled_minute, job.email, job.campaign, "retry", job.attempts, detail))
                queue.append(job)
            else:
                job.status = "failed"
                job.last_error = detail
                failed += 1
                self.log.append(LogEntry(job.scheduled_minute, job.email, job.campaign, "failed", job.attempts, detail))
        self._reschedule()
        return {"sent": sent, "failed": failed, "retried": retried, "paused": False, "pending": self.pending_count}

    def summary(self) -> dict:
        counts = {"pending": 0, "sent": 0, "failed": 0}
        for j in self.jobs:
            counts[j.status] = counts.get(j.status, 0) + 1
        minutes = max((e.minute for e in self.log), default=0) + (1 if self.log else 0)
        return {**counts, "total": len(self.jobs), "log_entries": len(self.log), "simulated_minutes": minutes}
