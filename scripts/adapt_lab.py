#!/usr/bin/env python3
"""Adapt a generated EVAA lab to one payout case.

Snapshot fields keep the template layout:
supplied = ledger gross, borrowed = ledger deductions,
poolSupply = platform gross, poolBorrow = platform deductions.
"""
import json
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
manifest["cases"] = [{
    "id": "payout",
    "test": "test payout reconciliation",
    "deploy": ["audit"],
    "initial": {"audit": {"consistent": False}},
    "roots": [
        {"from": "issuer", "to": "audit", "type": "Snapshot",
         "args": [str(ledger_gross), str(ledger_deductions), str(ledger_gross), str(ledger_deductions)]},
        {"from": "issuer", "to": "audit", "type": "Snapshot",
         "args": [str(ledger_gross), str(ledger_deductions), str(platform_gross), str(platform_deductions)]},
    ],
}]
manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

test = f'''import "@acton/emulation/testing"
import "@acton/testing/expect"
import "@contracts/Reconciliation"
import "@wrappers/Reconciliation.gen"

get fun `test payout reconciliation`() {{
    testing.setNow(1750000000);
    testing.setRandomSeed(42);
    val agent = testing.treasury("issuer").address;
    val audit = Reconciliation.fromStorage({{ consistent: false }});
    expect(
        audit.deploy(agent, {{ value: grams("1") }}),
    ).toHaveSuccessfulDeploy({{ to: audit.address }});
    expect(
        audit.sendSnapshot(agent, {ledger_gross}, {ledger_deductions}, {ledger_gross}, {ledger_deductions}),
    ).toHaveSuccessfulTx<Snapshot>({{ to: audit.address }});
    expect(
        audit.sendSnapshot(agent, {ledger_gross}, {ledger_deductions}, {platform_gross}, {platform_deductions}),
    ).toHaveSuccessfulTx<Snapshot>({{ to: audit.address }});
}}
'''
(lab / "tests" / "reconcile.test.tolk").write_text(test)
print(f"case={case['id']} ledger={ledger_gross}/{ledger_deductions} platform={platform_gross}/{platform_deductions} expectedConsistent={str(case['expectedConsistent']).lower()}")
