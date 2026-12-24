#!/usr/bin/env python3
"""Adapt a generated EVAA lab to one payout case.

Snapshot fields keep the template layout:
supplied = ledger gross, borrowed = ledger deductions,
poolSupply = platform gross, poolBorrow = platform deductions.
"""
import json
import re
import sys
from pathlib import Path

lab = Path(sys.argv[1])
case = json.loads(Path(sys.argv[2]).read_text())["cases"][int(sys.argv[3])]

def totals(side):
    deductions = sum(side[k] for k in ("fees", "refunds", "tax", "carryover"))
    return side["gross"], deductions

ledger_gross, ledger_deductions = totals(case["ledger"])
platform_gross, platform_deductions = totals(case["platform"])

manifest_path = lab / "rattle-tolk.json"
manifest = json.loads(manifest_path.read_text())
case_entry = manifest["cases"][0]
case_entry["roots"][0]["args"] = [str(ledger_gross), str(ledger_deductions), str(ledger_gross), str(ledger_deductions)]
case_entry["roots"][1]["args"] = [str(ledger_gross), str(ledger_deductions), str(platform_gross), str(platform_deductions)]
manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

# Preserve template test file and function name. Renaming either makes
# Acton JUnit discovery find zero results for the manifest test.
values = iter([
    (ledger_gross, ledger_deductions, ledger_gross, ledger_deductions),
    (ledger_gross, ledger_deductions, platform_gross, platform_deductions),
])
for test_path in sorted((lab / "tests").glob("*.tolk")):
    text = test_path.read_text()
    if "sendSnapshot" not in text:
        continue
    def replace(match):
        vals = next(values)
        return match.group(1) + ", ".join(str(v) for v in vals) + match.group(2)
    text, count = re.subn(r"(sendSnapshot\(agent,\s*)[0-9]+,\s*[0-9]+,\s*[0-9]+,\s*[0-9]+(\))", replace, text)
    if count != 2:
        raise SystemExit(f"expected 2 Snapshot sends in {test_path}, found {count}")
    test_path.write_text(text)
    break
else:
    raise SystemExit("no Acton test with sendSnapshot found")
print(f"case={case['id']} ledger={ledger_gross}/{ledger_deductions} platform={platform_gross}/{platform_deductions} expectedConsistent={str(case['expectedConsistent']).lower()}")
