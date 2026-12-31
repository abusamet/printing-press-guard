<p align="center"><img src="assets/banner.svg" alt="Printing Press Guard" width="900"></p>

<h1 align="center">Printing Press Guard</h1>

<p align="center"><strong>No job lost, no advance forgotten, no proof skipped — an offline job audit for Bangladesh printing presses.</strong></p>

<p align="center">
<img src="https://img.shields.io/badge/license-MIT-green" alt="License MIT">
<img src="https://img.shields.io/github/actions/workflow/status/abusamet/printing-press-guard/ci.yml?branch=main" alt="CI">
<img src="https://img.shields.io/badge/version-0.1.0-blue" alt="Version 0.1.0">
<img src="https://img.shields.io/badge/python-3.9%2B-yellow" alt="Python 3.9+">
<img src="https://img.shields.io/badge/PRs-welcome-brightgreen" alt="PRs Welcome">
</p>

## Why this exists

In a typical Bangladesh printing press the quote is on a slip, the advance
is in the drawer, and the customer and the shop remember different sums.
Jobs print before the proof is approved, paper runs out mid-run, finished
work sits uncollected, and the balance stays due after delivery with no
shared record. Paid SaaS and desktop billing tools exist, but a small press
that keeps its job book in a spreadsheet has no free, offline way to audit
that book. Printing Press Guard reads one CSV and flags every leak.

## Key features

- **Overdue & ready-not-collected** detection against the promised date,
  with the taka value stuck in each bucket.
- **Printing without proof** and **proof pending near deadline** flags, so
  a job never prints unapproved.
- **No-advance** flag when production starts with zero advance collected.
- **Paper shortage** check in reams: needed vs. stock, before the run.
- **Total mismatch** check: stated total vs. quantity × unit price +
  design + finishing charges.
- **Overpaid**, **balance due after delivery**, and **duplicate job id**
  detection; receivable total across the book.
- **Quote calculator**: total, advance due and balance on delivery from
  your own rates — never invented prices.
- **English + Bangla customer drafts** for each flagged job, phone numbers
  masked in every report.
- Text, JSON and CSV reports; `--strict` exits with code 2 when a critical
  flag (overdue, overpaid, paper short, printing without proof) exists.
- Zero dependencies, Python 3.9+ standard library only, fully offline.

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture" width="900"></p>

Your job-book CSV flows into the audit engine, which computes expected
totals, balances and flags per job, rolls them into a money summary, and
renders reports plus ready-to-approve EN/BN drafts. Nothing leaves the
machine.

## Quick start

```bash
git clone https://github.com/abusamet/printing-press-guard.git
cd printing-press-guard
python -m printing_press_guard audit examples/jobs.csv --today 2026-12-31
```

Verified output on the bundled fictional example:

```text
Printing Press Guard — job audit
Jobs: 5  Active: 4  Overdue: 1  Ready not collected: 1  Paper short: 1
Receivable: Tk 16,500.00  Overdue value: Tk 9,000.00  Ready uncollected value: Tk 2,500.00
- J-101 Rahim Traders (Visiting card): READY_NOT_COLLECTED [READY_NOT_COLLECTED] balance Tk 1,500.00
- J-102 City School (Question paper): PRINTING_WITHOUT_PROOF [DUE_TODAY, PRINTING_WITHOUT_PROOF, NO_ADVANCE, PAPER_SHORT] balance Tk 8,000.00
```

Quote a job before accepting it:

```bash
python -m printing_press_guard quote --quantity 1000 --unit-price 2.5 --design-charge 300 --finishing-charge 200
# Total: Tk 3,000.00
# Advance due: Tk 1,500.00
# Balance on delivery: Tk 1,500.00
```

Machine-readable reports and a strict gate for nightly checks:

```bash
python -m printing_press_guard audit jobs.csv --format json
python -m printing_press_guard audit jobs.csv --format csv
python -m printing_press_guard audit jobs.csv --strict   # exit 2 on critical flags
```

### CSV columns

`job_id, customer, phone, item, quantity, unit_price, total, advance,
paid, order_date, promise_date, delivered_date, status, proof_approved,
paper_stock_ream, paper_needed_ream, design_charge, finishing_charge`

Statuses: `quoted`, `design`, `proof`, `printing`, `finishing`, `ready`,
`delivered`, `cancelled`. Dates are `YYYY-MM-DD`. See
[`examples/jobs.csv`](examples/jobs.csv) — all sample data is fictional.

## Agentic prompts & automation

Ready-to-use prompts live in [`prompts/`](prompts/):

- [`prompts/system_agent.md`](prompts/system_agent.md) — a job-desk agent
  that works only from your CSV and audit output, never invents prices or
  dates, and drafts (never sends) customer messages for owner approval.
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) — the
  daily closing-time check: export, audit with `--strict`, approve drafts,
  weekly receivable comparison.

## Roadmap

- Partial-delivery quantities per job.
- Per-customer due aging buckets (7 / 30 / 60 days).
- Optional Banglish draft style.
- Paper-stock rollup across simultaneous jobs of the same stock type.

## Limitations

- This is an auditor, not billing or accounting software: it reads a CSV
  you maintain and never writes back to it.
- Paper is tracked per job row; two jobs sharing one stock pile must each
  carry the current stock figure.
- It is not published on PyPI; run it from the cloned repository.

## Contributing

Issues and pull requests are welcome. Run the tests before submitting:

```bash
pip install pytest
python -m pytest -q
```

## License

MIT — Copyright (c) 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
