#!/bin/bash
# Run one pass from a disposable, clean checkout. Keep evidence outside Git.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
pass=${1:?supply integrated or challenge}
case "$pass" in integrated|challenge) ;; *) exit 2 ;; esac
work=${2:?supply a new absolute directory outside the checkout}
case "$work" in /*) ;; *) exit 2 ;; esac
base=${E98_REF:-f450351f9fab14d51c7ec9999a22f79312f80184}
e=rev2/qualification/E9
snapshot=$(git rev-parse "$base:$e")
test "$snapshot" = 928f0914db21d31c0aee8c4995403d5d923b4f05
test -z "$(git status --short)"
mkdir "$work"
echo "Pass $pass"
echo "E9.8 Git tree $snapshot"
echo "Candidate E9 Git tree $(git rev-parse HEAD:$e)"
git diff --exit-code "$base" HEAD -- cad assembly firmware-source display/dash \
    checks/images checks/plots-HOLD.zip checks/test.d356 E9-schematics.pdf \
    E9-visual-review.pdf checks/07b checks/631 checks/82e
echo 'PASS frozen design, assembly, targets, drawings, firmware, images and historical controls'
git show "$base:$e/checks/07b/after.txt" > "$work/expected"
verify_inventory(){
    sha256sum --quiet -c SHA256SUMS
    echo "PASS $(wc -l < SHA256SUMS) SHA-256 entries"
}
verify_inventory
bash tools/test.sh > "$work/host.log" 2>&1 || { tail -80 "$work/host.log"; exit 1; }
echo "PASS host suite"
grep '^PROBE | ' "$work/host.log" | LC_ALL=C sort > "$work/observed"
test "$(wc -l < "$work/observed")" -eq 18
diff -u "$work/expected" "$work/observed"
echo "PASS all 18 inherited labels, dispositions and exact reasons"
PYTHONPATH=desktop python3 ../../reviews/B3-E9/f450351/pps_chain.py > "$work/pps.txt"
diff -u checks/f45/pps.txt "$work/pps.txt"
test "$(grep -c '^PASS ' "$work/pps.txt")" -eq 9
echo "PASS nine original PPS decisions"
if [[ $pass = challenge ]]; then
    {
        python3 bench/first-article/test.py --challenge
        python3 desktop/test_clock.py --challenge
    } > "$work/second.log" 2>&1
    diff -u checks/f45/challenge.txt "$work/second.log"
    echo "PASS independent cases, sealed I03 failure and recovery, all-pairs timing"
fi
verify_inventory
git diff --exit-code
git status --short
test -z "$(git status --short)"
echo 'PASS clean checkout before and after'
(cd "$work" && sha256sum host.log observed pps.txt)
if [[ $pass = challenge ]]; then (cd "$work" && sha256sum second.log); fi
