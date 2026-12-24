#!/usr/bin/env bash
set -u
ROOT="$PWD"
EVIDENCE="$ROOT/evidence"
WORK="${RUNNER_TEMP:-$ROOT/work}"
PREFIX="$WORK/rattle-prefix"
export HOME="$WORK/rattle-home"
TAG="1.0.0-alpha.2"
EXPECTED_INSTALLER_SHA256="54a832daa2dcc78c44efadc95c92b9f42f6ab251c387809256b73a7d59d0eb48"
mkdir -p "$EVIDENCE" "$WORK" "$PREFIX" "$HOME"
: > "$EVIDENCE/commands.log"
: > "$EVIDENCE/exits.txt"

record() {
  local name="$1"; shift
  local dir="$PWD" start end code
  start=$(date +%s)
  printf '\nworking_directory=%s\ncommand=%s\n' "$dir" "$*" | tee -a "$EVIDENCE/commands.log"
  "$@" > "$EVIDENCE/$name.log" 2>&1; code=$?
  end=$(date +%s)
  printf '%s exit=%s duration_seconds=%s\n' "$name" "$code" "$((end-start))" | tee -a "$EVIDENCE/commands.log" "$EVIDENCE/exits.txt"
  cat "$EVIDENCE/$name.log"
  return "$code"
}

{
  echo "date_utc=$(date -u +%FT%TZ)"; uname -a; grep '^PRETTY_NAME=' /etc/os-release || true
  echo "cpus=$(nproc)"; free -h; node --version; acton --version; bazel --version 2>/dev/null | head -1 || true
} > "$EVIDENCE/environment.txt" 2>&1
cat "$EVIDENCE/environment.txt"

record payout-python python3 payout/check_payouts.py || exit 20
record installer-download curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 https://ever-guild.github.io/rattle/install -o "$WORK/rattle-install" || exit 10
actual=$(sha256sum "$WORK/rattle-install" | awk '{print $1}')
echo "installer_sha256=$actual" | tee "$EVIDENCE/installer.sha256"
[ "$actual" = "$EXPECTED_INSTALLER_SHA256" ] || { echo "Installer hash changed"; exit 11; }
record install bash "$WORK/rattle-install" --tag "$TAG" --prefix "$PREFIX" || exit $?
export PATH="$PREFIX/bin:$PATH"
record rattle-tolk-help rattle-tolk --help || true
record rattle-tolk-doctor rattle-tolk doctor --json || true

count=$(python3 -c 'import json; print(len(json.load(open("payout/cases.json"))["cases"]))')
overall=0
for i in $(seq 0 $((count-1))); do
  id=$(python3 -c "import json; print(json.load(open('payout/cases.json'))['cases'][$i]['id'])")
  parent="$WORK/case-$id"; mkdir -p "$parent"
  (cd "$parent" && record "$id-new" rattle-tolk new payout-lab --template evaa) || overall=1
  lab="$parent/payout-lab"
  record "$id-adapt" python3 scripts/adapt_lab.py "$lab" payout/cases.json "$i" || overall=1
  cp "$lab/rattle-tolk.json" "$EVIDENCE/$id-manifest.json"
  cp "$lab/tests/reconcile.test.tolk" "$EVIDENCE/$id-test.tolk"
  expected=$(python3 -c "import json; print(0 if json.load(open('payout/cases.json'))['cases'][$i]['expectedConsistent'] else 4)")
  (cd "$lab" && record "$id-check" rattle-tolk check --json); code=$?; [ "$code" = "$expected" ] || overall=1
  (cd "$lab" && record "$id-replay" rattle-tolk replay .rattle-tolk/runs/latest/bundle.json --case positions --json); code=$?; [ "$code" = "$expected" ] || overall=1
done

# Net-only negative control on the trap case, then restore and replay saved failure.
trap_lab="$WORK/case-net-only-trap/payout-lab"
cp "$trap_lab/contracts/Reconciliation.tolk" "$EVIDENCE/Reconciliation.original.tolk"
perl -0pi -e 's/m\.supplied == m\.poolSupply && m\.borrowed == m\.poolBorrow/m.supplied - m.borrowed == m.poolSupply - m.poolBorrow/' "$trap_lab/contracts/Reconciliation.tolk"
grep -n 'consistent =' "$trap_lab/contracts/Reconciliation.tolk" | tee "$EVIDENCE/net-only-rule.txt"
(cd "$trap_lab" && record net-only-check rattle-tolk check --json); net_check=$?
negative_bundle=$(readlink -f "$trap_lab/.rattle-tolk/runs/latest/bundle.json")
(cd "$trap_lab" && record net-only-replay rattle-tolk replay .rattle-tolk/runs/latest/bundle.json --case positions --json); net_replay=$?
cp "$EVIDENCE/Reconciliation.original.tolk" "$trap_lab/contracts/Reconciliation.tolk"
(cd "$trap_lab" && record restored-check rattle-tolk check --json) || overall=1
(cd "$trap_lab" && record restored-replay rattle-tolk replay .rattle-tolk/runs/latest/bundle.json --case positions --json) || overall=1
(cd "$trap_lab" && record saved-failure-replay rattle-tolk replay "$negative_bundle" --case positions --json); saved_replay=$?
echo "net_only_check_exit=$net_check net_only_replay_exit=$net_replay saved_failure_replay_exit=$saved_replay" | tee -a "$EVIDENCE/exits.txt"
[ "$net_check" = 4 ] && [ "$net_replay" = 4 ] && [ "$saved_replay" = 4 ] || overall=1

{
  echo "## Fena payout reconciliation"
  echo ""; echo '```'; cat "$EVIDENCE/exits.txt"; echo '```'
  echo ""; echo "### Parsed results"; echo '```'
  for log in "$EVIDENCE"/*-check.log "$EVIDENCE"/*-replay.log; do
    echo "$(basename "$log"):"
    jq -c '{command,status,modelProof,tolkEquivalence,caseId,reproduced,cases,mismatches,error}' "$log" 2>/dev/null || tail -5 "$log"
  done
  echo '```'
} >> "${GITHUB_STEP_SUMMARY:-$EVIDENCE/summary.md}"
exit "$overall"
