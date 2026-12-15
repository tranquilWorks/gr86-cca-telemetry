#!/usr/bin/env bash
# Run only on a trusted copy of E9. Host models only.
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
e9="$(cd "${1:?Provide the rev2/qualification/E9 directory}" && pwd)"
output="${2:-$(mktemp -d)}"
mkdir -p "$output"
output="$(cd "$output" && pwd)"
echo "Replay logs go in $output"
cd "$e9"
export PYTHONDONTWRITEBYTECODE=1
test -f ROUTING-RESPONSE.md
for test in commissioning probe_10hz probe_clock_jumps probe_void_rmc display power probe_first; do
    case "$test" in
        commissioning|power) args=() ;;
        probe_first) args=("$e9/bench/first-article") ;;
        *) args=("$e9") ;;
    esac
    python3 "$root/probes/$test.py" "${args[@]}" >"$output/$test.txt" 2>&1 || { cat "$output/$test.txt"; exit 1; }
    echo "Finished $test"
done
if "${PCB_PYTHON:-/usr/bin/python3}" -c 'import pcbnew' 2>/dev/null; then
    for test in sense_e9 sense_alt; do
        "${PCB_PYTHON:-/usr/bin/python3}" "$root/probes/$test.py" "$e9" > "$output/$test.txt"
        echo "Finished $test"
    done
else
    echo "Sense-path checks skipped. Set PCB_PYTHON to a Python with KiCad 10 pcbnew."
fi
