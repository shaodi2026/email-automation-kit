# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versions follow [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-08

### Added
- Mail-merge templates: `{{variable}}`, nested `{{#if field}}...{{/if}}`
  conditional blocks, and four missing-variable policies
  (`error`, `keep`, `blank`, `default`).
- Recipient management: CSV import, email normalization
  (case, `+tag`, Gmail dots), dedup keeping first occurrence,
  unsubscribe filtering, and format validation.
- Simulated send queue: per-minute rate-limit scheduling, failure retry
  queue with configurable retries, pause/resume, and a structured send log.
  No real email is sent.
- Analytics: event CSV import, per-campaign and per-recipient aggregation,
  unique open/click rates, click-to-open rate, and best-send-hour ranking.
- Bounce handling: hard/soft/complaint/unknown classification from SMTP
  codes and message hints, automatic suppression list for hard bounces and
  complaints, and classification statistics.
- CLI with `render`, `clean`, `simulate`, `analytics`, and `bounce`
  subcommands.
- Test suite (unittest) including seeded random cross-checks: dedup versus
  brute-force scan, and campaign/hour aggregation versus brute-force recount.
- End-to-end demo in `examples/demo.py`.
