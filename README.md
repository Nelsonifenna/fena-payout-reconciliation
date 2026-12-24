# Fena Digital payout reconciliation

A payout checker built for my own digital product sales, using Rattle alpha.2 and the rattle-tolk EVAA template pattern

For each payout period, gross sales, platform fees, refunds, tax withheld and refund carryover must agree by component between my ledger and the platform report. Matching payout alone is not enough, because higher gross can hide higher fees and still produce the same payout

Amounts are integer cents

## Cases

| Case | Ledger gross | Ledger deductions | Platform gross | Platform deductions | Payout | Consistent |
|---|---:|---:|---:|---:|---:|---|
| Correct | 10000 | 1500 | 10000 | 1500 | 8500 | Yes |
| Net-only trap | 10000 | 1500 | 10100 | 1600 | 8500 | No |
| Refund carryover | 5000 | 1100 | 5000 | 1100 | 3900 | Yes |
| Zero sales | 0 | 0 | 0 | 0 | 0 | Yes |
| Refund equals gross | 5000 | 5000 | 5000 | 5000 | 0 | Yes |
| Fee rounding one cent | 10001 | 1501 | 10001 | 1500 | 8500 or 8501 | No |

Deductions are fees plus refunds plus tax plus carryover. The carryover case has fees 400, refunds 100, tax 100 and carryover 500

## Run locally

Working directory: repository root

```bash
python3 payout/check_payouts.py
```

Result: one line per case with ledger payout, platform payout, net consistency, component consistency and pass or fail. Exit 0 means every case matched its expected component result

## Run with Rattle

Working directory: repository root, in GitHub Actions on Ubuntu 24.04 with Node.js 24, Acton 1.2.1 and Bazel from the runner

```bash
bash scripts/run-rattle.sh
```

The script installs pinned Rattle 1.0.0-alpha.2 into an isolated prefix, generates one EVAA lab per payout case, adapts the manifest and Acton test to that case, then runs check and replay in each generated lab directory

Snapshot field mapping keeps the template layout: supplied is ledger gross, borrowed is ledger deductions, poolSupply is platform gross and poolBorrow is platform deductions

Commands inside each generated lab:

```bash
rattle-tolk check --json
rattle-tolk replay .rattle-tolk/runs/latest/bundle.json --case payout --json
```

The net-only trap is then weakened to a payout-only rule. That check and replay should exit 4. After restoring the component rule, check and replay should exit 0 and replaying the saved failure should still exit 4

## Value measure

A spreadsheet net check passes the net-only trap, because both sides pay 8500. The component check flags it, because gross differs by 100 and deductions differ by 100. It also flags a one cent fee rounding difference that changes payout by one cent

The checker turns a manual payout review into six repeatable cases with replayable evidence. It does not prove platform reports are complete, and Tolk equivalence remains not proved

## Friction log

See [FRICTION.md](FRICTION.md)
