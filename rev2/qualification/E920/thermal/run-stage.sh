# Always run directly unless invoked by the optional sealed deep driver.
E920_THERMAL=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
run_phase() {
    local key="$1" dest="$2"
    shift 2
    if [[ -n "${E920_DEEP_STAGE:-}" ]]; then
        [[ "$mode" == --deep ]] || return 2
        python3 -B "$E920_THERMAL/staged.py" --step "$key" "$dest" "$@"
    else
        "$@"
    fi
}
