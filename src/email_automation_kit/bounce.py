"""Bounce classification and suppression-list management."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .recipients import Recipient, normalize_email

HARD = "hard"
SOFT = "soft"
COMPLAINT = "complaint"
UNKNOWN = "unknown"

_COMPLAINT_HINTS = ("spam complaint", "complaint", "abuse", "marked as spam", "feedback loop", "fbl")
_HARD_HINTS = ("user unknown", "no such user", "mailbox not found", "domain not found",
               "does not exist", "invalid recipient", "account disabled", "no mx")
_SOFT_HINTS = ("mailbox full", "quota", "temporarily", "try again", "greylist",
               "rate limit", "too many", "server busy", "timeout")


def classify_bounce(smtp_code: int | str | None = None, message: str = "") -> str:
    """Classify a bounce as hard / soft / complaint / unknown.

    Complaint hints win first, then explicit message hints, then the
    SMTP class (5xx hard, 4xx soft).
    """
    msg = (message or "").lower()
    if any(h in msg for h in _COMPLAINT_HINTS):
        return COMPLAINT
    if any(h in msg for h in _HARD_HINTS):
        return HARD
    if any(h in msg for h in _SOFT_HINTS):
        return SOFT
    code = None
    if smtp_code is not None:
        try:
            code = int(str(smtp_code).strip()[:3])
        except ValueError:
            code = None
    if code is not None:
        if 500 <= code <= 599:
            return HARD
        if 400 <= code <= 499:
            return SOFT
    return UNKNOWN


@dataclass
class SuppressionList:
    """Emails that must never be mailed again (hard bounces + complaints)."""

    entries: dict[str, dict] = field(default_factory=dict)

    def add(self, email: str, bounce_type: str, reason: str = "") -> bool:
        """Add if suppressible. Returns True when newly added."""
        if bounce_type not in (HARD, COMPLAINT):
            return False
        key = normalize_email(email)
        if key in self.entries:
            return False
        self.entries[key] = {"email": key, "type": bounce_type, "reason": reason}
        return True

    def contains(self, email: str) -> bool:
        return normalize_email(email) in self.entries

    def filter_recipients(self, recipients: Iterable[Recipient]) -> list[Recipient]:
        return [r for r in recipients if not self.contains(r.email)]

    def stats(self) -> dict:
        counts = {HARD: 0, COMPLAINT: 0}
        for e in self.entries.values():
            counts[e["type"]] = counts.get(e["type"], 0) + 1
        return {"total": len(self.entries), **counts}

    def emails(self) -> list[str]:
        return sorted(self.entries)


def process_bounces(records: Iterable[dict]) -> dict:
    """Classify bounce records and build a suppression list.

    Each record: {email, smtp_code (optional), message (optional)}.
    Soft/unknown bounces are counted but not suppressed.
    """
    suppression = SuppressionList()
    counts = {HARD: 0, SOFT: 0, COMPLAINT: 0, UNKNOWN: 0}
    classified = []
    for rec in records:
        btype = classify_bounce(rec.get("smtp_code"), rec.get("message", ""))
        counts[btype] += 1
        added = suppression.add(rec["email"], btype, reason=rec.get("message", ""))
        classified.append({"email": rec["email"], "type": btype, "suppressed": added})
    return {"counts": counts, "suppression": suppression, "classified": classified}
