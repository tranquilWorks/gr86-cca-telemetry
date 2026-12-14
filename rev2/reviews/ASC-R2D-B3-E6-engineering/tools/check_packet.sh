#!/bin/sh
# Run from an unpacked packet. Exit successfully only for a verified engineering HOLD.
set -eu
sha256sum --check --quiet SHA256SUMS
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
python3 tools/verify.py > "$tmp/verification"
cmp "$tmp/verification" evidence/verification.txt
python3 tools/review_check.py
status=0
python3 tools/power_check.py > "$tmp/power" || status=$?
test "$status" = 0
cmp "$tmp/power" evidence/power.json
python3 tools/test_release_inputs.py > "$tmp/faults"
cmp "$tmp/faults" evidence/faults.csv
python3 tools/test_cost.py
python3 tools/test_gate.py
(cd power && python3 -m unittest test_fa26 test_shared)
status=0
python3 tools/gate.py forms > "$tmp/hold" || status=$?
test "$status" = 2
cmp "$tmp/hold" evidence/hold.json
echo 'Packet checks passed. 10 release input faults rejected. HOLD.'
