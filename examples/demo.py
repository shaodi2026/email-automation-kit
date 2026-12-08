"""End-to-end demo: clean recipients, merge, simulate send, analyze, suppress.

Run: PYTHONPATH=src python3 examples/demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from email_automation_kit import (  # noqa: E402
    Event, SendQueue, SimulatedSender, aggregate_by_campaign, best_send_hour,
    clean_recipients, load_from_csv_text, process_bounces, render_template,
)

CSV = """email,name,city,vip,coupon
Ada@Example.com,Ada,Hangzhou,yes,SAVE20
ada+promo@example.com,Ada Clone,Hangzhou,,
bo@example.com,Bo,Shanghai,,SAVE10
not-an-email,Bad,Nowhere,,
cy@example.com,Cy,Beijing,yes,
di@example.com,Di,Hangzhou,,
"""

TEMPLATE = "Hi {{name}}, your {{city}} store picks are ready.{{#if vip}} VIP early access is on.{{/if}}{{#if coupon}} Use {{coupon}} today.{{/if}}"
SUBJECT = "{{name}}, this week's picks for {{city}}"


def main() -> None:
    print("== 1. Recipient cleaning ==")
    result = clean_recipients(load_from_csv_text(CSV), unsubscribed=["cy@example.com"])
    print(f"total={result['total']} invalid={result['invalid']} duplicates_removed={result['duplicates_removed']} "
          f"unsubscribed_removed={result['unsubscribed_removed']} kept={result['kept']}")
    kept = result["recipients"]
    print("kept:", ", ".join(r.email for r in kept))

    print()
    print("== 2. Mail merge ==")
    for r in kept:
        print(f"[{r.email}] {render_template(SUBJECT, r.context())}")
        print(f"  {render_template(TEMPLATE, r.context())}")
    print("missing=keep:", render_template("Hi {{name}} from {{planet}}", {"name": "Ada"}, missing="keep"))
    print("missing=default:", render_template("Hi {{name}}", {}, missing="default", defaults={"name": "friend"}))

    print()
    print("== 3. Simulated send queue (rate 2/min, no real email) ==")
    sender = SimulatedSender(fail_emails=["di@example.com"], flaky_emails=["bo@example.com"])
    queue = SendQueue(rate_per_minute=2, max_retries=2, sender=sender)
    queue.enqueue_many([
        {"email": r.email, "subject": render_template(SUBJECT, r.context()),
         "body": render_template(TEMPLATE, r.context()), "campaign": "weekly-picks"}
        for r in kept
    ])
    queue.pause()
    print("paused process:", queue.process())
    queue.resume()
    print("resumed process:", queue.process())
    for entry in queue.log:
        print(f"  minute={entry.minute} {entry.email} status={entry.status} attempt={entry.attempt}")
    print("summary:", queue.summary())

    print()
    print("== 4. Open/click analytics ==")
    events = [
        Event("weekly-picks", "ada@example.com", "send", 9),
        Event("weekly-picks", "bo@example.com", "send", 9),
        Event("weekly-picks", "di@example.com", "send", 9),
        Event("weekly-picks", "ada@example.com", "open", 9),
        Event("weekly-picks", "ada+tag@example.com", "open", 9),
        Event("weekly-picks", "bo@example.com", "open", 9),
        Event("weekly-picks", "ada@example.com", "click", 9),
        Event("evening-flash", "ada@example.com", "send", 20),
        Event("evening-flash", "bo@example.com", "send", 20),
        Event("evening-flash", "bo@example.com", "open", 20),
    ]
    for campaign, row in aggregate_by_campaign(events).items():
        print(f"{campaign}: sent={row['sent']} unique_opens={row['unique_opens']} unique_clicks={row['unique_clicks']} "
              f"open_rate={row['open_rate']} click_rate={row['click_rate']} click_to_open={row['click_to_open']}")
    best = best_send_hour(events)
    print(f"best_hour={best['best_hour']} ranking={best['ranking']}")

    print()
    print("== 5. Bounce classification & suppression ==")
    bounces = process_bounces([
        {"email": "di@example.com", "smtp_code": 550, "message": "User unknown"},
        {"email": "bo@example.com", "smtp_code": 452, "message": "Mailbox full"},
        {"email": "angry@example.com", "smtp_code": 550, "message": "spam complaint"},
        {"email": "odd@example.com", "message": "mystery failure"},
    ])
    print("counts:", bounces["counts"])
    print("suppressed:", bounces["suppression"].emails())
    print("next send list:", [r.email for r in bounces["suppression"].filter_recipients(kept)])


if __name__ == "__main__":
    main()
