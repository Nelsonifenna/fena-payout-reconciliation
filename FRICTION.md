# Friction log

Each entry keeps working directory, command and result together

## Template is fixed to two messages and four fields

Working directory: repository root during design

Command: inspect the generated EVAA lab manifest, Acton test and Reconciliation contract

Result: the template case sends two Snapshot messages with supplied, borrowed, poolSupply and poolBorrow. A payout period has gross, fees, refunds, tax, carryover and payout, so deductions must be aggregated before the model sees them. The component check therefore proves gross and total deductions agree, not that fees, refunds, tax and carryover each agree

Value impact: a fee increase hidden by a refund decrease inside total deductions would still pass. A wider snapshot or a payout template would remove that blind spot

## One lab per case

Working directory: repository root

Command: `bash scripts/run-rattle.sh`

Result: the script generates a separate lab for each of the six cases because the manifest case, Acton test values and expected trace are coupled. Reusing one lab with several independent payout cases was not obvious from the template

Value impact: setup and first check cost repeat per case, so adding periods is slower than adding rows to a spreadsheet

## Prerequisites are discovered by failure

Working directory: generated EVAA lab in the earlier alpha.2 reproduction

Command: `rattle-tolk check --json`

Result: default Node.js failed with NODE_VERSION and Expected Node.js 24, exit 5. With Node.js 24, missing pinned Acton failed with ACTON_VERSION, exit 5. Installing Node.js 24 and Acton 1.2.1 cleared both

Value impact: two failed runs before the first useful check. A doctor command showing driver version, profiles, schema versions, supported operations and missing tools before project setup would save that time

## Bundle sharing unit is unclear

Working directory: generated EVAA lab in the earlier alpha.2 reproduction

Command: copy bundle.json alone, then `rattle-tolk replay bundle.json --case positions --json`

Result: replay failed with BUNDLE_INTEGRITY, exit 5. Replaying at the original run path worked and exited 4 for the saved failure

Value impact: payout evidence cannot be shared as one file without knowing the run directory and matching local model executable must travel with it

## Formatting conventions are implicit

Working directory: ever-guild/rattle pull request 57

Command: submit documentation changes

Result: maintainer review said existing formatting conventions were not followed. The EVAA README uses short lines without trailing periods in prose, while the submitted text mixed wrapped prose and sentence punctuation

Value impact: contributor time spent on style review instead of behaviour. A formatter or a short style note in the template would prevent it
