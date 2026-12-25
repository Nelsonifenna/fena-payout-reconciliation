#!/usr/bin/env python3
"""Import sales and payout CSV reports, reconcile by component.

Python only imports and normalizes data. The reconciliation rules and
their properties live in rattle/src/main.rt, proved by AnTT at build.
This script mirrors the same component comparison so discrepancies in
a report are visible before the Rattle build runs on generated input.
"""
import argparse
import csv
import json
import re
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

ALIASES = {
    "period": ["period", "month", "payout period", "date", "created at"],
    "product": ["product", "product name", "item", "title"],
    "gross": ["gross", "gross sales", "amount", "sale amount", "price", "total"],
    "fees": ["fees", "fee", "platform fee", "commission", "charges"],
    "refunds": ["refunds", "refund", "refunded"],
    "tax": ["tax", "tax withheld", "vat", "withholding"],
    "carryover": ["carryover", "carry over", "balance carried", "previous balance"],
    "payout": ["payout", "net", "net amount", "amount paid", "earnings"],
}
COMPONENTS = ["gross", "fees", "refunds", "tax", "carryover"]


def norm_header(h):
    return re.sub(r"[^a-z ]", "", h.strip().lower().replace("_", " ")).strip()


def cents(value):
    if value is None or str(value).strip() == "":
        return 0
    text = str(value).strip().replace("$", "").replace(",", "")
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"not a money value: {value!r}")
    result = int((amount * 100).to_integral_value())
    return -result if negative else result


def read_report(path):
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"{path}: no header row")
        mapping = {}
        for field in reader.fieldnames:
            key = norm_header(field)
            for name, aliases in ALIASES.items():
                if key in aliases and name not in mapping:
                    mapping[name] = field
        if "gross" not in mapping and "payout" not in mapping:
            raise ValueError(f"{path}: no gross or payout column in {reader.fieldnames}")
        for raw in reader:
            if not any((v or "").strip() for v in raw.values()):
                continue
            row = {"period": "all", "product": "all"}
            for name in ALIASES:
                if name in mapping:
                    value = raw[mapping[name]]
                    row[name] = value.strip() if name in ("period", "product") else cents(value)
            for name in COMPONENTS + ["payout"]:
                row.setdefault(name, 0)
            rows.append(row)
    return rows


def aggregate(rows):
    totals = {}
    for row in rows:
        key = (row["period"], row["product"])
        bucket = totals.setdefault(key, {name: 0 for name in COMPONENTS + ["payout"]})
        for name in bucket:
            bucket[name] += row[name]
    return totals


def expected_payout(bucket):
    return bucket["gross"] - bucket["fees"] - bucket["refunds"] - bucket["tax"] - bucket["carryover"]


def reconcile(sales_rows, payout_rows):
    sales = aggregate(sales_rows)
    payouts = aggregate(payout_rows)
    findings = []
    for key in sorted(set(sales) | set(payouts)):
        left = sales.get(key)
        right = payouts.get(key)
        if left is None or right is None:
            findings.append({"key": key, "kind": "missing_side",
                             "detail": "present in sales only" if right is None else "present in payout only"})
            continue
        for name in COMPONENTS:
            if left[name] != right[name]:
                findings.append({"key": key, "kind": "component", "component": name,
                                 "sales_cents": left[name], "payout_cents": right[name],
                                 "difference_cents": right[name] - left[name]})
        for label, bucket in (("sales", left), ("payout", right)):
            want = expected_payout(bucket)
            if bucket["payout"] and bucket["payout"] != want:
                findings.append({"key": key, "kind": "payout_math", "side": label,
                                 "reported_cents": bucket["payout"], "expected_cents": want,
                                 "difference_cents": bucket["payout"] - want})
        if expected_payout(left) == expected_payout(right) and any(
                left[n] != right[n] for n in COMPONENTS):
            findings.append({"key": key, "kind": "net_only_trap",
                             "detail": "payout matches, components differ"})
    return findings


def write_rattle_input(findings_source, path):
    """Emit generated Rattle input values for the first period totals."""
    totals = aggregate(findings_source)
    first = next(iter(totals.values()), {name: 0 for name in COMPONENTS})
    lines = ["// Generated by payout/import_reports.py, do not edit by hand"]
    for name in COMPONENTS:
        lines.append(f"pub const {name.upper()}_CENTS: u64 = {max(first[name], 0)};")
    Path(path).write_text("\n".join(lines) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sales", required=True, help="sales report CSV")
    parser.add_argument("--payout", required=True, help="payout report CSV")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write-rattle", help="write generated constants to this .rt file")
    parser.add_argument("--manual-minutes-per-row", type=float, default=2.0)
    args = parser.parse_args(argv)
    started = time.time()
    sales_rows = read_report(args.sales)
    payout_rows = read_report(args.payout)
    findings = reconcile(sales_rows, payout_rows)
    if args.write_rattle:
        write_rattle_input(payout_rows, args.write_rattle)
    elapsed = time.time() - started
    rows = len(sales_rows) + len(payout_rows)
    manual_seconds = rows * args.manual_minutes_per_row * 60
    summary = {
        "sales_rows": len(sales_rows), "payout_rows": len(payout_rows),
        "findings": [{**f, "key": list(f["key"])} for f in findings],
        "discrepancies": len(findings),
        "runtime_seconds": round(elapsed, 3),
        "manual_estimate_seconds": manual_seconds,
        "time_saved_seconds": round(max(manual_seconds - elapsed, 0), 3),
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for f in findings:
            print(f"DISCREPANCY {f['key']} {f['kind']} {f.get('component', '')} "
                  f"difference_cents={f.get('difference_cents', '')} {f.get('detail', '')}".strip())
        print(f"rows={rows} discrepancies={len(findings)} runtime_seconds={elapsed:.3f} "
              f"manual_estimate_seconds={manual_seconds:.0f} time_saved_seconds={summary['time_saved_seconds']:.0f}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
