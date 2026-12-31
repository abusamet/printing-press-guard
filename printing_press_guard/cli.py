# SPDX-License-Identifier: MIT
"""Command line interface. Author: Abu Samet Ibna Haque."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from datetime import date

from .core import audit, quote, read_csv


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="printing-press-guard")
    sub = parser.add_subparsers(dest="command")
    audit_p = sub.add_parser("audit", help="audit a jobs CSV")
    audit_p.add_argument("csv_file")
    audit_p.add_argument("--today", default=date.today().isoformat())
    audit_p.add_argument("--format", choices=["text", "json", "csv"], default="text")
    audit_p.add_argument("--strict", action="store_true",
                         help="exit 2 when critical flags exist")
    quote_p = sub.add_parser("quote", help="price one job")
    quote_p.add_argument("--quantity", type=float, required=True)
    quote_p.add_argument("--unit-price", type=float, required=True)
    quote_p.add_argument("--design-charge", type=float, default=0.0)
    quote_p.add_argument("--finishing-charge", type=float, default=0.0)
    quote_p.add_argument("--advance-pct", type=float, default=50.0)
    args = parser.parse_args(argv)

    if args.command == "quote":
        result = quote(args.quantity, args.unit_price, args.design_charge,
                       args.finishing_charge, args.advance_pct)
        print(f"Total: Tk {result['total']:,.2f}")
        print(f"Advance due: Tk {result['advance_due']:,.2f}")
        print(f"Balance on delivery: Tk {result['balance_on_delivery']:,.2f}")
        return 0

    if args.command != "audit":
        parser.print_help()
        return 2

    with open(args.csv_file, encoding="utf-8-sig") as handle:
        jobs = read_csv(handle.read())
    report = audit(jobs, date.fromisoformat(args.today))

    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.format == "csv":
        buffer = io.StringIO()
        fields = ["job_id", "customer", "phone_masked", "item", "status",
                  "expected_total", "advance", "advance_pct", "balance",
                  "promise_date", "verdict", "flags"]
        writer = csv.DictWriter(buffer, fieldnames=fields)
        writer.writeheader()
        for row in report["jobs"]:
            writer.writerow({**{k: row[k] for k in fields[:-1]},
                             "flags": ";".join(row["flags"])})
        print(buffer.getvalue(), end="")
    else:
        s = report["summary"]
        print("Printing Press Guard — job audit")
        print(f"Jobs: {s['jobs']}  Active: {s['active']}  "
              f"Overdue: {s['overdue']}  Ready not collected: "
              f"{s['ready_not_collected']}  Paper short: {s['paper_short']}")
        print(f"Receivable: Tk {s['receivable_taka']:,.2f}  "
              f"Overdue value: Tk {s['overdue_value_taka']:,.2f}  "
              f"Ready uncollected value: "
              f"Tk {s['ready_uncollected_value_taka']:,.2f}")
        for row in report["jobs"]:
            if row["flags"]:
                print(f"- {row['job_id']} {row['customer']} ({row['item']}): "
                      f"{row['verdict']} [{', '.join(row['flags'])}] "
                      f"balance Tk {row['balance']:,.2f}")
                if row["message_en"]:
                    print(f"  EN: {row['message_en']}")
                    print(f"  BN: {row['message_bn']}")

    if args.strict and report["summary"]["critical"]:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
