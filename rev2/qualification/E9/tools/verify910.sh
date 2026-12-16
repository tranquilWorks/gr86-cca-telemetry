#!/bin/bash
# Invoke the unchanged inherited driver, then check the new evidence.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
mode=${1:?supply integrated or challenge}
work=${2:?supply a fresh absolute output directory outside the checkout}
base=${E99_REF:-0192b7ff40c137b9eee9db5f14eca1620d07cc29}
e=rev2/qualification/E9
test -z "$(git status --short)"
echo "Candidate checkout $(git rev-parse HEAD)"
snapshot=$(git rev-parse "$base:$e")
test "$snapshot" = 1152c42a7e91e36e7ef73e9c1c5e97dcd31a3747
echo "E9.9 Git tree $snapshot"
git diff --exit-code "$base" HEAD -- cad assembly firmware-source display desktop \
    checks/images checks/plots-HOLD.zip checks/test.d356 E9-schematics.pdf \
    E9-visual-review.pdf checks/07b checks/631 checks/82e checks/f45 \
    bench/procurement bench/retention tools/verify99.sh
echo 'PASS unchanged E9.9 engineering targets, releases, historical controls and desktop'
bash tools/verify99.sh "$mode" "$work"
grep '^E910 | ' "$work/host.log" > "$work/integrated.txt"
test "$(wc -l < "$work/integrated.txt")" -eq 67
diff -u checks/019/integrated.txt "$work/integrated.txt"
echo 'PASS 67 integrated E9.10 observations and exact decisions'
PYTHONPATH=desktop python3 ../../reviews/B3-E9/0192b7f/pps.py > "$work/pps64.txt"
diff -u checks/019/pps.txt "$work/pps64.txt"
echo 'PASS 64 additional two-boot PPS controls'
if [[ $mode = challenge ]]; then
    python3 bench/first-article/test.py --challenge-910 > "$work/new.log" 2>&1 || {
        tail -50 "$work/new.log"
        exit 1
    }
    test "$(grep -c '^E910 | ' "$work/new.log")" -eq 35
    diff -u checks/019/challenge.txt "$work/new.log"
    echo 'PASS 35 independent E9.10 challenges including CLI retest and manual review'
    (cd "$work" && sha256sum new.log)
fi
normalize(){
    sed -E 's/^(Ran [0-9]+ tests in )[0-9.]+s$/\1<elapsed>/' "$1"
}
normalize "$work/host.log" > "$work/normalized"
normalize checks/host-tests.txt > "$work/reference"
diff -u "$work/reference" "$work/normalized"
echo 'PASS complete archived transcript, normalizing only unittest durations'
(cd "$work" && sha256sum normalized integrated.txt pps64.txt)
sha256sum --quiet -c SHA256SUMS
git diff --exit-code
test -z "$(git status --short)"
echo "PASS final $(wc -l < SHA256SUMS) manifest entries and clean checkout"
