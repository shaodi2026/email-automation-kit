"""Open/click analytics: event import, aggregation, best send hour."""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from dataclasses import dataclass

from .recipients import normalize_email

EVENT_TYPES = ("send", "open", "click")


@dataclass
class Event:
    campaign: str
    email: str
    event_type: str  # send | open | click
    hour: int = 0  # 0-23, local send hour

    def __post_init__(self):
        if self.event_type not in EVENT_TYPES:
            raise ValueError(f"event_type must be one of {EVENT_TYPES}")
        if not 0 <= self.hour <= 23:
            raise ValueError("hour must be 0-23")


def load_events_csv_text(text: str) -> list[Event]:
    """Parse CSV with columns campaign,email,event_type,hour."""
    reader = csv.DictReader(io.StringIO(text))
    events: list[Event] = []
    for row in reader:
        events.append(Event(
            campaign=(row.get("campaign") or "").strip(),
            email=(row.get("email") or "").strip(),
            event_type=(row.get("event_type") or "").strip().lower(),
            hour=int(row.get("hour") or 0),
        ))
    return events


def _rate(num: int, den: int) -> float:
    return round(num / den, 4) if den else 0.0


def aggregate_by_campaign(events: list[Event]) -> dict[str, dict]:
    """Per-campaign totals with unique opens/clicks and rates."""
    sends: dict[str, int] = defaultdict(int)
    opens: dict[str, int] = defaultdict(int)
    clicks: dict[str, int] = defaultdict(int)
    uniq_open: dict[str, set] = defaultdict(set)
    uniq_click: dict[str, set] = defaultdict(set)
    for e in events:
        key = normalize_email(e.email)
        if e.event_type == "send":
            sends[e.campaign] += 1
        elif e.event_type == "open":
            opens[e.campaign] += 1
            uniq_open[e.campaign].add(key)
        elif e.event_type == "click":
            clicks[e.campaign] += 1
            uniq_click[e.campaign].add(key)
    campaigns = sorted(set(sends) | set(opens) | set(clicks))
    out: dict[str, dict] = {}
    for c in campaigns:
        s, o, k = sends[c], len(uniq_open[c]), len(uniq_click[c])
        out[c] = {
            "sent": s,
            "opens": opens[c],
            "unique_opens": o,
            "clicks": clicks[c],
            "unique_clicks": k,
            "open_rate": _rate(o, s),
            "click_rate": _rate(k, s),
            "click_to_open": _rate(k, o),
        }
    return out


def aggregate_by_recipient(events: list[Event]) -> dict[str, dict]:
    """Per-recipient (normalized email) engagement counts."""
    agg: dict[str, dict] = {}
    for e in events:
        key = normalize_email(e.email)
        row = agg.setdefault(key, {"send": 0, "open": 0, "click": 0, "campaigns": set()})
        row[e.event_type] += 1
        row["campaigns"].add(e.campaign)
    for row in agg.values():
        row["campaigns"] = sorted(row["campaigns"])
        row["engaged"] = row["open"] > 0 or row["click"] > 0
    return agg


def best_send_hour(events: list[Event]) -> dict:
    """Rank send hours by unique-open rate. Returns ranking + best hour.

    Hours with zero sends are omitted. Ties break toward more sends,
    then toward the earlier hour, so results are deterministic.
    """
    sends: dict[int, int] = defaultdict(int)
    uniq_open: dict[int, set] = defaultdict(set)
    for e in events:
        if e.event_type == "send":
            sends[e.hour] += 1
        elif e.event_type == "open":
            uniq_open[e.hour].add(normalize_email(e.email))
    ranking = []
    for hour in sorted(sends):
        s = sends[hour]
        o = len(uniq_open[hour])
        ranking.append({"hour": hour, "sent": s, "unique_opens": o, "open_rate": _rate(o, s)})
    ranking.sort(key=lambda r: (-r["open_rate"], -r["sent"], r["hour"]))
    return {"best_hour": ranking[0]["hour"] if ranking else None, "ranking": ranking}
