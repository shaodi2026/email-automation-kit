"""Command-line interface: render, clean, simulate, analytics, bounce."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analytics import aggregate_by_campaign, best_send_hour, load_events_csv_text
from .bounce import process_bounces
from .queue import SendQueue, SimulatedSender
from .recipients import clean_recipients, load_from_csv_text
from .template import render_template


def _cmd_render(args) -> int:
    context = json.loads(args.context)
    defaults = json.loads(args.defaults) if args.defaults else None
    print(render_template(args.template, context, missing=args.missing, defaults=defaults))
    return 0


def _cmd_clean(args) -> int:
    recipients = load_from_csv_text(Path(args.csv).read_text(encoding="utf-8"))
    unsubscribed = [e.strip() for e in args.unsubscribe.split(",") if e.strip()] if args.unsubscribe else []
    result = clean_recipients(recipients, unsubscribed)
    summary = {k: v for k, v in result.items() if k not in ("recipients", "invalid_recipients")}
    summary["kept_emails"] = [r.email for r in result["recipients"]]
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _cmd_simulate(args) -> int:
    recipients = load_from_csv_text(Path(args.csv).read_text(encoding="utf-8"))
    cleaned = clean_recipients(recipients)["recipients"]
    sender = SimulatedSender(fail_emails=[e.strip() for e in args.fail.split(",") if e.strip()] if args.fail else [])
    queue = SendQueue(rate_per_minute=args.rate, max_retries=args.retries, sender=sender)
    queue.enqueue_many([
        {"email": r.email, "subject": render_template(args.subject, r.context()),
         "body": render_template(args.template, r.context()), "campaign": args.campaign}
        for r in cleaned
    ])
    result = queue.process()
    print(json.dumps({**result, **queue.summary(),
                      "log": [e.as_dict() for e in queue.log]}, ensure_ascii=False, indent=2))
    return 0


def _cmd_analytics(args) -> int:
    events = load_events_csv_text(Path(args.csv).read_text(encoding="utf-8"))
    print(json.dumps({"by_campaign": aggregate_by_campaign(events),
                      "best_send_hour": best_send_hour(events)}, ensure_ascii=False, indent=2))
    return 0


def _cmd_bounce(args) -> int:
    records = json.loads(Path(args.json).read_text(encoding="utf-8"))
    result = process_bounces(records)
    print(json.dumps({"counts": result["counts"], "suppression": result["suppression"].stats(),
                      "suppressed_emails": result["suppression"].emails()}, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="email-automation-kit", description="Simulated email automation toolkit (no real sending).")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("render", help="render one template")
    p.add_argument("--template", required=True)
    p.add_argument("--context", required=True, help="JSON object")
    p.add_argument("--missing", default="blank", choices=["error", "keep", "blank", "default"])
    p.add_argument("--defaults", default="")
    p.set_defaults(func=_cmd_render)

    p = sub.add_parser("clean", help="validate/dedup/filter a recipient CSV")
    p.add_argument("--csv", required=True)
    p.add_argument("--unsubscribe", default="")
    p.set_defaults(func=_cmd_clean)

    p = sub.add_parser("simulate", help="simulate a rate-limited send (no real email)")
    p.add_argument("--csv", required=True)
    p.add_argument("--subject", required=True)
    p.add_argument("--template", required=True)
    p.add_argument("--campaign", default="default")
    p.add_argument("--rate", type=int, default=60)
    p.add_argument("--retries", type=int, default=2)
    p.add_argument("--fail", default="")
    p.set_defaults(func=_cmd_simulate)

    p = sub.add_parser("analytics", help="aggregate an events CSV")
    p.add_argument("--csv", required=True)
    p.set_defaults(func=_cmd_analytics)

    p = sub.add_parser("bounce", help="classify bounces from a JSON list")
    p.add_argument("--json", required=True)
    p.set_defaults(func=_cmd_bounce)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
