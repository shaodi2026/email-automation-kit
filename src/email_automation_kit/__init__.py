"""email-automation-kit: simulated bulk-email automation for small teams."""
from .analytics import Event, aggregate_by_campaign, aggregate_by_recipient, best_send_hour, load_events_csv_text
from .bounce import SuppressionList, classify_bounce, process_bounces
from .queue import SendJob, SendQueue, SimulatedSender
from .recipients import Recipient, clean_recipients, dedup_recipients, filter_unsubscribed, is_valid_email, load_from_csv, load_from_csv_text, normalize_email
from .template import extract_variables, render_many, render_template

__version__ = "0.1.0"

__all__ = [
    "Event", "Recipient", "SendJob", "SendQueue", "SimulatedSender", "SuppressionList",
    "aggregate_by_campaign", "aggregate_by_recipient", "best_send_hour", "classify_bounce",
    "clean_recipients", "dedup_recipients", "extract_variables", "filter_unsubscribed",
    "is_valid_email", "load_events_csv_text", "load_from_csv", "load_from_csv_text",
    "normalize_email", "process_bounces", "render_many", "render_template", "__version__",
]
