#!/usr/bin/env python3
import json
from pathlib import Path

data = json.loads((Path(__file__).parent / "cases.json").read_text())
failed = 0
for case in data["cases"]:
    ledger, platform = case["ledger"], case["platform"]
    ledger_deductions = sum(ledger[k] for k in ("fees", "refunds", "tax", "carryover"))
    platform_deductions = sum(platform[k] for k in ("fees", "refunds", "tax", "carryover"))
    ledger_payout = ledger["gross"] - ledger_deductions
    platform_payout = platform["gross"] - platform_deductions
    component_consistent = ledger == platform
    net_consistent = ledger_payout == platform_payout
    ok = component_consistent == case["expectedConsistent"]
    failed += not ok
    print(f"{case['id']}: ledgerPayout={ledger_payout} platformPayout={platform_payout} "
          f"netConsistent={str(net_consistent).lower()} componentConsistent={str(component_consistent).lower()} "
          f"expected={str(case['expectedConsistent']).lower()} result={'pass' if ok else 'FAIL'}")
print(f"cases={len(data['cases'])} failed={failed}")
raise SystemExit(1 if failed else 0)
