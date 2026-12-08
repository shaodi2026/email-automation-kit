# email-automation-kit

[![Tests](https://github.com/xx6708603-sys/email-automation-kit/actions/workflows/tests.yml/badge.svg)](https://github.com/xx6708603-sys/email-automation-kit/actions/workflows/tests.yml) ![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

Zero-dependency Python 3.11+ toolkit for bulk-email automation workflows:
mail merge, recipient cleaning, a rate-limited **simulated** send queue,
open/click analytics, and bounce suppression. It never sends real email —
the simulated sender produces the same kind of log a real SMTP/API sender
would, so a campaign can be rehearsed end to end before any provider is wired in.

## Use cases

- **Small-business weekly newsletters / promo blasts**: clean a CSV list
  (dedup `ada+promo@…` against `Ada@…`, drop invalid and unsubscribed
  addresses), merge per-recipient subject/body with VIP and coupon blocks,
  rehearse the send at your provider's per-minute rate, then read the
  simulated log to spot bad addresses before a real send.
- **Transactional-style bulk notices** (price changes, schedule updates):
  conditional blocks show a coupon or deadline paragraph only to recipients
  who have that field.
- **Post-campaign review**: import send/open/click events, compare campaigns
  by unique open/click rates, and rank send hours to pick the next slot.
- **List hygiene after a bounce report**: classify hard/soft/complaint
  bounces, auto-suppress hard bounces and complaints, and export the cleaned
  next-send list.

## Install

No dependencies. From a checkout:

```bash
pip install .
# or run without installing:
PYTHONPATH=src python3 examples/demo.py
```

Requires Python 3.11+.

## Quick start

```python
from email_automation_kit import (
    SendQueue, SimulatedSender, clean_recipients,
    load_from_csv_text, render_template,
)

csv_text = "email,name,city,vip,coupon\nAda@Example.com,Ada,Hangzhou,yes,SAVE20\n"
result = clean_recipients(load_from_csv_text(csv_text), unsubscribed=[])
template = "Hi {{name}}, your {{city}} picks are ready.{{#if vip}} VIP early access is on.{{/if}}"
for r in result["recipients"]:
    print(render_template(template, r.context()))
```

Template syntax: `{{name}}` variables, nested `{{#if field}}...{{/if}}`
blocks, and missing-variable policies `error` / `keep` / `blank` / `default`.

CLI:

```bash
email-automation-kit render --template "Hi {{name}}" --context '{"name": "Ada"}'
email-automation-kit clean --csv recipients.csv --unsubscribe cy@example.com
email-automation-kit simulate --csv recipients.csv --subject "Hi {{name}}" --template "Body {{city}}" --rate 2
email-automation-kit analytics --csv events.csv
email-automation-kit bounce --json bounces.json
```

## Real example output

Output of `PYTHONPATH=src python3 examples/demo.py`, captured verbatim:

```text
== 1. Recipient cleaning ==
total=6 invalid=1 duplicates_removed=1 unsubscribed_removed=1 kept=3
kept: Ada@Example.com, bo@example.com, di@example.com

== 2. Mail merge ==
[Ada@Example.com] Ada, this week's picks for Hangzhou
  Hi Ada, your Hangzhou store picks are ready. VIP early access is on. Use SAVE20 today.
[bo@example.com] Bo, this week's picks for Shanghai
  Hi Bo, your Shanghai store picks are ready. Use SAVE10 today.
[di@example.com] Di, this week's picks for Hangzhou
  Hi Di, your Hangzhou store picks are ready.
missing=keep: Hi Ada from {{planet}}
missing=default: Hi friend

== 3. Simulated send queue (rate 2/min, no real email) ==
paused process: {'sent': 0, 'failed': 0, 'retried': 0, 'paused': True, 'pending': 3}
resumed process: {'sent': 2, 'failed': 1, 'retried': 3, 'paused': False, 'pending': 0}
  minute=0 Ada@Example.com status=sent attempt=1
  minute=1 bo@example.com status=retry attempt=1
  minute=2 di@example.com status=retry attempt=1
  minute=1 bo@example.com status=sent attempt=2
  minute=3 di@example.com status=retry attempt=2
  minute=3 di@example.com status=failed attempt=3
summary: {'pending': 0, 'sent': 2, 'failed': 1, 'total': 3, 'log_entries': 6, 'simulated_minutes': 4}

== 4. Open/click analytics ==
evening-flash: sent=2 unique_opens=1 unique_clicks=0 open_rate=0.5 click_rate=0.0 click_to_open=0.0
weekly-picks: sent=3 unique_opens=2 unique_clicks=1 open_rate=0.6667 click_rate=0.3333 click_to_open=0.5
best_hour=9 ranking=[{'hour': 9, 'sent': 3, 'unique_opens': 2, 'open_rate': 0.6667}, {'hour': 20, 'sent': 2, 'unique_opens': 1, 'open_rate': 0.5}]

== 5. Bounce classification & suppression ==
counts: {'hard': 1, 'soft': 1, 'complaint': 1, 'unknown': 1}
suppressed: ['angry@example.com', 'di@example.com']
next send list: ['Ada@Example.com', 'bo@example.com']
```

## How it works

| Module | Responsibility |
| --- | --- |
| `template.py` | `{{var}}` merge, nested `{{#if}}` blocks, missing-variable policies |
| `recipients.py` | CSV import, normalization (case, `+tag`, Gmail dots), dedup, unsubscribe filter, validation |
| `queue.py` | Simulated sender, per-minute rate-limit scheduling, retry queue, pause/resume, send log |
| `analytics.py` | Event import, per-campaign/per-recipient aggregation, open/click rates, best send hour |
| `bounce.py` | Hard/soft/complaint/unknown classification, suppression list, statistics |
| `cli.py` | `render` / `clean` / `simulate` / `analytics` / `bounce` subcommands |

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

57 tests, all passing. The suite includes seeded random cross-checks:
recipient dedup is compared against a brute-force first-occurrence scan
(300 random recipients), and campaign/best-hour aggregation is compared
against a brute-force recount (600 random events).

## Limitations

- **No real sending.** `SimulatedSender` is deterministic and offline; swap in
  an SMTP/API sender behind the same `send(job) -> (ok, detail)` interface
  for production, and add provider-specific throttling, authentication
  (SPF/DKIM/DMARC), and unsubscribe-link handling there.
- Email validation is format-only (no DNS/MX lookup, no mailbox probing).
- Bounce classification uses SMTP class plus message hints; provider-specific
  codes (e.g. enhanced status codes like `5.7.1`) are matched on their
  leading class and hints, not a full enhanced-code table.
- Best-send-hour analysis uses unique opens per send hour; it does not model
  time zones, weekday effects, or statistical significance on small samples.
- Templates support variables and `{{#if}}` blocks only — no loops,
  filters, or HTML escaping. Escape user data before putting it in HTML mail.

## Monetization / service fit

This kit is the rehearsal and hygiene layer of an AI workflow-automation
service for small businesses:

- **List-cleaning + campaign rehearsal as a service**: import a client's
  messy CSV, deliver the cleaned list with a dedup/invalid/unsubscribe
  report, and a simulated send log at their provider's rate — priced per
  list or per campaign.
- **Merge-template production**: build subject/body templates with
  conditional coupon/VIP blocks per client segment.
- **Analytics retainer**: monthly campaign aggregation and best-send-hour
  reports from exported provider events.
- **Bounce-suppression maintenance**: turn provider bounce exports into a
  maintained suppression list so the next campaign starts clean.

The simulated sender is the integration seam: a paid deployment replaces it
with the client's provider API while keeping cleaning, merging, scheduling,
analytics, and suppression unchanged.

## Roadmap

- Enhanced SMTP status-code table (RFC 3463) for finer bounce reasons.
- Time-zone-aware send-hour analysis with weekday breakdown.
- Pluggable sender examples (SMTP, one transactional API) behind the
  existing interface.
- HTML template mode with auto-escaping and loop blocks.
- Suppression-list persistence (CSV/JSON round-trip) and expiry for soft
  bounces after repeated failures.

## License

MIT — see [LICENSE](LICENSE). Changes are tracked in
[CHANGELOG.md](CHANGELOG.md).


## FAQ
### How can I test a bulk email campaign before actually sending it?

Clean your CSV list, render the mail-merge template, and run the simulated send queue at your provider's rate limit. The simulated sender writes the same kind of log a real SMTP/API sender would, so you can spot bad addresses and template mistakes before any real send. This tool itself never sends email.
### How does recipient cleaning work?

clean_recipients normalizes addresses, deduplicates plus-addressed variants against their base address, and drops invalid and unsubscribed entries, returning both the cleaned list and a report of what was removed and why.
### Can different recipients see different content?

Yes. Templates support {{variable}} substitution and nested {{#if field}}...{{/if}} blocks — for example a VIP early-access paragraph or a coupon block shown only to recipients who have that field — with configurable policies for missing variables.
### What happens after a real campaign with bounces?

Import the bounce report: hard bounces and complaints are auto-suppressed, soft bounces are classified for retry decisions, and you export a cleaned next-send list. Open/click events can also be imported to compare campaigns and pick better send hours.
---

*Need this adapted to your files and rules, or done for you? Custom service: [AI Workflow Automation — n8n / Make, end to end](https://www.fiverr.com/dishaodev/build-your-ai-workflow-automation-with-n8n-or-make-end-to-end-4329) (from $60). Related open-source tools: [lead-followup-automation](https://github.com/xx6708603-sys/lead-followup-automation), [ai-support-agent-kit](https://github.com/xx6708603-sys/ai-support-agent-kit), [review-reply-assistant](https://github.com/xx6708603-sys/review-reply-assistant).*
