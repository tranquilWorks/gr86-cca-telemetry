#!/bin/bash
# Two independent worktrees at the same commit. No prerequisite buffering setting.
set -euo pipefail
initial=${PYTHONUNBUFFERED-unset}
export PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."
[[ $# == 2 && ( $1 == integrated || $1 == challenge ) && $2 == /* ]] || exit 2
mode=$1
work=$(realpath -m -- "$2")
repo=$(git rev-parse --show-toplevel)
case "$work/" in "$repo/"*) echo 'Use a fresh directory outside the checkout' >&2; exit 2 ;; esac
mkdir -- "$work"
e=rev2/qualification/E9
q=bench/first-article
base=${E910_REF:-2402935af858844291e6a80098c7eb924db0ef34}
test "$(git rev-parse "$base:$e")" = df57ad0b23aa43ac29aba136e0addc989c912bec
git merge-base --is-ancestor "$base" HEAD
clean_checkout(){
    git diff --exit-code
    git diff --cached --exit-code
    test -z "$(git status --porcelain --untracked-files=all)"
}
clean_checkout
echo "Pass $mode, initial PYTHONUNBUFFERED=$initial"
echo "Candidate $(git rev-parse HEAD), E9 tree $(git rev-parse "HEAD:$e")"
echo "E9.10 $(git rev-parse "$base"), E9 tree $(git rev-parse "$base:$e")"
git -C "$repo" diff --exit-code "$base" HEAD -- rev2/ASC-R2C/production \
    rev2/qualification/E8 rev2/qualification/procurement.py rev2/reviews/B3-E9/{f450351,0192b7f}
git diff --no-renames --name-status --relative "$base" HEAD -- . > "$work/paths.txt"
git diff --check "$base" HEAD -- .
mkdir "$work/baseline"
git -C "$repo" archive "$base:$e" | tar -xf - -C "$work/baseline"
verify_inventory(){
    python3 tools/freeze911.py "$work/baseline"
    sha256sum --quiet -c SHA256SUMS
}
verify_inventory
bash tools/test.sh > "$work/host.log" 2>&1 || { tail -60 "$work/host.log"; exit 1; }
python3 tools/report911.py checks/host-tests.txt "$work/host.log" "$work/normalized"
echo 'PASS complete host transcript in order, normalizing only unittest durations'
python3 tools/report911.py --inherited "$work/host.log"
python3 tools/report911.py --evidence "$work/host.log"
echo 'PASS 18 inherited labels, decisions and exact reasons and 3 complete embedded reports'
grep '^E910 | ' "$work/host.log" > "$work/e910.txt"
test "$(wc -l < "$work/e910.txt")" -eq 67
diff -u checks/019/integrated.txt "$work/e910.txt"
echo 'PASS 67 integrated E9.10 observations'
grep '^E911 | ' "$work/host.log" > "$work/integrated.txt"
test "$(wc -l < "$work/integrated.txt")" -eq 41
diff -u checks/240/integrated.txt "$work/integrated.txt"
python3 display/expiry.py > "$work/expiry.txt"
diff -u checks/240/expiry.txt "$work/expiry.txt"
echo 'PASS 41 integrated E9.11 observations and complete phase log'
PYTHONPATH=desktop python3 ../../reviews/B3-E9/f450351/pps_chain.py > "$work/pps.txt"
diff -u checks/f45/pps.txt "$work/pps.txt"
test "$(grep -c '^PASS ' "$work/pps.txt")" -eq 9
PYTHONPATH=desktop python3 ../../reviews/B3-E9/0192b7f/pps.py > "$work/pps64.txt"
diff -u checks/019/pps.txt "$work/pps64.txt"
echo 'PASS 9 original and 64 additional PPS controls'
if [[ $mode == challenge ]]; then
    {
        python3 "$q/test.py" --challenge
        python3 desktop/test_clock.py --challenge
    } > "$work/legacy.log" 2>&1
    test "$(grep -c '^E99 | ' "$work/legacy.log")" -eq 34
    diff -u checks/f45/challenge.txt "$work/legacy.log"
    python3 "$q/test.py" --challenge-910 > "$work/e910.log" 2>&1
    test "$(grep -c '^E910 | ' "$work/e910.log")" -eq 35
    diff -u checks/019/challenge.txt "$work/e910.log"
    echo 'PASS 34 E9.9 and 35 E9.10 independent challenges'
    {
        python3 display/expiry.py --challenge
        python3 "$q/test.py" --challenge-911
        python3 tools/report911.py --challenge
    } > "$work/challenge.txt" 2>&1
    test "$(grep -c '^E911 | ' "$work/challenge.txt")" -eq 80
    diff -u checks/240/challenge.txt "$work/challenge.txt"
    echo 'PASS 80 E9.11 challenges including signed rejection, corrected retest, I06, I07 and manual review'
    (cd "$work" && sha256sum legacy.log e910.log challenge.txt)
fi
verify_inventory
clean_checkout
(cd "$work" && sha256sum paths.txt host.log normalized integrated.txt pps.txt pps64.txt)
echo "PASS $mode, verified inventories and clean checkout"
