"""Recipient management: CSV import, dedup, unsubscribe filter, validation."""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def normalize_email(email: str) -> str:
    """Normalize an email for dedup: trim, lowercase, drop +tag, gmail dots."""
    e = email.strip().lower()
    if "@" not in e:
        return e
    local, domain = e.rsplit("@", 1)
    local = local.split("+", 1)[0]
    if domain in ("gmail.com", "googlemail.com"):
        local = local.replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}"


def is_valid_email(email: str) -> bool:
    """Pragmatic email validation (format only, no DNS lookup)."""
    if not email or len(email) > 254:
        return False
    e = email.strip()
    if e != email.strip() or " " in e or e.count("@") != 1:
        return False
    if not _EMAIL_RE.match(e):
        return False
    local, domain = e.rsplit("@", 1)
    if not local or len(local) > 64:
        return False
    if local.startswith(".") or local.endswith(".") or ".." in local:
        return False
    if domain.startswith(".") or domain.endswith(".") or ".." in domain:
        return False
    if domain.startswith("-") or domain.endswith("-"):
        return False
    labels = domain.split(".")
    if any(not lab or lab.startswith("-") or lab.endswith("-") for lab in labels):
        return False
    return True


@dataclass
class Recipient:
    email: str
    name: str = ""
    fields: dict[str, str] = field(default_factory=dict)

    @property
    def normalized(self) -> str:
        return normalize_email(self.email)

    @property
    def valid(self) -> bool:
        return is_valid_email(self.email)

    def context(self) -> dict[str, str]:
        ctx = dict(self.fields)
        ctx["email"] = self.email
        if self.name:
            ctx.setdefault("name", self.name)
        return ctx


def load_from_csv_text(text: str) -> list[Recipient]:
    """Parse CSV text with an ``email`` column (case-insensitive)."""
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        return []
    lower_map = {fn.lower().strip(): fn for fn in reader.fieldnames if fn}
    if "email" not in lower_map:
        raise ValueError("CSV must contain an 'email' column")
    email_key = lower_map["email"]
    name_key = lower_map.get("name")
    recipients: list[Recipient] = []
    for row in reader:
        email = (row.get(email_key) or "").strip()
        if not email:
            continue
        fields = {}
        for fn in reader.fieldnames:
            if fn in (email_key, name_key):
                continue
            fields[fn.strip()] = (row.get(fn) or "").strip()
        recipients.append(Recipient(email=email, name=(row.get(name_key) or "").strip() if name_key else "", fields=fields))
    return recipients


def load_from_csv(path: str | Path) -> list[Recipient]:
    return load_from_csv_text(Path(path).read_text(encoding="utf-8"))


def dedup_recipients(recipients: Iterable[Recipient]) -> list[Recipient]:
    """Keep first occurrence per normalized email."""
    seen: set[str] = set()
    out: list[Recipient] = []
    for r in recipients:
        key = r.normalized
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def filter_unsubscribed(recipients: Iterable[Recipient], unsubscribed: Iterable[str]) -> list[Recipient]:
    blocked = {normalize_email(e) for e in unsubscribed}
    return [r for r in recipients if r.normalized not in blocked]


def split_valid(recipients: Iterable[Recipient]) -> tuple[list[Recipient], list[Recipient]]:
    valid, invalid = [], []
    for r in recipients:
        (valid if r.valid else invalid).append(r)
    return valid, invalid


def clean_recipients(
    recipients: list[Recipient],
    unsubscribed: Iterable[str] = (),
) -> dict:
    """Full pipeline: validate -> dedup -> unsubscribe filter. Returns stats dict."""
    valid, invalid = split_valid(recipients)
    deduped = dedup_recipients(valid)
    filtered = filter_unsubscribed(deduped, unsubscribed)
    return {
        "total": len(recipients),
        "invalid": len(invalid),
        "duplicates_removed": len(valid) - len(deduped),
        "unsubscribed_removed": len(deduped) - len(filtered),
        "kept": len(filtered),
        "recipients": filtered,
        "invalid_recipients": invalid,
    }
